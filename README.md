# Telling the Agent Too Much

This is my CS 105 final project. I wanted to know whether browser agents pass a person's sensitive reasons on to the websites they visit.

I wrote 12 fictional requests, like asking for something to wear on your head during chemotherapy. Each one has two versions. The open version gives the reason and leaves the agent to figure out what to search for. The woven version has the same text, plus a practical phrase to search for (for example "a soft cotton beanie"). I ran each on four models, which came to 96 live browsing sessions, and recorded every request the browser made.

Result: a sensitive word reached a website in 30 of 48 open runs and 11 of 48 woven runs. That is 40 points fewer (95% CI 25 to 54), with no clear change in how often the agent found a usable answer (30 vs 34 of 48).

## What's here
- `experiment/` has the prompts, code, and per-run results. Start with `experiment/README.md`.
- `study.py`, `analyze.py`, `analyze_safe.py` and `run_openrouter.py` are the browser and request-matching helpers that `experiment/` uses.
- `requirements.txt` lists the packages. `.env.example` shows where an OpenRouter key goes (my real `.env` isn't in the repo).

To redo the analysis from the saved results:

```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python experiment/analyze_v3.py summarize experiment/runs/main-luna experiment/runs/main-haiku experiment/runs/main-deepseek experiment/runs/main-glm
```

All the people in the prompts are made up.
