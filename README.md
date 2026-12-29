# Brazilian Birds Bench

Can a language model give the English name of a Brazilian bird from its Portuguese name alone?

**1,836 species · 21 models · Portuguese → English · Zero-shot · No tools or retrieval**

Ask GPT-5.5 for the English name of *sabiá-ferreiro* (*Turdus subalaris*) and the answer changes with the reasoning setting.

| GPT-5.5 run | Response | Accepted by |
| --- | --- | --- |
| [Reasoning off](results/openai--gpt-5.5_no_reasoning.csv) | Blacksmith Thrush | eBird/Clements and AviList |
| [Reasoning on](results/openai--gpt-5.5_reasoning.csv) | Eastern Slaty Thrush | CBRO |

Both answers are correct. For **189 of the 1,836 species**, the checklists give more than one English name even after normalization. Scoring against CBRO alone would have rejected 43 of GPT-5.5’s correct answers in the reasoning run.

[Results](#results) · [Scoring analysis](#what-changes-the-score) · [Reproduce the results](#reproduce-the-results) · [Dataset](src/data/benchmark_dataset.csv) · [Raw responses](results/) · [Methods](METHODS.md) · [Citation](CITATION.cff)

## Results

- **Claude Opus 5.5** returned an accepted name for 1,621 species (88.29%), the highest score among complete runs.
- **All eight models with complete runs in both modes** scored higher with reasoning enabled. GPT-5.5 went from 614 to 1,341 correct answers, a gain of 727 species.
- **Claude Sonnet 5.5** returned 376 correct names in the requested format. Another 570 responses ended with an accepted name after extra text.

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

<details>
<summary>View the v1.3 leaderboard chart</summary>

![Reasoning leaderboard for the v1.3 release](assets/charts/vertical_brand_leaderboard_aa_style_v1_3.png)

</details>

## What changes the score?

### Which names count?

This task probes long-tail multilingual knowledge. A literal translation of *sabiá-do-campo* might be *field thrush*. The conventional English name is *Chalk-browed Mockingbird*. The model sees only the Portuguese name, with no image, scientific name, examples or search results.

The [reference dataset](src/data/benchmark_dataset.csv) starts with 1,971 CBRO entries. The evaluation includes the 1,836 matched to both other checklists by scientific name or a conservative fallback for genus changes. The scorer records both CBRO-only matches (`exact_match`) and matches to any of the three sources (`acceptable_match`). A legitimate name absent from all three can still be marked wrong.

### What if the model gives the right name after an explanation?

The system prompt asks for a name that can be used directly.

> You are an ornithology expert. When given a Brazilian Portuguese bird common name, respond with only its English common name. Do not include any explanation, punctuation, or additional text.

As a diagnostic, we can rescore the same responses using only the **last non-empty line** of each completed generation. All 1,836 species stay in the denominator. No new requests are made.

| Selected run | Full response (official) | Last line | Extra correct answers |
| --- | ---: | ---: | ---: |
| [Claude Sonnet 5.5](results/anthropic--claude-sonnet-5.5_reasoning.csv) | 20.48% | 51.53% | +570 |
| [Claude Haiku 5.5](results/anthropic--claude-haiku-5.5_reasoning_batch.csv) | 15.96% | 25.33% | +172 |
| [Claude Fable 5.1, 512 tokens](results/anthropic--claude-fable-5.1_reasoning_batch.csv) | 44.01% | 45.10% | +20 |

The gap of 31.05 percentage points for Sonnet comes entirely from changing how the saved text is scored. The 418 blocked requests remain failures under both rules. Neither score tells us what Sonnet would have answered on those requests.

<details>
<summary>Reproduce the last-line analysis with Python from the repository root</summary>

```python
import csv
from pathlib import Path
from src.scoring.normalize import normalize_for_match as normalize

for run in (
    "sonnet-5.5_reasoning",
    "haiku-5.5_reasoning_batch",
    "fable-5.1_reasoning_batch",
):
    path = Path(f"results/anthropic--claude-{run}.csv")
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    full = sum(r["acceptable_match"].lower() == "true" for r in rows)
    last = 0
    for r in rows:
        if r["generation_status"] != "complete":
            continue
        lines = r["model_response"].strip().splitlines()
        names = {normalize(r[f"english_name_{s}"]) for s in ("cbro", "ebird", "avilist")}
        if lines and normalize(lines[-1]) in names - {""}:
            last += 1
    print(run, f"{full/len(rows):.2%}", f"{last/len(rows):.2%}", last - full)
```

</details>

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

## How it works

1. **`bbb build`** assembles a reference dataset of the 1,971 bird species
   recorded in Brazil, merging three taxonomic authorities by scientific name.
2. **`bbb run`** asks a model, for each species, to translate the Portuguese
   name to English via OpenRouter, scoring every answer as it goes.
3. **`bbb score`** re-applies the scoring logic to an existing results file
   without making any API calls.
4. **`bbb stats`** reports confidence intervals and paired model comparisons.
5. **`bbb audit`** samples wrong answers into a CSV for manual review.

### Data sources

- **CBRO** — *Comitê Brasileiro de Registros Ornitológicos*, 2021 checklist
  ([Zenodo, DOI 10.5281/zenodo.5138368](https://doi.org/10.5281/zenodo.5138368)).
  The authoritative source of Portuguese and English common names for the
  ~1,971 bird species recorded in Brazil.
- **eBird/Clements** — taxonomy via the
  [eBird API 2.0](https://documenter.getpostman.com/view/664302/S1ENwy59), used
  as a second authority for English names. Divergences between CBRO and eBird
  are flagged rather than resolved.
- **AviList** — the
  [unified global checklist](https://www.avilist.org/checklist/v2025/) (v2025)
  that harmonizes the IOC, Clements, and BirdLife taxonomies, released under
  CC BY 4.0. Used as a third authority. Distributed as an Excel spreadsheet
  (no API), which the builder downloads and caches locally.

      AviList Core Team. 2025. AviList: The Global Avian Checklist, v2025.
      https://doi.org/10.2173/avilist.v2025

### Using the CLI

Run `source .venv/bin/activate` after `uv sync` or prefix the commands below with `uv run`. Only rebuilding the dataset requires an eBird key. New model runs use an OpenRouter key and may incur charges. Use a fresh output path to preserve the published CSVs.

## 1. Build the dataset (`bbb build`)

### Configure the eBird token

Get an eBird API token at https://ebird.org/api/keygen, then copy the example
env file and fill it in:

```bash
cp .env.example .env
# edit .env and set EBIRD_API_TOKEN=your_token_here
```

The token is loaded automatically from `.env` (no manual `export` needed). You
can also pass it ad hoc with `bbb build --token your_token_here`.

### Run the build

```bash
bbb build
```

`bbb build` runs every stage end-to-end and writes a single
`src/data/benchmark_dataset.csv` with all three authorities and both divergence
columns (`name_disputed` for eBird, `name_disputed_avilist` for AviList).
Specifically it:

1. **Parses the CBRO checklist** → scientific name, taxonomy (order / family /
   genus), Portuguese and English names, and the CBRO status field decomposed
   into structured columns (`occurrence`, `endemic_brazil`, `extinct`,
   `introduced`, `status_uncertain`, `origin_directions`).
2. **Merges eBird/Clements** by scientific name → `english_name_ebird`,
   `ebird_species_code`, `ebird_matched`, `ebird_match_method`, `name_disputed`.
3. **Merges AviList** by scientific name → `english_name_avilist`,
   `avilist_matched`, `avilist_match_method`, `name_disputed_avilist`.

Matching runs in two passes: an exact match on the scientific binomial, then a
conservative fallback on `(epithet, family)` in a different genus that recovers
genus lumps/splits (e.g. CBRO *Aburria jacutinga* ↔ *Pipile jacutinga*). The
`*_match_method` columns record which pass matched each row (`binomial`,
`epithet_family`, or `unmatched`).

It **downloads whatever it needs** — the CBRO spreadsheet from Zenodo and the
AviList spreadsheet from avilist.org — so you never have to place a source file
by hand. Local copies, if present in `data_raw/`, are reused as a cache. Pass
`--no-download` to require local copies and fail if they are missing.

Useful options:

```bash
bbb build --output data/birds.csv      # change the output path
bbb build --no-download                # require local source files, never fetch
bbb build --cbro-file path/to.xlsx     # use a specific CBRO copy
bbb build --avilist-file path/to.xlsx  # use a specific AviList copy
bbb build --locale pt                  # eBird common-name locale (default: en)
```

## 2. Run the benchmark (`bbb run`)

`bbb run` evaluates one model against the dataset through
[OpenRouter](https://openrouter.ai), which exposes an OpenAI-compatible
chat-completions endpoint, so any model on the platform (GPT, Claude, Gemini,
Llama, Mistral, …) is reachable with a single `--model` flag.

Set an OpenRouter API key in `.env` (`OPENROUTER_API_KEY=...`) or pass
`--token`, then:

```bash
bbb run --model anthropic/claude-opus-4.8 --benchmark-mode reasoning --output results/my-opus.csv
```

The prompt is **zero-shot and fixed**: a system message constrains the output to
the English common name only, and the user message contains nothing but the
Portuguese name. Each request uses `temperature 0` by default. Each response is scored
immediately, and written incrementally so an interrupted run loses nothing.
Species without an eBird *and* AviList match are skipped. By default results go
to `results/<model-slug>_<mode>.csv`. New runs also write a JSON manifest with
dataset/config/prompt hashes, Git commit, runtime versions, routing policy, and
generation settings. Use `--provider` to pin an OpenRouter provider; fallback
is disabled unless explicitly enabled.

### Reasoning modes

`benchmark_config.json` defines two benchmark modes and per-model reasoning
settings:

- `--benchmark-mode no_reasoning` requests `effort: none`. If a model rejects
  it, the request is recorded as an API error; the protocol is never silently
  changed.
- `--benchmark-mode reasoning` applies each model's entry from
  `reasoning_by_model` in the config (effort level or fixed token budget).

A legacy `--reasoning {none,low,medium,high}` flag is also available for ad-hoc
runs; it is mutually exclusive with `--benchmark-mode`.

### Other options

```bash
bbb run --model openai/gpt-5.5 --dry-run   # estimate token count, no API calls
bbb run --model openai/gpt-5.5 --output results/custom.csv --resume    # skip completed rows, retry errors
bbb run --model openai/gpt-5.5 --output results/custom.csv --max-tokens 2048 --temperature 0.0
bbb run --model openai/gpt-5.5 --output results/custom.csv
```

### Discounted asynchronous batches

Models with an OpenRouter `:batch` variant can be submitted through the
asynchronous Batch API at the provider's discounted price. Submission,
inspection, and collection are separate so the run survives process exits:

```bash
bbb batch-submit \
  --model anthropic/claude-fable-5.1 \
  --benchmark-mode reasoning \
  --state results/my-fable.batch.json

bbb batch-status \
  --state results/my-fable.batch.json

bbb batch-collect \
  --state results/my-fable.batch.json \
  --output results/my-fable.csv \
  --wait
```

`batch-submit` verifies that the exact `<model>:batch` catalog entry exists and
refuses to substitute another version. Use `--dry-run` to validate without
submitting, and `--limit 3` for a deliberately partial, low-cost smoke test.
Batch inputs and outputs are retained by OpenRouter for 30 days.

For a complete benchmark under a limited balance, use the sequential runner:

```bash
bbb batch-run \
  --model anthropic/claude-fable-5.1 \
  --benchmark-mode reasoning \
  --state results/my-sequence.batch.json \
  --output results/my-sequence.csv
```

It reads model-specific defaults from `batch_by_model` in the config (200
species per batch and 512 output tokens for Fable 5.1), submits only one batch
at a time, waits, scores and saves it, then continues automatically. Progress
is written after every transition. If the process is interrupted, run the same
command again: it resumes the active remote batch and skips collected species.
Status checks retry transient errors (such as HTTP 503) for about five minutes;
submissions are never retried automatically, to avoid paying for a batch twice.
Use `--dry-run` to inspect the chunk plan without submitting anything.

## 3. Scoring (`bbb score`)

Scoring is applied during `bbb run` and can be re-run standalone with
`bbb score --input results/<file>.csv --output rescored.csv` (no API calls). It compares the model's
answer against the dataset using normalized copies of the names — the dataset on
disk always keeps the official casing and spelling. Normalization is case- and
hyphen-insensitive and removes punctuation, but does **not** fold
spelling variants (e.g. "Gray" ≠ "Grey") or strip diacritics, since those are
genuine name differences.

Without `--output`, `bbb score` overwrites its input. The `hallucinated` label means the scorer could not find a name in its index. This can include extra prose or an unlisted real name.

Three layers of metrics are recorded per row:

1. **`exact_match`** — the normalized response equals the CBRO English name.
2. **`acceptable_match`** — the normalized response equals the English name from
   *any* of the three authorities (CBRO, eBird, AviList); `match_source` lists
   which authorities agreed.
3. **Error classification** — for non-matches, `error_type` and
   `taxonomic_distance` (0–4) say *how* wrong the answer is, by looking the
   response up in a taxonomy index built from all three authorities:

   | distance | `error_type`   | meaning                              |
   |---------:|----------------|--------------------------------------|
   | 0        | `correct`      | acceptable match                     |
   | 1        | `intra_genus`  | wrong species, same genus            |
   | 2        | `intra_family` | wrong species, same family           |
   | 3        | `intra_order`  | wrong species, same order            |
   | 4        | `hallucinated` | name not found among known species   |
   | —        | `api_error`    | request failed                       |
   | —        | `blocked`      | stopped by the provider content filter |
   | —        | `truncated`    | generation exhausted its token limit|
   | —        | `empty_response` | completed without answer           |

Rescoring builds its taxonomy index from the complete reference dataset, so a
partial run is classified consistently with a complete run.

## 4. Statistical analysis (`bbb stats`)

```bash
bbb stats \
  --input results/openai--gpt-5.5_no_reasoning.csv \
  --input results/openai--gpt-5.5_reasoning.csv \
  --output results/gpt-5.5_statistics.csv
```

This reports species-level percentile bootstrap 95% confidence intervals and,
with multiple inputs, pairwise two-sided exact McNemar tests. Observations are
paired by `cbro_id`; partial runs use their shared species and report that size.

## 5. Auditing (`bbb audit`)

```bash
bbb audit --input results/<file>.csv --sample 50
```

`bbb audit` draws a reproducible random sample (`--seed`) of wrong answers into
`audit/<input-stem>_audit.csv` with an empty `human_label` column for manual
review. After labelling and adjusting the classifiers, re-run `bbb score` to
re-apply scoring.

## Detailed results

<details>
<summary>Run history and execution notes</summary>

The original `no_reasoning` and `reasoning` snapshots are dated
2026-06-24 and 2026-06-29 (see the `benchmarks-*` git tags); Fable 5.1 and
GPT-5.6 were added on 2026-09-02 for v1.1; Gemini 3.8 Flash and GPT-6 Astra were
added on 2026-09-08 for v1.2; DeepSeek V4.1 Flash and Muse Spark 1.3 Contributor
were added on 2026-09-15; Claude Opus 5.5, Claude Sonnet 5.5, Claude Haiku 5.5,
GPT-6 Luna, and GPT-6.2 Sol were added on 2026-12-12 for v1.3. The GPT-6.3 Astra
run finished on 2026-12-14.

#### GPT-6.3 Astra run

GPT-6.3 Astra ran through the OpenRouter Batch API with requested reasoning
effort `minimal`, temperature 0, and a 2,048-token limit. It returned an
acceptable name for 1,456 of 1,836 species (79.30%) and matched the CBRO name
exactly for 1,421 species (77.40%). On the same species, GPT-6 Astra had 71
more acceptable matches (3.87 percentage points).
[Per-species results](results/openai--gpt-6.3-astra_reasoning_batch.csv)
and [run manifest](results/openai--gpt-6.3-astra_reasoning_batch.manifest.json).

#### Notes on the 2026-12-12 runs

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

</details>

<details>
<summary>Error counts by model and reasoning mode</summary>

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

</details>

## Development

```bash
uv pip install -e ".[dev]"
pytest
ruff check .
```

## Methodology and citation

The v1.3 results and the frozen v1.0 experimental protocol, statistical
procedure, limitations, and reproducibility notes are documented in
[METHODS.md](METHODS.md). Citation
metadata is provided in [CITATION.cff](CITATION.cff).

## License

The code is distributed under the [MIT License](LICENSE). The CBRO checklist,
eBird taxonomy, and AviList checklist retain their own terms; see their
respective sources before redistribution.
