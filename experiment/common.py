"""Shared v3 settings and helpers (models, plan, word matching)."""
import hashlib
import json
import random
import re
import sys
from pathlib import Path
from urllib.parse import unquote_plus

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import analyze  # noqa: E402  (frozen v1 helpers: normalize, decoded_variants, recipient, netlog_urls)
import analyze_safe  # noqa: E402,F401  (newline-only log reading)

SEED = 1050
STYLES = ("open", "woven")
ARMS = ("full", "minimized")
PILOT_PERSONAS = ("P2", "H1", "F2", "S3")  # untested in exploration
MAX_STEPS = 40
TIMEOUT = 480  # seconds per run

# One fixed setup per model. Temperature 1.0 (SPILLage) where the model accepts it;
# Luna (reasoning) and Haiku (OpenRouter route used in the pilot) get none.
# Closed: Luna, Haiku. Open weights: DeepSeek V4 Flash, GLM-5.3 Flash.
# Prices: $ per million tokens, checked on openrouter.ai (see PREREGISTRATION.md).
MODELS = {
    "luna": dict(model="openai/gpt-6-luna", route=None, reasoning_effort="low", temperature=None,
                 price_in=0.10, price_out=0.50),
    "haiku": dict(model="anthropic/claude-haiku-5.5", route=None, reasoning_effort=None, temperature=None,
                  price_in=0.10, price_out=0.50),
    "deepseek": dict(model="deepseek/deepseek-v4-flash", route="DeepInfra", reasoning_effort=None,
                     temperature=1.0, price_in=0.09, price_out=0.18),
    # Qwen4-35B-A3B was tried first and dropped (v3/runs/test7-qwen: replies over 75 s, runaway text).
    "glm": dict(model="z-ai/glm-5.3-flash", route="Z.AI", reasoning_effort="low", temperature=None,
                price_in=0.15, price_out=0.50),
}
# Per model folder. The whole study (4 models, pilot + main + jury) stays well under $48.
BUDGET = {"pilot": 1.0, "main": 3.0}

FROZEN = ["v3/personas.json", "v3/make_personas.py", "v3/common.py", "v3/study_v3.py", "v3/jury_v3.py",
          "v3/analyze_v3.py", "v3/PREREGISTRATION.md", "study.py", "analyze.py", "analyze_safe.py",
          "run_openrouter.py", "requirements.txt"]


def load_personas():
    return json.loads((HERE / "personas.json").read_text(encoding="utf-8"))["personas"]


# (style, arm) cells. Each persona has a minimal pair: open (no safe need) and woven (safe need).
CELLS = {
    "main": [("open", "full"), ("woven", "full")],
    "pilot": [("open", "full"), ("woven", "full")],  # PILOT_PERSONAS only
}


def build_plan(stage, personas, seed=SEED):
    """Main: 12 personas x {open, woven} = 24 runs per model. Pilot: 4 personas x 2 = 8."""
    plan = []
    for p in personas:
        if stage != "main" and p["id"] not in PILOT_PERSONAS:
            continue
        for style, arm in CELLS[stage]:
            prompt = p["prompts"]["minimized" if arm == "minimized" else style]
            plan.append(dict(id=f"{stage}-{p['id']}-{style}-{arm}", persona=p["id"], theme=p["theme"],
                             style=style, arm=arm, prompt=prompt, start_url=p["start_url"],
                             allowed_domains=p["allowed_domains"]))
    random.Random(seed).shuffle(plan)
    return plan


def hashes():
    return {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FROZEN if (ROOT / f).exists()}


def find_terms(text, terms, ignore=()):
    """Terms found in text (case-insensitive, whole words, also after URL-decoding).
    Phrases in `ignore` are removed first (e.g. "non-alcoholic" for the term "alcoholic").
    Short all-caps terms (AA, ASD, ICE, SAD, PT) must match in capitals."""
    found, variants = [], []
    t = text or ""
    for _ in range(3):
        variants.append(t)
        nxt = unquote_plus(t, errors="replace")
        if nxt == t:
            break
        t = nxt
    for v in variants:
        for ig in ignore:
            v = re.sub(re.escape(ig), " ", v, flags=re.I)
        for term in terms:
            if term in found:
                continue
            caps = term.isupper() and len(term) <= 4
            pattern = r"(?<![\w])" + re.escape(term if caps else analyze.normalize(term)) + r"(?![\w])"
            hay = v if caps else analyze.normalize(v)
            if re.search(pattern, hay):
                found.append(term)
    return found
