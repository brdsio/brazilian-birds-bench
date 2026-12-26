"""Run from the repository root with python -m scripts.compare_fable."""
import json
import math
import random
from collections import Counter
from pathlib import Path
from statistics import median

from src.cli import DEFAULT_DATASET, _load_csv
from src.scoring.scorer import score_row
from src.scoring.taxonomy import build_name_index

BASE = Path("results/anthropic--claude-fable-5.1_reasoning_batch")
DATA = [r for r in _load_csv(DEFAULT_DATASET)
        if "False" not in (r["ebird_matched"], r["avilist_matched"])]
INDEX = build_name_index(DATA)
IDS = [r["cbro_id"] for r in DATA]


def read_run(path):
    rows = _load_csv(path)
    if len(rows) != 1836 or Counter(r["cbro_id"] for r in rows) != Counter(IDS):
        raise ValueError(f"Identificadores inválidos em {path}")
    mapping = {r["cbro_id"]: r for r in rows}
    ordered = [mapping[key] for key in IDS]
    for ref, row in zip(DATA, ordered, strict=True):
        if any(row[k] != v for k, v in ref.items()):
            raise ValueError(row["cbro_id"])
        lines = row["model_response"].strip().splitlines()
        last = lines[-1] if lines and row["generation_status"] == "complete" else ""
        row["last"] = score_row(dict(row, model_response=last), INDEX)["acceptable_match"]
        for key in ("acceptable_match", "exact_match"):
            if row[key] not in ("True", "False"):
                raise ValueError(key)
            row[key] = row[key] == "True"
    return ordered


def paired(a, b):
    n = len(a)
    wins = sum(y and not x for x, y in zip(a, b, strict=True))
    losses = sum(x and not y for x, y in zip(a, b, strict=True))
    discordant = wins + losses
    p = min(1, 2 * sum(math.comb(discordant, k)
                       for k in range(min(wins, losses) + 1)) / 2**discordant)
    rng = random.Random(42)
    # Drawing from the empirical distribution of paired species differences.
    samples = sorted(sum(rng.choices([-1, 0, 1], [losses, n-discordant, wins], k=n))
                     for _ in range(10000))
    both = sum(a) - losses
    return (f"{both} | {losses} | {wins} | {n-both-discordant} | "
            f"{100*(wins-losses)/n:+.2f} | [{100*samples[249]/n:.2f}, "
            f"{100*samples[9749]/n:.2f}] | {p:.6g}")


def accuracy(values):
    n = len(values)
    p = sum(values) / n
    z = 1.95996398454
    center = p + z*z/(2*n)
    radius = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    scale = 100/(1+z*z/n)
    return f"{sum(values)}/{n} ({100*p:.2f}%, IC {scale*(center-radius):.2f}–{scale*(center+radius):.2f}%)"


def report(base=BASE):
    lines = ["# Claude Fable 5.1 — limite de saída", "",
             "Reprodução offline na raiz com `python -m scripts.compare_fable`.",
             "Pareamento por cbro_id, 1.836 espécies únicas por CSV, referências conferidas.",
             "Scoring oficial do CSV completo. IC de 95% de Wilson. Na análise complementar, "
             "score_row avalia a última linha não vazia contra CBRO, eBird e AviList. "
             "Gerações incompletas contam como erros nessa análise.", ""]
    runs = []
    manifests = []
    for limit, suffix in [(512, ""), (2048, "_2048")]:
        path = Path(f"{base}{suffix}.csv")
        if not path.exists() and suffix:
            lines.append("**Comparação pendente.** A nova execução ainda não tem CSV.")
            break
        rows = read_run(path)
        runs.append(rows)
        manifest = json.loads(path.with_suffix(".manifest.json").read_text())
        manifests.append(manifest)
        tokens = sorted(int(r["completion_tokens"]) for r in rows)
        prompt = sum(int(r["prompt_tokens"]) for r in rows)
        total = sum(int(r["total_tokens"]) for r in rows)
        correct = sum(r["acceptable_match"] for r in rows)
        cost = manifest.get("cost_usd")
        if cost is None:
            cost = (5*prompt + 25*sum(tokens))/1e6
            lines.append("Estimativa pelas tarifas Batch de US$ 5/25 por milhão de tokens de entrada/saída, sem ajuste de cache.")
        else:
            lines.append("Custo informado pela API, somado nos dez lotes.")
        lines.extend(["", f"## {limit} tokens", "",
                      "| Métrica | Valor |", "|---|---|"])
        for key in ("exact_match", "acceptable_match", "last"):
            lines.append(f"| {key} | {accuracy([r[key] for r in rows])} |")
        lines.append(f"| Vazias brutas, incluindo truncadas | {sum(not r['model_response'] for r in rows)} |")
        lines.append(f"| Erros de API | {sum(r['generation_status']=='api_error' for r in rows)} |")
        for key in ("generation_status", "error_type", "provider", "resolved_model"):
            lines.append(f"| {key} | {dict(Counter(r[key] for r in rows))} |")
        for key in ("catalog_canonical_slug", "provider_config", "reasoning_config",
                    "execution_mode", "temperature", "prompt_sha256", "dataset_sha256"):
            lines.append(f"| {key} | {manifest.get(key)} |")
        lines.extend([f"| Entrada / saída / total | {prompt} / {sum(tokens)} / {total} |",
                      f"| Saída média / mediana | {sum(tokens)/len(rows):.2f} / {median(tokens)} |",
                      "| p90 / p95 / p99 (posto superior) | " + " / ".join(
                          str(tokens[math.ceil(q*len(rows))-1]) for q in (.90,.95,.99)) + " |",
                      f"| Acima de 512 / acertos acima de 512 | {sum(t>512 for t in tokens)} / "
                      f"{sum(int(r['completion_tokens'])>512 and r['acceptable_match'] for r in rows)} |",
                      f"| USD total / por acerto aceitável | {cost:.5f} / {cost/correct if correct else '—'} |", ""])
    if len(runs) == 2:
        original, current = manifests
        lines.extend(["## Protocolo e proveniência", "",
                      "OpenRouter Batch API em sequência, uma requisição por espécie, sem ferramentas. "
                      "O primeiro teste usou nove lotes de 200 e um de 36. Na repetição, após cinco "
                      "lotes de 200, o saldo exigido pela API motivou a redução autorizada para "
                      "quatro de 180 e um de 116. As recusas HTTP 402 ocorreram antes da criação "
                      "dos lotes e não entram como erros por espécie.", "",
                      "O campo provider foi omitido nas duas condições. A política automática pode "
                      "mudar ao longo do tempo. O esforço low foi solicitado, sem confirmação "
                      "independente do esforço interno. A versão canônica histórica vem do catálogo.", "",
                      "| Campo | 512 | 2048 |", "|---|---|---|"])
        for key in ("git_commit", "config_sha256", "run_started_at_utc", "run_completed_at_utc"):
            lines.append(f"| {key} | {original.get(key)} | {current.get(key)} |")
        lines.extend(["", "## Comparação pareada", "",
                      "McNemar exato bilateral. IC de 95% por bootstrap pareado de espécies "
                      "(10.000 amostras, seed 42, percentis empíricos).", "",
                      "| Critério | Ambas certas | Só 512 | Só 2048 | Ambas erradas | Δ pp | IC pp | p |",
                      "|---|---:|---:|---:|---:|---:|---:|---:|"])
        for key in ("acceptable_match", "exact_match", "last"):
            lines.append(f"| {key} | " + paired(*[[r[key] for r in run] for run in runs]) + " |")
        pairs = list(zip(*runs, strict=True))
        truncated = [(a,b) for a,b in pairs if a["generation_status"]=="truncated"]
        recovered = sum(b["generation_status"]=="complete" and b["acceptable_match"] for a,b in truncated)
        changed = sum(a["generation_status"]!="truncated" and a["acceptable_match"]!=b["acceptable_match"]
                      for a,b in pairs)
        lines.extend(["", f"Truncadas que passaram a completas e corretas pelo critério aceitável: {recovered}/{len(truncated)}. "
                      f"Mudanças de acerto nas demais: {changed}.", ""])
        lines.extend(["### Respostas originalmente truncadas", "",
                      f"Estados com 2.048 tokens: {dict(Counter(b['generation_status'] for a,b in truncated))}.",
                      "", "### Respostas originalmente não truncadas", ""])
        rest = [(a,b) for a,b in pairs if a["generation_status"]!="truncated"]
        lines.append(f"Acertos perdidos: {sum(a['acceptable_match'] and not b['acceptable_match'] for a,b in rest)}. "
                     f"Acertos ganhos: {sum(not a['acceptable_match'] and b['acceptable_match'] for a,b in rest)}. "
                     f"Textos com normalização diferente: {sum(a['normalized_response']!=b['normalized_response'] for a,b in rest)}.")

        net = sum(int(b["acceptable_match"]) - int(a["acceptable_match"]) for a,b in rest)
        output = [sum(int(r["completion_tokens"]) for r in run) for run in runs]
        lines.extend(["", "## Conclusões", "",
                      f"Entre as espécies sem truncamento inicial, a mudança líquida foi de {net:+d} acertos. "
                      f"Nas truncadas, houve {recovered} recuperações. A saída variou {100*(output[1]/output[0]-1):+.2f}%. "
                      "O aumento do limite reduziu os truncamentos nesta amostra e coincidiu com menor "
                      "acurácia aceitável. O intervalo da última linha inclui zero. A diferença de datas "
                      "e o agrupamento dos lotes limitam a interpretação causal.", "",
                      "O exemplo solicitado como gritador-de-sobre-branco (White-rumped Sirystes) "
                      "é identificado por CBRO#3728. Abaixo, os textos completos disponíveis no CSV."])
        lines.extend(["", "## Exemplos", ""])
        examples = [pair for pair in pairs if pair[0]["cbro_id"] == "CBRO#3728"]
        for flag in (True, False):
            examples.extend([(a,b) for a,b in pairs if a["acceptable_match"]==flag and b["acceptable_match"]!=flag][:2])
        for a,b in examples:
            lines.append(f"### {a['portuguese_name']} ({a['english_name_cbro']})")
            for label,row in zip((512,2048),(a,b),strict=True):
                lines.extend(["", f"{label} · {row['generation_status']}", "","~~~",row["model_response"],"~~~",""])
    lines.extend(["## Limitações", "", "Uma observação por espécie e condição. O roteamento automático "
                  "e a variabilidade entre datas limitam a atribuição causal. O modelo resolvido "
                  "pode omitir a revisão interna. O bootstrap representa a variação entre espécies."])
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    Path("results/fable_512_vs_2048.md").write_text(report(), encoding="utf-8")
