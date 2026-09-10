#!/usr/bin/env python3
"""Check regenerated document content, editable tables, and current source hashes."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
summary = json.loads((HERE / "validation/summary.json").read_text())
experiment = json.loads((ROOT / "experiments/environmental/results/final/summary.json").read_text())
pdf = PdfReader(HERE / "stem_agent.pdf")
pdf_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
with ZipFile(HERE / "stem_agent.docx") as bundle:
    xml = ET.fromstring(bundle.read("word/document.xml"))
ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
word_text = " ".join(t.text or "" for t in xml.findall(".//w:t", ns))
tables = xml.findall(".//w:tbl", ns)
checks = {}
for label, text in (("pdf", pdf_text), ("word", word_text)):
    compact = re.sub(r"\s+", " ", text)
    checks[label + "_title"] = "Dependency-Scoped Validation" in compact
    checks[label + "_test_count"] = str(summary["totals"]["passed"]) in compact
    checks[label + "_experiment_size"] = "24,192" in compact
    checks[label + "_negative_result"] = "375" in compact and "corruption" in compact
    checks[label + "_preprint_disclosure"] = "2603.22359" in compact
    checks[label + "_no_unresolved_markers"] = not any(t in text for t in ("[?]", "[??]", "\\ResultRows", "\\TestRows"))
checks["editable_word_tables"] = [len(t.findall("w:tr", ns)) for t in tables] == [8, 8]
checks["word_table_widths"] = [len(t.find("w:tr", ns).findall("w:tc", ns)) for t in tables] == [5, 3]
checks["word_figures"] = len(xml.findall(".//w:drawing", ns)) == 2
log = (HERE / "stem_agent.log").read_text()
checks["latex_references_and_layout"] = not re.search(r"Overfull \\[hv]box|undefined references|Citation .* undefined", log)
manifest = json.loads((HERE / "validation/source-manifest.json").read_text())
mismatches = [name for name, sha in manifest.items()
              if not (ROOT / name).is_file() or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != sha]
checks["source_manifest_current"] = not mismatches
run = json.loads((ROOT / "experiments/environmental/results/final/run.json").read_text())
checks["experiment_sources_current"] = all(
    hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha
    for name, sha in run["sourceHashes"].items()
)
checks["all_routes_recorded"] = experiment["route_agreement"] == {"equal_outcomes": 8064, "task_conditions": 8064}
if (ROOT / ".git").is_dir():
    tracked = set(subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines())
    checks["execution_inputs_tracked"] = set(manifest).issubset(tracked)
else:
    checks["execution_inputs_tracked"] = True  # Distribution checks use SHA256SUMS instead.
result = {
    "checked_at_utc": datetime.now(timezone.utc).isoformat(),
    "pdf_pages": len(pdf.pages), "word_tables": len(tables),
    "checks": checks, "source_mismatches": mismatches,
    "files": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
              for name in ("stem_agent.tex", "stem_agent.pdf", "stem_agent.docx", "architecture.svg", "references.bib")},
    "success": all(checks.values()),
    "scope": "Document consistency and reproducibility inputs; not journal-format approval or author attestation.",
}
(HERE / "validation/document_checks.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
raise SystemExit(0 if result["success"] else 1)
