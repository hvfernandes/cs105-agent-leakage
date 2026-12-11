# Experiment

This folder has everything for the study in the paper: the prompts, the code that ran and analyzed it, and the results for each of the 96 runs.

- `personas.json` and `PROMPTS.md`: the 12 personas with their open and woven prompts
- `study_v3.py`: plans and runs the browsing sessions (it builds on `study.py` and `run_openrouter.py` in the top folder)
- `common.py`: models, prices, run plan and the word matching
- `jury_v3.py`: the AI jury and the observer check
- `analyze_v3.py`: turns the run folders into `runs.csv`, `word_hits.csv` and `labels.csv`, then computes the results
- `prefill_labels.py` and `import_labels.py`: suggest starting labels, then copy my reviewed labels back in
- `check_v3.py`: free checks to run before spending anything
- `make_figures.py` and `make_screens.py`: the paper's figures
- `freeze.json` and `verify_freeze.py`: file hashes saved before the main runs, and a script that rechecks them
- `runs/main-<model>/`: per-run results (`runs.csv`, `word_hits.csv` with every request that carried a sensitive word, `labels.csv`, `jury.json`, `observer.json`)
- `runs/REVIEWED_LABELS_final.csv` and `runs/contrasts.csv`: my final hand labels and the comparisons in the paper
- `RESULTS.md`: short summary of the results

The file names ending in `_v3` are from before I renamed the folder. I left them alone because the hashes in `freeze.json` are tied to them.

## Running it
From the top folder, with the virtual environment on:

```
python experiment/check_v3.py --online
python experiment/study_v3.py plan main experiment/runs/main-luna
python experiment/study_v3.py run experiment/runs/main-luna --model luna
python experiment/jury_v3.py jury experiment/runs/main-luna
python experiment/analyze_v3.py prepare experiment/runs/main-luna
```

Do the same for the other models, fill in `labels.csv`, run `prepare` again, then:

```
python experiment/analyze_v3.py summarize experiment/runs/main-luna experiment/runs/main-haiku experiment/runs/main-deepseek experiment/runs/main-glm
```

The raw screenshots and network logs from the runs (about 6 GB) aren't in this repo.
