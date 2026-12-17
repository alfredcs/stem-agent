#!/usr/bin/env python3
"""Generate manuscript counts from successful, preserved validation reports."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def update():
    summary = json.loads((HERE / "validation/summary.json").read_text())
    if not summary["success"]:
        raise SystemExit("Cannot build a paper from an unsuccessful validation run.")
    macros = (
        f"\\newcommand{{\\TestCount}}{{{summary['totals']['passed']}}}\n"
        f"\\newcommand{{\\TestFiles}}{{{summary['totals']['files']}}}\n"
    )
    labels = {
        "mcp-integration": "MCP integration", "memory-system": "Memory system",
        "agent-core": "Agent core", "standard-interface": "Standard interface",
        "caller-layer": "Caller layer", "mcp-server": "MCP server",
    }
    rows = [f"{labels[r['package']]} & {r['files']} & {r['passed']}/{r['tests']} \\\\"
            for r in summary["workspaces"]]
    t = summary["totals"]
    rows.extend([r"\midrule", f"Total & {t['files']} & {t['passed']}/{t['tests']} \\\\"])
    (HERE / "validation/test_table.tex").write_text("\n".join(rows) + "\n")
    result_rows = (HERE / "../../experiments/environmental/results/final/results_table.tex").read_text()
    macros += "\\newcommand{\\ResultRows}{%\n" + result_rows + "}\n"
    macros += "\\newcommand{\\TestRows}{%\n" + "\n".join(rows) + "\n}\n"
    (HERE / "results_generated.tex").write_text(macros)
    for path in (HERE / "cover_letter.md", HERE.parents[1] / "README.md"):
        if path.exists():
            text = re.sub(r"suite passes \d+ tests in \d+ files",
                          f"suite passes {t['passed']} tests in {t['files']} files",
                          path.read_text())
            path.write_text(text)


if __name__ == "__main__":
    update()
