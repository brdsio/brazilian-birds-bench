# Using Brazilian Birds Bench

[Overview](../README.md) · [Methods](../METHODS.md) · [Detailed results](results.md)

Run the examples from the repository root with Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run bbb --help
```

The [reference dataset](../src/data/benchmark_dataset.csv) is already included. Skip the build step to use the same reference as the published runs.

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

## Reproduce the last-line diagnostic

Run this Python snippet from the repository root to reproduce the [format sensitivity table](../README.md#how-much-does-extra-text-affect-the-score).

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

## Regenerate the README chart

```bash
uv run scripts/plot_accuracy.py
```

The [chart script](../scripts/plot_accuracy.py) reads the saved CSVs and writes [accuracy_2026.png](../assets/charts/accuracy_2026.png). It checks that every plotted run covers the same 1,836 species. The original Fable run is used for the chart. The Qwen reasoning run is incomplete.

## Development

```bash
uv pip install -e ".[dev]"
pytest
ruff check .
```
