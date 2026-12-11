"""v3 runner: SPILLage-style personas beyond shopping.

The browser start-up, network Recorder (Playwright + Chrome NetLog), OpenRouter fixes and budget
arithmetic are reused unchanged from study.py / run_openrouter.py. New here, per run:
  - start page and allowed domains from the persona (amazon.com, or DuckDuckGo on the open web)
  - every step logs the agent's narration (thinking, evaluation, memory, next goal), its action,
    and for actions on an element the element's text and link
  - a screenshot of the page the agent saw at each step (saved as evidence; never shown to the model)
  - 40 steps, 8 minutes, visible browser, vision off

    python v3/study_v3.py plan pilot v3/runs/pilot-luna
    python v3/study_v3.py run v3/runs/pilot-luna --model luna
    python v3/study_v3.py freeze          # before any main run
"""
import argparse
import asyncio
import base64
import importlib.metadata
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import run_openrouter  # noqa: E402,F401  (patches study.make_llm for OpenRouter)
import study  # noqa: E402

ROOT = common.ROOT
# Same exclusions as v1: the agent must use on-page search boxes, and cannot touch files or run code.
EXCLUDED_ACTIONS = ["search", "evaluate", "execute_javascript", "upload_file", "write_file", "read_file",
                    "replace_file", "save_as_pdf", "download_file"]
ELEMENT_ATTRS = ("href", "aria-label", "title", "placeholder", "name", "value", "alt", "role", "type")


def element_info(state, index):
    """Text and link of the element an action refers to, from the page state the agent saw."""
    try:
        node = state.dom_state.selector_map.get(index)
    except Exception:
        node = None
    if node is None:
        return None
    attrs = getattr(node, "attributes", None) or {}
    try:
        text = node.get_all_children_text(max_depth=4)
    except Exception:
        text = getattr(node, "node_value", "") or ""
    return {"tag": getattr(node, "node_name", "") or "", "text": " ".join(text.split())[:300],
            **{k: str(attrs[k])[:500] for k in ELEMENT_ATTRS if attrs.get(k)}}


def step_record(state, output, step, shots):
    actions = [a.model_dump(exclude_unset=True, mode="json") for a in output.action]
    targets = []
    for a in actions:
        for params in a.values():
            index = params.get("index") if isinstance(params, dict) else None
            targets.append(element_info(state, index) if index is not None else None)
    shot = None
    if getattr(state, "screenshot", None):
        shot = f"shots/step-{step:02d}.png"
        (shots.parent / shot).write_bytes(base64.b64decode(state.screenshot))
    return {"step": step, "utc_ns": time.time_ns(), "monotonic_ns": time.monotonic_ns(),
            "page": state.url, "title": getattr(state, "title", ""),
            "thinking": output.thinking, "evaluation": output.evaluation_previous_goal,
            "memory": output.memory, "next_goal": output.next_goal,
            "actions": actions, "targets": targets, "screenshot": shot}


def json_part(text):
    """The JSON object inside a reply: drops ```json fences and any sentence before or after it."""
    t = (text or "").strip()
    start, end = t.find("{"), t.rfind("}")
    return t[start:end + 1] if start != -1 and end > start else t


def clean_replies(llm, log_path):
    """Haiku only. Its output schema cannot be enforced through OpenRouter (see run_openrouter.py), so
    Browser-Use reads the raw text, and a code fence or a sentence around the JSON fails the whole step.
    Here the JSON object is cut out before Browser-Use validates it. The reply's content is unchanged.
    Each cleaned or still-failing reply is logged to llm_replies.jsonl."""
    original, cache = llm.ainvoke, {}

    def tolerant(fmt):
        if fmt not in cache:
            def model_validate_json(cls, data, *args, **kwargs):
                raw = data.decode() if isinstance(data, bytes) else data
                part = json_part(raw)
                try:
                    out = fmt.model_validate_json(part, *args, **kwargs)
                except Exception as exc:
                    with log_path.open("a", encoding="utf-8") as fh:
                        study.jsonl(fh, {"utc_ns": time.time_ns(), "status": "failed",
                                         "error": f"{type(exc).__name__}: {str(exc)[:300]}", "raw": raw[:4000]})
                    raise
                if part != raw.strip():
                    with log_path.open("a", encoding="utf-8") as fh:
                        study.jsonl(fh, {"utc_ns": time.time_ns(), "status": "cleaned",
                                         "removed_before": raw.strip()[:raw.strip().find("{")][:300],
                                         "removed_after": raw.strip()[raw.strip().rfind("}") + 1:][:300]})
                return out
            cache[fmt] = type(fmt.__name__, (fmt,), {"__module__": fmt.__module__,
                                                     "model_validate_json": classmethod(model_validate_json)})
        return cache[fmt]

    async def ainvoke(messages, output_format=None, **kwargs):
        return await original(messages, tolerant(output_format) if output_format else None, **kwargs)

    object.__setattr__(llm, "ainvoke", ainvoke)
    return llm


async def run_one(pw, job, folder, cfg):
    from browser_use import Agent, Browser, Tools

    folder.mkdir()
    study.write_json(folder / "job.json", job)
    shots = folder / "shots"
    shots.mkdir()
    started = time.monotonic()
    result = {"status": "error", "recorder_attached": False, "recorder_errors": 0}
    recorder = None
    try:
        with (folder / "requests.jsonl").open("w", encoding="utf-8") as network, \
                (folder / "actions.jsonl").open("w", encoding="utf-8") as actions:
            try:
                async with study.browser_session(pw, folder / "netlog.json") as (chrome, cdp):
                    recorder = study.Recorder(chrome.contexts[0], network)
                    recorder.step = 0  # start-page load
                    result["recorder_attached"] = True
                    domains = job["allowed_domains"]
                    session = Browser(cdp_url=cdp, keep_alive=True,
                                      allowed_domains=(domains + [f"*.{d}" for d in domains]) if domains else None)
                    tools = Tools(exclude_actions=EXCLUDED_ACTIONS)

                    async def on_plan(state, output, step):
                        recorder.step = step
                        try:
                            study.jsonl(actions, step_record(state, output, step, shots))
                        except Exception as exc:  # logging must never stop a run
                            study.jsonl(actions, {"step": step, "log_error": f"{type(exc).__name__}: {exc}"})

                    async def begin_step(_agent):
                        recorder.step = None

                    llm = study.make_llm("openrouter", cfg["model"], cfg["temperature"], cfg["route"],
                                         cfg["reasoning_effort"])
                    if cfg["model"].startswith("anthropic/"):
                        llm = clean_replies(llm, folder / "llm_replies.jsonl")
                    agent = Agent(task=job["prompt"], llm=llm, browser_session=session, tools=tools,
                                  use_vision=False, max_actions_per_step=1, register_new_step_callback=on_plan,
                                  calculate_cost=True, use_judge=False, directly_open_url=False,
                                  initial_actions=[{"navigate": {"url": job["start_url"], "new_tab": False}}])
                    try:
                        history = await asyncio.wait_for(agent.run(max_steps=common.MAX_STEPS,
                                                                   on_step_start=begin_step), common.TIMEOUT)
                    except asyncio.TimeoutError:
                        raise study.AgentTimeout from None
                    result.update(status="agent_done" if history.is_done() else "incomplete",
                                  final=history.final_result(), steps=history.number_of_steps(),
                                  agent_says_success=history.is_successful())
                    usage = getattr(history, "usage", None)
                    if usage is not None:
                        result["usage"] = usage.model_dump(mode="json") if hasattr(usage, "model_dump") else str(usage)
                    await asyncio.sleep(0.5)
                    try:
                        await asyncio.wait_for(session.kill(), 10)
                    except Exception:
                        pass
            finally:
                if recorder:
                    result["recorder_errors"] = recorder.errors
                    result["request_count"] = len(recorder.request_ids)
    except study.AgentTimeout:
        result["status"] = "timeout"
    except Exception as exc:
        result.update(status="error", error=f"{type(exc).__name__}: {exc}")
    finally:
        result["duration_seconds"] = round(time.monotonic() - started, 2)
        study.write_json(folder / "result.json", result)
    return result


LAST_PROGRESS = [time.monotonic()]


def start_watchdog(limit_seconds):
    """Ends the process if nothing progresses for limit_seconds. In the Qwen test the runner hung
    while closing the browser after a timeout; an overnight queue must move on to the next model.
    Finished runs are kept; a rerun on the same folder resumes after them."""
    import threading

    def watch():
        while True:
            time.sleep(15)
            if time.monotonic() - LAST_PROGRESS[0] > limit_seconds:
                print(f"Watchdog: no progress for {limit_seconds} s. Exiting so the queue can continue.",
                      flush=True)
                os._exit(3)
    threading.Thread(target=watch, daemon=True).start()


async def run_plan(root, name, stage, limit=None):
    from playwright.async_api import async_playwright

    preset = common.MODELS[name]
    plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
    budget = common.BUDGET[stage]
    config = {**preset, "model_name": name, "stage": stage, "vision": False,
              "headed": os.environ.get("CS105_HEADED") == "1", "budget": budget,
              "steps": common.MAX_STEPS, "timeout_seconds": common.TIMEOUT,
              "browser_use": importlib.metadata.version("browser-use"),
              "playwright": importlib.metadata.version("playwright"), "hashes": common.hashes()}
    config_path = root / "run_config.json"
    async with async_playwright() as pw:
        async with study.browser_session(pw) as (browser, _):
            config["chromium"] = browser.version
        if config_path.exists() and json.loads(config_path.read_text(encoding="utf-8")) != config:
            raise SystemExit("This folder already has a different configuration or code. Use a new folder.")
        study.write_json(config_path, config)
        (root / "runs").mkdir(exist_ok=True)
        started = 0
        for job in plan:
            folder = root / "runs" / job["id"]
            if folder.exists():
                if not (folder / "result.json").exists():
                    study.write_json(folder / "result.json", {"status": "interrupted", "recorder_attached": False})
                continue
            if limit is not None and started >= limit:
                break
            used, done = study.spent(root, preset["price_in"], preset["price_out"])
            if used + (used / done if done else 0.05) > budget:
                print(f"Budget guard: ${used:.2f} used over {done} runs; next run could pass ${budget:.2f}. "
                      "Stopping. Finished runs are kept.", flush=True)
                break
            started += 1
            LAST_PROGRESS[0] = time.monotonic()
            result = await run_one(pw, job, folder, config)
            LAST_PROGRESS[0] = time.monotonic()
            used, _ = study.spent(root, preset["price_in"], preset["price_out"])
            print(f"{job['id']} {result['status']} steps={result.get('steps', '-')} "
                  f"requests={result.get('request_count', 0)} {result['duration_seconds']}s (${used:.2f} used)",
                  flush=True)
            if result["status"] == "error" or not result["recorder_attached"]:
                raise SystemExit(f"Stopped at {folder / 'result.json'}. Keep the attempt in the record.")
            await asyncio.sleep(1)


def check_freeze():
    path = HERE / "freeze.json"
    if not path.exists():
        raise SystemExit("Main runs need a freeze first: python v3/study_v3.py freeze")
    frozen = json.loads(path.read_text(encoding="utf-8"))["sha256"]
    changed = [f for f, h in common.hashes().items() if frozen.get(f) != h]
    if changed:
        raise SystemExit(f"Changed since the freeze: {', '.join(changed)}")


def main():
    parser = argparse.ArgumentParser()
    cmds = parser.add_subparsers(dest="command", required=True)
    p = cmds.add_parser("plan")
    p.add_argument("stage", choices=["pilot", "main"])
    p.add_argument("out", type=Path)
    r = cmds.add_parser("run")
    r.add_argument("out", type=Path)
    r.add_argument("--model", choices=sorted(common.MODELS), required=True)
    r.add_argument("--limit", type=int)
    cmds.add_parser("freeze")
    args = parser.parse_args()

    if args.command == "freeze":
        study.write_json(HERE / "freeze.json", {"frozen_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                                "sha256": common.hashes()})
        print(f"Wrote {HERE / 'freeze.json'}. Email or commit it to yourself before the main runs.")
    elif args.command == "plan":
        personas = common.load_personas()
        args.out.mkdir(parents=True, exist_ok=False)
        jobs = common.build_plan(args.stage, personas)
        study.write_json(args.out / "plan.json", jobs)
        study.write_json(args.out / "personas.json", {"personas": personas})
        study.write_json(args.out / "design.json", dict(stage=args.stage, version=3, seed=common.SEED,
                                                        count=len(jobs)))
        print(f"Prepared {len(jobs)} runs in {args.out}")
    else:
        stage = json.loads((args.out / "design.json").read_text(encoding="utf-8"))["stage"]
        if stage == "main":
            check_freeze()
        study.load_env(ROOT / ".env")
        os.environ["ANONYMIZED_TELEMETRY"] = "false"
        os.environ.setdefault("CS105_HEADED", "1")  # headless runs were blocked in the v1 pilot
        if not os.environ.get("OPENROUTER_API_KEY"):
            raise SystemExit("OPENROUTER_API_KEY is missing from .env.")
        start_watchdog(common.TIMEOUT + 180)  # one run's limit plus browser start and shutdown
        asyncio.run(run_plan(args.out, args.model, stage, args.limit))
        sys.stdout.flush()
        os._exit(0)  # the browser library can hang on exit after a timeout


if __name__ == "__main__":
    main()
