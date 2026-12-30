# Detailed results

[Overview](../README.md) · [Methods](../METHODS.md) · [CLI guide](usage.md) · [Raw responses](../results/)

## Accuracy by model

Each score is the percentage of species for which the **entire normalized response** matches an English name from CBRO, eBird/Clements or AviList (`acceptable_match`). Each complete run covers the same 1,836 species. Blocked, truncated, empty and failed requests stay in the denominator.

Runs span June–December 2026. Each column describes a requested configuration. Reasoning budgets and providers vary across runs. A dash means the model was not evaluated in that mode.

| Model | Reasoning off | Reasoning on |
|-------|-------------:|----------:|
| anthropic/claude-opus-5.5    | — | **88.29%** |
| openai/gpt-6-astra           | — | 83.17% |
| openai/gpt-6.3-astra         | — | 79.30% |
| openai/gpt-5.6-sol           | — | 78.16% |
| openai/gpt-5.5               | 33.44% | 73.04% |
| meta/muse-spark-1.3-contributor | — | 64.49% |
| openai/gpt-6-luna            | — | 53.38% |
| openai/gpt-6.2-sol           | — | 50.44% |
| deepseek/deepseek-v4.1-flash | — | 50.38% |
| anthropic/claude-opus-4.8    | 32.19% | 48.64% |
| google/gemini-3.8-flash      | — | 47.49% |
| google/gemini-3.1-flash-lite | 32.41% | 45.04% |
| anthropic/claude-fable-5.1   | — | 44.01% (512 tokens) |
| deepseek/deepseek-v4-pro     | 30.88% | 42.32% |
| anthropic/claude-sonnet-4.6  | 24.56% | 38.29% |
| openai/gpt-5.4-mini          | 18.79% | 29.30% |
| moonshotai/kimi-k2.6         | 18.95% | 26.09% |
| qwen/qwen3.7-plus            | 20.37% | 29.01% (partial) |
| anthropic/claude-sonnet-5.5  | — | 20.48% |
| mistralai/mistral-small-2603 | 16.34% | 18.85% |
| anthropic/claude-haiku-5.5   | — | 15.96% |

Qwen’s reasoning run stopped after 655 species and is excluded from full-run comparisons. Sonnet’s score includes 418 provider blocks. The Fable score is from the original September run.

[December Fable rerun and paired comparison](../results/fable_512_vs_2048.md)

## Run history and execution notes

The original `no_reasoning` and `reasoning` snapshots are dated
2026-06-24 and 2026-06-29 (see the `benchmarks-*` git tags); Fable 5.1 and
GPT-5.6 were added on 2026-09-02 for v1.1; Gemini 3.8 Flash and GPT-6 Astra were
added on 2026-09-08 for v1.2; DeepSeek V4.1 Flash and Muse Spark 1.3 Contributor
were added on 2026-09-15; Claude Opus 5.5, Claude Sonnet 5.5, Claude Haiku 5.5,
GPT-6 Luna, and GPT-6.2 Sol were added on 2026-12-12 for v1.3. The GPT-6.3 Astra
run finished on 2026-12-14.

### GPT-6.3 Astra run

GPT-6.3 Astra ran through the OpenRouter Batch API with requested reasoning
effort `minimal`, temperature 0, and a 2,048-token limit. It returned an
acceptable name for 1,456 of 1,836 species (79.30%) and matched the CBRO name
exactly for 1,421 species (77.40%). On the same species, GPT-6 Astra had 71
more acceptable matches (3.87 percentage points).
[Per-species results](../results/openai--gpt-6.3-astra_reasoning_batch.csv)
and [run manifest](../results/openai--gpt-6.3-astra_reasoning_batch.manifest.json).

### Notes on the 2026-12-12 runs

- **Switch from batch to synchronous requests.** GPT-6 Luna, Claude Opus 5.5,
  and Claude Sonnet 5.5 were started on the asynchronous Batch API and moved to
  synchronous requests because the batches were taking too long. Luna and Opus
  were run in full synchronously, and their earlier batch answers are not used.
  Sonnet is a **mixed run**: 1,400 species come from batches and 436 from
  synchronous requests, identified per row by `execution_mode` and `batch_id`.
  Claude Haiku 5.5 and GPT-6.2 Sol ran entirely in batches. Prompt, reasoning effort,
  temperature, and token limit were the same in both modes. On the 200 species
  Luna answered both ways, accuracy was similar (131 batch vs. 133 synchronous).
- **Blocked responses.** The provider's content filter stopped 418 Claude Sonnet
  5.5 responses (22.8%) and 5 Claude Haiku 5.5 responses before completion
  (`finish_reason: content_filter`). They are scored as `blocked`, remain in the
  denominator, and were not rerun.
- **Output format.** Sonnet 5.5 and Haiku 5.5 often wrote their deliberation in
  the answer despite the name-only instruction (about 64% and 56% of responses).
  Such answers do not match even when they end with the right name, so these two
  scores reflect instruction following as well as bird knowledge.

## Error counts by model and reasoning mode

### Error types — no_reasoning

| Model | correct | intra_genus | intra_family | intra_order | hallucinated | API error | truncated |
|-------|--------:|------------:|-------------:|------------:|-------------:|----------:|----------:|
| openai/gpt-5.5               | 614 | 143 | 350 | 255 | 474 | 0 | 0 |
| anthropic/claude-opus-4.8    | 591 | 172 | 389 | 231 | 453 | 0 | 0 |
| google/gemini-3.1-flash-lite | 595 | 154 | 401 | 222 | 464 | 0 | 0 |
| deepseek/deepseek-v4-pro     | 567 | 121 | 336 | 252 | 557 | 3 | 0 |
| anthropic/claude-sonnet-4.6  | 451 | 139 | 342 | 234 | 670 | 0 | 0 |
| openai/gpt-5.4-mini          | 345 |  63 | 235 | 248 | 945 | 0 | 0 |
| moonshotai/kimi-k2.6         | 348 | 107 | 271 | 341 | 761 | 0 | 8 |
| qwen/qwen3.7-plus            | 374 |  82 | 221 | 170 | 989 | 0 | 0 |
| mistralai/mistral-small-2603 | 300 |  53 | 297 | 265 | 921 | 0 | 0 |

### Error types — reasoning

| Model | correct | intra_genus | intra_family | intra_order | hallucinated | API error | truncated | blocked |
|-------|--------:|------------:|-------------:|------------:|-------------:|----------:|----------:|--------:|
| anthropic/claude-opus-5.5    | 1621 |  37 |  62 |  33 |  83 | 0 |   0 |   0 |
| openai/gpt-6-astra           | 1527 |  63 |  81 |  40 | 125 | 0 |   0 |   0 |
| openai/gpt-6.3-astra         | 1456 |  70 |  88 |  48 | 174 | 0 |   0 |   0 |
| openai/gpt-5.6-sol           | 1435 |  74 | 102 |  39 | 181 | 0 |   5 |   0 |
| openai/gpt-5.5               | 1341 |  91 | 117 |  71 | 214 | 0 |   2 |   0 |
| meta/muse-spark-1.3-contributor | 1184 | 101 | 163 | 113 | 275 | 0 |   0 |   0 |
| openai/gpt-6-luna            |  980 | 104 | 196 |  94 | 462 | 0 |   0 |   0 |
| openai/gpt-6.2-sol           |  926 | 155 | 263 | 127 | 365 | 0 |   0 |   0 |
| deepseek/deepseek-v4.1-flash |  925 |  87 | 188 | 103 | 147 | 0 | 385 |   0 |
| anthropic/claude-opus-4.8    |  893 | 182 | 316 | 136 | 302 | 0 |   7 |   0 |
| google/gemini-3.8-flash      |  872 | 187 | 280 | 134 | 361 | 0 |   2 |   0 |
| google/gemini-3.1-flash-lite |  827 | 182 | 317 | 137 | 373 | 0 |   0 |   0 |
| anthropic/claude-fable-5.1   |  808 | 147 | 290 | 187 | 374 | 0 |  30 |   0 |
| deepseek/deepseek-v4-pro     |  777 | 115 | 289 | 211 | 365 | 7 |  72 |   0 |
| anthropic/claude-sonnet-4.6  |  703 | 138 | 338 | 205 | 449 | 0 |   3 |   0 |
| openai/gpt-5.4-mini          |  538 | 104 | 200 | 153 | 841 | 0 |   0 |   0 |
| moonshotai/kimi-k2.6         |  479 |  69 | 190 | 191 | 315 | 4 | 588 |   0 |
| qwen/qwen3.7-plus *(partial)* | 190 |  37 | 101 |  10 | 315 | 2 |   0 |   0 |
| anthropic/claude-sonnet-5.5  |  376 |  60 |  81 |  22 | 879 | 0 |   0 | 418 |
| mistralai/mistral-small-2603 |  346 |  86 | 269 | 192 | 900 | 0 |  43 |   0 |
| anthropic/claude-haiku-5.5   |  293 |  36 |  93 |  44 | 1365 | 0 |   0 |   5 |

The `truncated` column counts rows with `generation_status=truncated`. In the reasoning runs, the API returned `finish_reason=length` for 578 Kimi K2.6 responses and 67 DeepSeek V4 Pro responses. The saved CSVs flag another 10 and 5 responses, respectively, as truncated despite a different or missing finish reason. This brings the totals to 588 and 72. Rows classified as API errors are counted separately.

Counts include all 1,836 species except for Qwen’s partial reasoning run (655). The DeepSeek V4.1 Flash row totals 1,835 because one empty response is omitted from the displayed categories. It remains in the accuracy denominator. The Fable row uses the original 512-token run.

[Historical v1.3 leaderboard](../assets/charts/vertical_brand_leaderboard_aa_style_v1_3.png)
