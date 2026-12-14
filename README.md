# brazilian-birds-bench

A benchmark of large language model knowledge on Brazilian bird names.

The task is deliberately narrow: given the Brazilian Portuguese common name of a
bird, return its English common name. It is a zero-shot, single-turn probe of
what a model *already knows* — no examples, no retrieval, no chain-of-thought
coaxing. The repository contains everything needed to (1) build the reference
dataset from authoritative checklists and (2) run, score, and audit any model
available through OpenRouter against it.

## How it works

1. **`bbb build`** assembles a reference dataset of the ~1,971 bird species
   recorded in Brazil, merging three taxonomic authorities by scientific name.
2. **`bbb run`** asks a model, for each species, to translate the Portuguese
   name to English via OpenRouter, scoring every answer as it goes.
3. **`bbb score`** re-applies the scoring logic to an existing results file
   without making any API calls.
4. **`bbb stats`** reports confidence intervals and paired model comparisons.
5. **`bbb audit`** samples wrong answers into a CSV for manual review.

## Data sources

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
  (no API), so it is supplied as a local file.

      AviList Core Team. 2025. AviList: The Global Avian Checklist, v2025.
      https://doi.org/10.2173/avilist.v2025

## Installation

```bash
uv sync
uv pip install -e .
```

This installs a single command, `bbb`, with the `build`, `run`, `score`, and
`audit` subcommands. Run `bbb --help` or `bbb <command> --help` for the full
option list.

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
bbb run --model anthropic/claude-opus-4.8
```

The prompt is **zero-shot and fixed**: a system message constrains the output to
the English common name only, and the user message contains nothing but the
Portuguese name. Each row is called with `temperature 0` for determinism, scored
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
bbb run --model openai/gpt-5.5 --resume    # skip completed rows, retry errors
bbb run --model openai/gpt-5.5 --max-tokens 2048 --temperature 0.0
bbb run --model openai/gpt-5.5 --output results/custom.csv
```

### Discounted asynchronous batches

Models with an OpenRouter `:batch` variant can be submitted through the
asynchronous Batch API at the provider's discounted price. Submission,
inspection, and collection are separate so the run survives process exits:

```bash
bbb batch-submit \
  --model anthropic/claude-fable-5.1 \
  --benchmark-mode reasoning

bbb batch-status \
  --state results/anthropic--claude-fable-5.1_reasoning.batch.json

bbb batch-collect \
  --state results/anthropic--claude-fable-5.1_reasoning.batch.json \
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
  --benchmark-mode reasoning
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
`bbb score --input results/<file>.csv` (no API calls). It compares the model's
answer against the dataset using normalized copies of the names — the dataset on
disk always keeps the official casing and spelling. Normalization is case- and
hyphen-insensitive and strips surrounding punctuation, but does **not** fold
spelling variants (e.g. "Gray" ≠ "Grey") or strip diacritics, since those are
genuine name differences.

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

## Results

Benchmarks run June–December 2026 via OpenRouter — zero-shot, `temperature 0`,
single run per species, **1,836 scored species** (those with both an eBird and
AviList match). The original `no_reasoning` and `reasoning` snapshots are dated
2026-06-24 and 2026-06-29 (see the `benchmarks-*` git tags); Fable 5.1 and
GPT-5.6 were added on 2026-09-02 for v1.1; Gemini 3.8 Flash and GPT-6 Astra were
added on 2026-09-08 for v1.2; DeepSeek V4.1 Flash and Muse Spark 1.3 Contributor
were added on 2026-09-15; Claude Opus 5.5, Claude Sonnet 5.5, Claude Haiku 5.5,
GPT-6 Luna, and GPT-6.2 Sol were added on 2026-12-12 for v1.3. The GPT-6.3 Astra
run finished on 2026-12-14. An acceptable answer matches the English name of
any of the three authorities (CBRO, eBird, or AviList).
`qwen3.7-plus` reasoning is a **partial run (655/1,836 rows)** — its percentages
are not directly comparable.

### Accuracy (acceptable match)

| Model | no_reasoning | reasoning |
|-------|-------------:|----------:|
| anthropic/claude-opus-5.5    | — | **88.29%** |
| openai/gpt-6-astra           | — | 83.17% |
| openai/gpt-6.3-astra         | — | 79.30% |
| openai/gpt-5.6-sol           | — | 78.16% |
| openai/gpt-5.5               | 33.44% | 73.04% |
| meta/muse-spark-1.3-contributor | — | 64.49% |
| openai/gpt-6-luna            | — | 53.38% |
| openai/gpt-6.2-sol           | — | 50.44%‡ |
| deepseek/deepseek-v4.1-flash | — | 50.38% |
| anthropic/claude-opus-4.8    | 32.19% | 48.64% |
| google/gemini-3.8-flash      | — | 47.49% |
| google/gemini-3.1-flash-lite | 32.41% | 45.04% |
| anthropic/claude-fable-5.1   | — | 44.01% |
| deepseek/deepseek-v4-pro     | 30.88% | 42.32% |
| anthropic/claude-sonnet-4.6  | 24.56% | 38.29% |
| openai/gpt-5.4-mini          | 18.79% | 29.30% |
| moonshotai/kimi-k2.6         | 18.95% | 26.09% |
| qwen/qwen3.7-plus            | 20.37% | 29.01%* |
| anthropic/claude-sonnet-5.5  | — | 20.48%† |
| mistralai/mistral-small-2603 | 16.34% | 18.85% |
| anthropic/claude-haiku-5.5   | — | 15.96% |

<sub>* partial run (655 rows) · † 418 responses blocked by the provider's content
filter and counted as incorrect; mixed batch/synchronous run (see notes) · ‡ almost no reasoning at `minimal`
effort (see notes)</sub>

![Reasoning leaderboard for the v1.3 release](assets/charts/vertical_brand_leaderboard_aa_style_v1_3.png)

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
- **GPT-6.2 Sol barely reasons at `minimal` effort.** It used the same `minimal`
  setting as the other OpenAI models, but its median response was 9 completion
  tokens (essentially the name alone), against 125 for GPT-5.6 Sol. Its score
  describes the model in this configuration and may understate what it can do
  at a higher effort.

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

<sub>`correct` = acceptable match. Counts are per scored species; rows sum to
1,836 (655 for the partial qwen run). Reasoning lifts accuracy for every model
with both conditions, but some runs frequently exhaust their token limit
(Kimi: 588; DeepSeek: 72; Fable: 30; GPT-5.6: 5; Gemini 3.8 Flash: 2).
Truncations consumed exactly
the configured output limit and remain in the denominator; they were not
selectively rerun. DeepSeek V4.1 Flash also returned one empty response.</sub>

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
