# Brazilian Birds Bench

Can a language model give the English name of a Brazilian bird from its Portuguese name alone?

**1,836 species · 21 models · Portuguese → English · Zero-shot · No tools or retrieval**

I wanted to rename my bird photos. [The truth about the thrush?](https://toucantalks.com/the-truth-about-the-thrush) is the story of how I ended up building this benchmark.

[Results by model](docs/results.md) · [Methods](METHODS.md) · [CLI guide](docs/usage.md) · [Dataset](src/data/benchmark_dataset.csv) · [Raw responses](results/) · [Citation](CITATION.cff)

## Results

![Accuracy on 1,836 species for 20 models with complete reasoning runs. Claude Opus 5.5 led at 88.29%, followed by GPT-6 Astra at 83.17% and GPT-6.3 Astra at 79.30%.](assets/charts/accuracy_2026.png)

- **Claude Opus 5.5** returned an accepted name for 1,621 species (88.29%), the highest score among complete runs.
- **All eight models with complete runs in both modes** scored higher with reasoning enabled. GPT-5.5 went from 614 to 1,341 correct answers, a gain of 727 species.

Each score is the percentage of species for which the **entire normalized response** matches an English name from CBRO, eBird/Clements or AviList (`acceptable_match`). Each complete run covers the same 1,836 species. Blocked, truncated, empty and failed requests stay in the denominator.

The [full results table](docs/results.md#accuracy-by-model) includes Qwen’s partial run, which stopped after 655 species. The [execution notes](docs/results.md#run-history-and-execution-notes) document changes in settings and providers.

## What changes the score?

### Which names count?

GPT-5.5 gave two different English names for *sabiá-ferreiro* (*Turdus subalaris*).

| GPT-5.5 run | Response | Accepted by |
| --- | --- | --- |
| [Reasoning off](results/openai--gpt-5.5_no_reasoning.csv) | Blacksmith Thrush | eBird/Clements and AviList |
| [Reasoning on](results/openai--gpt-5.5_reasoning.csv) | Eastern Slaty Thrush | CBRO |

Both answers are correct. For **189 of the 1,836 species**, the checklists give more than one English name even after normalization. Scoring against CBRO alone would have rejected 43 of GPT-5.5’s correct answers in the reasoning run.

The [reference dataset](src/data/benchmark_dataset.csv) starts with 1,971 CBRO entries. The evaluation includes the 1,836 matched to both other checklists by scientific name or a conservative fallback for genus changes. The scorer records both CBRO-only matches (`exact_match`) and matches to any of the three sources (`acceptable_match`). A legitimate name absent from all three can still be marked wrong.

### How much does extra text affect the score?

The system prompt was the same for every species.

> You are an ornithology expert. When given a Brazilian Portuguese bird common name, respond with only its English common name. Do not include any explanation, punctuation, or additional text.

Some responses included an explanation before giving the right name. As a diagnostic, the table below compares the official score with a second reading of the same responses using only the last non-empty line of each completed generation.

| Selected run | Full response (official) | Last line | Extra correct answers |
| --- | ---: | ---: | ---: |
| [Claude Sonnet 5.5](results/anthropic--claude-sonnet-5.5_reasoning.csv) | 20.48% | 51.53% | +570 |
| [Claude Haiku 5.5](results/anthropic--claude-haiku-5.5_reasoning_batch.csv) | 15.96% | 25.33% | +172 |
| [Claude Fable 5.1, 512 tokens](results/anthropic--claude-fable-5.1_reasoning_batch.csv) | 44.01% | 45.10% | +20 |

For Sonnet, 570 additional responses ended with an accepted name. The 418 blocked requests remain failures under both rules.

[Reproduce this check](docs/usage.md#reproduce-the-last-line-diagnostic)

### Does a larger output limit help?

Claude Fable 5.1 hit the output limit 30 times in September. A December rerun with a higher limit had just one truncation, yet returned 36 fewer accepted names.

| Fable 5.1 run | Output limit | Mean output tokens | Truncated | Correct | Accuracy |
| --- | ---: | ---: | ---: | ---: | ---: |
| September 2 | 512 | 31.70 | 30 | 808 | 44.01% |
| December 26 | 2,048 | 37.39 | 1 | 772 | 42.05% |

The runs disagreed on which answers were correct for **246 species**. The first run alone got 141 right and the second alone got 105 right. Both used the same dataset, prompt and requested effort (`low`). The dates, code revisions and batch sizes differed, and routing was automatic. These runs cannot isolate the effect of the token limit.

[Paired analysis and examples](results/fable_512_vs_2048.md) · [Comparison script](scripts/compare_fable.py)

### How comparable are the runs?

- **Reasoning effort.** Some configurations specify token budgets and others use effort labels. Even at the same requested `minimal` effort, median completion length was 125 tokens for GPT-5.6 Sol and 9 for GPT-6.2 Sol. Token counts alone cannot explain the accuracy gap.
- **Delivery.** The score includes the ability to return a usable answer through the API. The benchmark classified 588 Kimi K2.6 responses as truncated in the reasoning run. Sonnet 5.5 used both batch and synchronous requests. See the [execution notes](METHODS.md#execution-mode-of-the-v13-runs).
- **Uncertainty.** There is one generation per species per configuration. Bootstrapping species describes variation across birds. Repeated runs would be needed to measure variation across calls. Public checklists may also appear in training data. The benchmark does not measure how often a species appeared there.

## Reproduce the results

With Python 3.12+ and [uv](https://docs.astral.sh/uv/), compare the saved GPT-5.5 runs locally. This requires no API keys or new model calls.

```bash
git clone https://github.com/brdsio/brazilian-birds-bench.git
cd brazilian-birds-bench
uv sync
uv run bbb stats \
  --input results/openai--gpt-5.5_no_reasoning.csv \
  --input results/openai--gpt-5.5_reasoning.csv
```

Expect 33.44% and 73.04%. Add `--metric exact_match` for CBRO-only scoring. To reproduce the Fable report, run `uv run python -m scripts.compare_fable`. Use the checked-in dataset for historical comparisons. Rebuilding it can pick up newer taxonomy records.

To [regenerate the chart](docs/usage.md#regenerate-the-readme-chart), run `uv run scripts/plot_accuracy.py`. See the [CLI guide](docs/usage.md) to build the dataset, evaluate a model or audit its answers.

## Methodology and citation

The v1.3 results and the frozen v1.0 experimental protocol, statistical
procedure, limitations, and reproducibility notes are documented in
[METHODS.md](METHODS.md). Citation
metadata is provided in [CITATION.cff](CITATION.cff).

## License

The code is distributed under the [MIT License](LICENSE). The CBRO checklist,
eBird taxonomy, and AviList checklist retain their own terms; see their
respective sources before redistribution.
