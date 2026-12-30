# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib==3.10.8"]
# ///
"""Build the README chart from the June–December 2026 evaluation CSVs."""

import csv
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
NAMES = {
    "anthropic--claude-fable-5.1": "Claude Fable 5.1",
    "anthropic--claude-haiku-5.5": "Claude Haiku 5.5",
    "anthropic--claude-opus-4.8": "Claude Opus 4.8",
    "anthropic--claude-opus-5.5": "Claude Opus 5.5",
    "anthropic--claude-sonnet-4.6": "Claude Sonnet 4.6",
    "anthropic--claude-sonnet-5.5": "Claude Sonnet 5.5",
    "deepseek--deepseek-v4-pro": "DeepSeek V4 Pro",
    "deepseek--deepseek-v4.1-flash": "DeepSeek V4.1 Flash",
    "google--gemini-3.1-flash-lite": "Gemini 3.1 Flash Lite",
    "google--gemini-3.8-flash": "Gemini 3.8 Flash",
    "meta--muse-spark-1.3-contributor": "Muse Spark 1.3 Contributor",
    "mistralai--mistral-small-2603": "Mistral Small 2603",
    "moonshotai--kimi-k2.6": "Kimi K2.6",
    "openai--gpt-5.4-mini": "GPT-5.4 mini",
    "openai--gpt-5.5": "GPT-5.5",
    "openai--gpt-5.6-sol": "GPT-5.6 Sol",
    "openai--gpt-6-astra": "GPT-6 Astra",
    "openai--gpt-6-luna": "GPT-6 Luna",
    "openai--gpt-6.2-sol": "GPT-6.2 Sol",
    "openai--gpt-6.3-astra": "GPT-6.3 Astra",
    "qwen--qwen3.7-plus": "Qwen 3.7 Plus",
}
INK = "#152E3D"
MUTED = "#486174"
TEAL = "#08756D"
GOLD = "#AB530F"


def read_scores(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        scores = {}
        for row in csv.DictReader(f):
            key = row["cbro_id"]
            if key in scores or row["acceptable_match"] not in {"True", "False"}:
                raise ValueError(f"Invalid score or duplicate ID in {path}: {key}")
            scores[key] = row["acceptable_match"] == "True"
    return scores


def leaderboard():
    species = read_scores(RESULTS / "openai--gpt-5.5_reasoning.csv").keys()
    if len(species) != 1836:
        raise ValueError("Expected the 1,836-species reference set")
    rows = []
    for slug, name in NAMES.items():
        if slug == "qwen--qwen3.7-plus":
            continue  # Partial reasoning run.
        # The original Fable run ends in _batch.csv. Its rerun ends in _batch_2048.csv.
        paths = [RESULTS / f"{slug}_reasoning{suffix}.csv" for suffix in ("", "_batch")]
        (on_path,) = [p for p in paths if p.is_file()]
        on = read_scores(on_path)
        off_path = RESULTS / f"{slug}_no_reasoning.csv"
        off = read_scores(off_path) if off_path.exists() else None
        if on.keys() != species or (off is not None and off.keys() != species):
            raise ValueError(f"Species mismatch for {name}")
        rows.append((name, sum(on.values()) / len(on), sum(off.values()) / len(off) if off else None))
    return sorted(rows, key=lambda r: -r[1])


def main():
    rows = leaderboard()
    fig = plt.figure(figsize=(12, 11), facecolor="white")
    ax = fig.add_axes([0.03, 0.092, 0.94, 0.725])
    ax.set(xlim=(-0.59, 1.42), ylim=(len(rows) - 0.4, -0.6))
    ax.axis("off")
    fig.text(.03, .956, "BRAZILIAN BIRDS BENCH", color=TEAL, weight="bold", size=13)
    fig.text(.97, .956, "JUNE – DECEMBER 2026", ha="right", color=MUTED, size=12)
    fig.text(.03, .909, "How often did models get the English name right?",
             size=23, weight="bold", color=INK)
    fig.text(.03, .875, "1,836 Brazilian Portuguese bird names   /   Full response matched against three checklists",
             size=14, color=MUTED)
    for x, label, color, align in [
        (-.59, "MODEL", MUTED, "left"), (0, "ACCURACY WITH REASONING", TEAL, "left"),
        (1.18, "ON", TEAL, "right"), (1.42, "OFF", GOLD, "right")
    ]:
        ax.text(x, -.85, label, color=color, ha=align, size=11, weight="bold")
    for i, (name, on, off) in enumerate(rows):
        ax.text(-.59, i, name, va="center", color=INK, size=13)
        ax.barh(i, 1, height=.47, color="#EDF2F3")
        ax.barh(i, on, height=.47, color=TEAL)
        if off is not None:
            ax.scatter(off, i, s=96, color=GOLD, edgecolor="white", linewidth=1.8, zorder=3)
        ax.text(1.18, i, f"{on:.2%}", va="center", ha="right", size=13, color=TEAL, weight="bold")
        ax.text(1.42, i, "—" if off is None else f"{off:.2%}", va="center", ha="right",
                size=13, color=GOLD if off is not None else "#8799A1")
    fig.text(.03, .054, "Bars show reasoning on. Dots show reasoning off where tested. Each track spans 0–100%.",
             color=MUTED, size=12)
    fig.text(.03, .028, "Fable uses the 512-token run. Sonnet 5.5 includes 418 blocked responses. Qwen’s partial run is excluded.",
             color=MUTED, size=11)
    output = ROOT / "assets" / "charts" / "accuracy_2026.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, pil_kwargs={"optimize": True})
    plt.close(fig)


if __name__ == "__main__":
    main()
