#!/usr/bin/env python3
"""Create a source-complete, gzip-compressed tar distribution of Supplement S1."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
from datetime import datetime

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "dist"
NAME = "stem_agent_experiment_supplement"


def main():
    OUT.mkdir(exist_ok=True)
    summary = json.loads((HERE / "validation/summary.json").read_text())
    if not summary["success"]:
        raise SystemExit("The recorded validation is unsuccessful.")
    source_manifest = json.loads((HERE / "validation/source-manifest.json").read_text())
    files = {}

    def add(path, name=None):
        if path.is_symlink() or not path.is_file():
            raise SystemExit(f"Distribution input must be an ordinary file: {path}")
        relative = name or path.relative_to(ROOT).as_posix()
        if relative.startswith("/") or ".." in Path(relative).parts:
            raise SystemExit(f"Unsafe archive path: {relative}")
        files[relative] = path.read_bytes()

    # Every input must match the distribution manifest. Any license-only
    # metadata refresh is documented separately in validation/license_update.json,
    # preserving the original execution dates and evidence hashes.
    for relative, digest in source_manifest.items():
        path = ROOT / relative
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Source differs from the validated distribution manifest: {relative}")
        add(path)
    for relative in ("tsconfig.json", "tsconfig.base.json", "tsconfig.domains.json",
                     "shared/tsconfig.json", "shared/package.json"):
        add(ROOT / relative)
    for path in sorted((ROOT / "packages/caller-layer/src").rglob("*")):
        if path.is_file() and path.suffix in {".html", ".py"}:
            add(path)

    manuscript_files = [
        "stem_agent.tex", "stem_agent.pdf", "stem_agent.docx", "references.bib",
        "cognitive_pipeline.tex", "algorithm.sty", "algorithmic.sty",
        "architecture.svg", "architecture.pdf", "architecture.png",
        "draw_architecture.py", "build.py", "export_word.py",
        "journal-numeric.csl", "collect_validation.py",
        "update_results.py", "results_generated.tex", "preprint_changes.md",
        "reviewer_response.md", "author_declarations.md", "submission_readiness.json",
        "README.md", "cover_letter.md", "cover_letter.docx", "publication_review.md",
        "editorial_audit.md", "revision_assessment.md", "check_documents.py",
        "build_supplement.py", "package_submission.py",
    ]
    for name in manuscript_files:
        add(HERE / name)
    for path in sorted((HERE / "validation").glob("*")):
        if path.suffix in {".json", ".log", ".tex"} and path.name not in {
            "distribution_check.json", "distribution_summary.json",
        }:
            add(path)
    for path in sorted((ROOT / "experiments/environmental/results/final").glob("*")):
        if path.is_file():
            add(path)
    for name in ("LICENSE", "NOTICE"):
        if (ROOT / name).is_file():
            add(ROOT / name)
    add(HERE / "supplement/README.md", "README.md")
    add(HERE / "supplement/reproduce.py", "reproduce.py")
    add(HERE / "supplement/README.md")
    add(HERE / "supplement/reproduce.py")
    files["SOURCE_REVISION"] = (summary["revision"] + "\n").encode()
    metadata = {
        "title": "Supplement S1: STEM Agent environmental workflow validation",
        "authors": ["Alfred Shen", "Aaron H. Shen"],
        "source_revision": summary["revision"],
        "recorded_run_utc": summary["recorded_at_utc"],
        "source_manifest_sha256": summary["source_manifest_sha256"],
        "expected_totals": summary["totals"],
        "software_license": json.loads((ROOT / "package.json").read_text()).get("license"),
        "scope": "Component tests, official-SDK MCP integration, and a deterministic environmental benchmark with 24,192 local HTTP requests; no model inference.",
        "source_complete": True,
        "dependencies_included": False,
        "runtime_build_outputs_included": False,
        "provenance": "Baseline source plus the configuration and development artifacts in SHA256SUMS.",
    }
    files["SUPPLEMENT_METADATA.json"] = (json.dumps(metadata, indent=2) + "\n").encode()
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n"
        for name, data in sorted(files.items())
    ).encode()

    epoch = int(datetime.fromisoformat(summary["recorded_at_utc"]).timestamp())
    archive = OUT / f"{NAME}.tar.gz"
    with archive.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=epoch) as compressed:
            with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT) as bundle:
                for name, data in sorted(files.items()):
                    info = tarfile.TarInfo(f"{NAME}/{name}")
                    info.size = len(data)
                    info.mode = 0o644
                    info.mtime = epoch
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    bundle.addfile(info, io.BytesIO(data))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(archive.suffix + ".sha256").write_text(f"{digest}  {archive.name}\n")
    print(f"{archive}\n{len(files)} files; {archive.stat().st_size:,} bytes\nSHA-256: {digest}")


if __name__ == "__main__":
    main()
