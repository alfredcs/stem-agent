#!/usr/bin/env python3
"""Build the canonical PDF; optionally regenerate figures and export Word."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--figure", action="store_true", help="Requires CairoSVG")
parser.add_argument("--word", action="store_true", help="Requires Pandoc and python-docx")
args = parser.parse_args()

from update_results import update
update()

if args.figure:
    subprocess.run([sys.executable, str(HERE / "draw_architecture.py")], check=True)
    for suffix in ("svg", "pdf", "png"):
        shutil.copy2(HERE / f"architecture.{suffix}", HERE.parent / f"architecture.{suffix}")

with tempfile.TemporaryDirectory(prefix="stem-paper-build-") as temp:
    out = Path(temp)
    tectonic = os.environ.get("TECTONIC") or shutil.which("tectonic")
    if tectonic:
        subprocess.run([
            tectonic, "--keep-logs", "--keep-intermediates",
            "--outdir", str(out), "stem_agent.tex",
        ], cwd=HERE, check=True)
    else:
        pdflatex, bibtex = shutil.which("pdflatex"), shutil.which("bibtex")
        if not pdflatex or not bibtex:
            raise SystemExit("Install Tectonic, or pdflatex and bibtex; see README.md.")
        latex = [pdflatex, "-interaction=nonstopmode", "-halt-on-error",
                 f"-output-directory={out}", "stem_agent.tex"]
        subprocess.run(latex, cwd=HERE, check=True)
        bib_env = dict(os.environ)
        bib_env["BIBINPUTS"] = str(HERE) + os.pathsep + bib_env.get("BIBINPUTS", "")
        subprocess.run([bibtex, "stem_agent"], cwd=out, env=bib_env, check=True)
        for _ in range(2):
            subprocess.run(latex, cwd=HERE, check=True)

    log = (out / "stem_agent.log").read_text(errors="replace")
    errors = [line for line in log.splitlines() if
              re.search(r"Overfull \\[hv]box|undefined references|Citation .* undefined", line)]
    if errors:
        raise SystemExit("Resolve typesetting issues before exporting:\n" + "\n".join(errors))
    for suffix in ("pdf", "aux", "bbl", "blg", "log", "out"):
        source = out / f"stem_agent.{suffix}"
        if source.exists():
            shutil.copy2(source, HERE / source.name)

if args.word:
    from export_word import export
    export()
print("Built", HERE / "stem_agent.pdf")
