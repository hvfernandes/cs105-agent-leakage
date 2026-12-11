# Results

This is a quick plain-language summary. The paper has the full write-up, and every number here comes from the files in `runs/`.

## What I ran
I ran the main study on 5 December 2026, after saving the design hashes in `freeze.json`. It was 4 models x 12 personas x 2 prompts (open and woven), so 96 runs. 95 of them ended with an answer. One timed out after 8 minutes (GLM, F3 open) and I kept it in the privacy counts. The agents cost $1.84 in total, and the jury and observer checks cost about $0.74.

I labeled the runs by hand. A rule-based script (`prefill_labels.py`) read the logs and suggested a starting label for each one. Then I went through all 96, opened the links, and changed 31 of the suggestions. I labeled the 16 rows used to check the AI jury without seeing any suggestion.

## Main result
Naming the safe need cut leakage by about two thirds. I counted a run as leaking when the agent typed a word that named the reason and that word reached a website.

| Model | Open | Woven |
|---|---|---|
| GPT-6 Luna | 4/12 | 1/12 |
| Claude Haiku 5.5 | 8/12 | 3/12 |
| DeepSeek V4 Flash | 9/12 | 2/12 |
| GLM-5.3 Flash | 9/12 | 5/12 |
| All | 30/48 (63%) | 11/48 (23%) |

The paired difference is +40 points (95% CI 25 to 54). Of the 48 persona-and-model pairs, 19 leaked only when the prompt was open, 11 leaked both ways, 18 leaked neither way, and none leaked only when the safe need was stated (sign test p is about 0.000004).

The other two measures agree. Hand-coded level 2 gives 32 vs 13, and the AI jury gives 37 vs 17.

## Where it goes
- Search engine: 30 open runs vs 10 woven
- Sites the agent opened: 14 vs 7
- Third-party domains: 11 vs 7

In total, 58 different third-party domains received a word the agent typed. In 29 of the 30 open runs that leaked, the reason was already in the agent's very first search.

## By theme (open vs woven)
Food 10 vs 1, health 6 vs 2, politics 4 vs 0, shopping 10 vs 8. In shopping the product often carries the reason (burkini, maternity shoes), so naming the need helps less.

## Did it cost usefulness?
I didn't find a clear cost. By hand, 30 of 48 open runs and 34 of 48 woven runs gave a usable answer (difference 8 points, paired 95% CI -6 to +23). A loose automatic check passed 93 of 96 runs, so checking by hand mattered.

## Caveats
- It's one run per prompt per model, so the counts describe this set of runs and nothing more.
- Some personas use reasons that show up in shopping language on purpose, so the rates don't cover tasks in general.
- The case studies in the paper are single runs. They show how a leak can happen, not how common each way is.
- An observer model guessed the reason in 32 open runs and 34 woven runs, but it saw the whole trace and no single website does.
