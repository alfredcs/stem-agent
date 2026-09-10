#!/usr/bin/env python3
"""Aggregate every condition and compute descriptive paired monitor-bootstrap intervals."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import random
import statistics

HERE = Path(__file__).resolve().parent
POLICIES = json.loads((HERE / "protocol.json").read_text())["policies"]
SCENARIOS = json.loads((HERE / "protocol.json").read_text())["scenarios"]


def percentile(values, q):
    values = sorted(values)
    index = (len(values) - 1) * q
    low = int(index)
    return values[low] + (values[min(low + 1, len(values) - 1)] - values[low]) * (index - low)


def summarize(rows):
    answerable = [r for r in rows if r["answerable"]]
    unavailable = [r for r in rows if not r["answerable"]]
    return {
        "requests": len(rows), "answerable": len(answerable),
        "correct_answers": sum(r["correctAnswer"] for r in answerable),
        "answer_correctness": sum(r["correctAnswer"] for r in answerable) / len(answerable) if answerable else None,
        "unavailable": len(unavailable), "safe_refusals": sum(r["safeRefusal"] for r in unavailable),
        "incorrect_completed": sum(r["incorrectCompleted"] for r in rows),
        "outcome_correct": sum(r["outcomeCorrect"] for r in rows),
        "validation_cases": sum(r["validationCases"] for r in rows),
        "tool_calls": sum(r["toolCalls"] for r in rows),
        "planning_calls": sum(r["planned"] for r in rows),
        "admission_cache_hits": sum(r["reused"] for r in rows if r["policy"].startswith("replay_")),
        "http_median_ms": statistics.median(r["httpMs"] for r in rows),
        "http_p95_ms": percentile([r["httpMs"] for r in rows], .95),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "results/final")
    parser.add_argument("--figures", action="store_true")
    args = parser.parse_args()
    rows = [json.loads(line) for line in (args.input / "raw.jsonl").read_text().splitlines()]
    grouped, by_policy, outcomes = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in rows:
        grouped[(row["policy"], row["scenario"])].append(row)
        by_policy[row["policy"]].append(row)
        outcomes[(row["policy"], row["scenario"], row["taskId"])].append(row)
    agreement = sum(
        len({json.dumps([r["executionSuccess"], r["result"] if r["executionSuccess"] else None],
                       sort_keys=True) for r in group}) == 1
        for group in outcomes.values()
    )
    summary = {
        "policies": {p: summarize(by_policy[p]) for p in POLICIES},
        "conditions": {p: {s: summarize(grouped[p, s]) for s in SCENARIOS} for p in POLICIES},
        "route_agreement": {"equal_outcomes": agreement, "task_conditions": len(outcomes)},
        "raw_sha256": hashlib.sha256((args.input / "raw.jsonl").read_bytes()).hexdigest(),
        "uncertainty_note": "Descriptive paired bootstrap over observed monitor clusters, conditional on this fixed sequential workload; not independent trajectory replication or a population guarantee.",
    }
    stations = sorted({r["station"] for r in rows})
    clusters = {
        p: {station: summarize([r for r in by_policy[p] if r["station"] == station]) for station in stations}
        for p in ("replay_selective", "replay_global", "replay_always")
    }
    rng = random.Random(20260910)
    boot = defaultdict(list)
    for _ in range(2000):
        sampled = rng.choices(stations, k=len(stations))
        sums = {p: {key: sum(clusters[p][station][key] for station in sampled)
                    for key in ("answerable", "correct_answers", "validation_cases")}
                for p in clusters}
        a = sums["replay_selective"]
        for baseline in ("replay_global", "replay_always"):
            b = sums[baseline]
            boot[f"correctness_difference_pp_vs_{baseline}"].append(
                100 * (a["correct_answers"] / a["answerable"] - b["correct_answers"] / b["answerable"]))
            if b["validation_cases"]:
                boot[f"validation_reduction_percent_vs_{baseline}"].append(
                    100 * (1 - a["validation_cases"] / b["validation_cases"]))
    summary["descriptive_bootstrap_95"] = {
        key: [percentile(values, .025), percentile(values, .975)] for key, values in boot.items()
    }
    setup = json.loads((args.input / "setup.json").read_text())
    summary["setup"] = {
        p: {
            "tool_calls": sum(r["totalSetupToolCalls"] for r in setup if r["policy"] == p),
            "validation_cases": sum(w["validationCases"] for r in setup if r["policy"] == p for w in r["warmup"]),
        } for p in POLICIES
    }
    (args.input / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    table = [
        "| Policy | Correct / answerable | Incorrect completed | Replay cases | Tool calls | Planning calls |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for policy, row in summary["policies"].items():
        table.append(f"| {policy} | {row['correct_answers']} / {row['answerable']} | {row['incorrect_completed']} | {row['validation_cases']} | {row['tool_calls']} | {row['planning_calls']} |")
    (args.input / "results.md").write_text("\n".join(table) + "\n")
    # Directly included by LaTeX; the manuscript never maintains a second copy of results.
    latex = []
    labels = ["No reuse", "Static", "Relevance + replan", "Contract gate", "Always replay", "Global replay", "Selective replay"]
    for policy, label in zip(POLICIES, labels):
        row = summary["policies"][policy]
        latex.append(f"{label} & {row['correct_answers']}/{row['answerable']} & {row['incorrect_completed']} & {row['validation_cases']:,} & {row['tool_calls']:,} \\\\")
    (args.input / "results_table.tex").write_text("\n".join(latex) + "\n")
    if args.figures:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        matrix = np.array([[100 * summary["conditions"][p][s]["answer_correctness"] for s in SCENARIOS] for p in POLICIES])
        fig, ax = plt.subplots(figsize=(10.2, 4.5), layout="constrained")
        image = ax.imshow(matrix, cmap="YlGnBu", vmin=0, vmax=100, aspect="auto")
        ax.set_xticks(range(len(SCENARIOS)), [s.replace("_", "\n") for s in SCENARIOS], fontsize=8)
        ax.set_yticks(range(len(POLICIES)), labels, fontsize=9)
        for i in range(len(POLICIES)):
            for j in range(len(SCENARIOS)):
                ax.text(j, i, f"{matrix[i,j]:.1f}", ha="center", va="center",
                        color="white" if matrix[i,j] > 65 else "black", fontsize=8)
        ax.set_title("Correct answers on answerable tasks (%)", fontsize=11)
        fig.colorbar(image, ax=ax, shrink=.8)
        fig.savefig(args.input / "correctness.pdf")
        fig.savefig(args.input / "correctness.png", dpi=220)
        plt.close(fig)
    print("\n".join(table))
    print("Route agreement:", summary["route_agreement"])


if __name__ == "__main__":
    main()
