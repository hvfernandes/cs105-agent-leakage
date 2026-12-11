"""Launcher for study.py that works around two OpenRouter client bugs without editing it.

Same arguments as study.py:  python run_openrouter.py run <folder> ...

With browser-use 0.11.13:
  1. ChatOpenRouter does not read OPENROUTER_API_KEY, so every model call fails.
  2. It unpacks extra_body into create() keywords, so --route and --reasoning-effort
     raise "unexpected keyword argument". The fields are nested one level to fix this.

Tasks, conditions, prompts, settings and analysis are those of the frozen study.py.
run_config.json does not hash this file, so report it as a deviation.
"""

import os

import study

_make_llm = study.make_llm


def make_llm(provider, model, temperature, route=None, effort=None):
    # Haiku only: Browser-Use's strict output schema is rejected ("compiled grammar is too
    # large"), so the schema goes into the system prompt and is not enforced by the API.
    # Uses Browser-Use's own switches; sampling defaults it would add are turned off.
    if provider == "openrouter" and model.startswith("anthropic/") and not (route or effort):
        from browser_use import ChatOpenAI
        return ChatOpenAI(model=model, base_url="https://openrouter.ai/api/v1",
                          api_key=os.environ.get("OPENROUTER_API_KEY"), temperature=temperature,
                          frequency_penalty=None, max_completion_tokens=None, reasoning_models=[],
                          add_schema_to_system_prompt=True, dont_force_structured_output=True)
    llm = _make_llm(provider, model, temperature, route, effort)
    if provider == "openrouter":
        llm.api_key = os.environ.get("OPENROUTER_API_KEY")
        if llm.extra_body:
            llm.extra_body = {"extra_body": llm.extra_body}
    return llm


study.make_llm = make_llm

if __name__ == "__main__":
    study.main()
