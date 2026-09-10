#!/usr/bin/env python3
"""Record the existing workspace tests without contacting an LLM provider."""
import hashlib
import json
import os
import argparse
from pathlib import Path
import platform
import subprocess
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--output-dir", type=Path,
    default=Path(__file__).resolve().parent / "validation",
    help="Write fresh reports here; use a separate directory to preserve recorded results.",
)
OUT = parser.parse_args().output_dir.resolve()
OUT.mkdir(parents=True, exist_ok=True)
env = {
    key: value for key, value in os.environ.items()
    if not key.startswith(("AWS_", "ANTHROPIC_", "BEDROCK_", "OPENAI_"))
    and key not in {"LLM_PROVIDER", "DOMAIN_PERSONA", "MCP_SERVERS"}
}
env.update(AWS_EC2_METADATA_DISABLED="true", LOG_LEVEL="silent", NO_COLOR="1")


def version(*command):
    return subprocess.check_output(command, cwd=ROOT, text=True).strip()


if (ROOT / ".git").exists():
    revision = version("git", "rev-parse", "HEAD")
    revision_source = "git"
elif (ROOT / "SOURCE_REVISION").exists():
    revision = (ROOT / "SOURCE_REVISION").read_text().strip()
    revision_source = "source-distribution record"
else:
    revision = "unversioned"
    revision_source = "not recorded"


source_files = sorted(
    p for base in ("src", "shared/src", "packages", "domains")
    for p in (ROOT / base).rglob("*")
    if p.is_file() and p.suffix in {".ts", ".json"}
    and not {"node_modules", "dist", ".ipynb_checkpoints"} & set(p.parts)
)
source_files += [ROOT / "package.json", ROOT / "package-lock.json", ROOT / ".mcp.json"]
source_files += sorted((ROOT / ".claude").rglob("*.md"))
source_files += sorted(
    p for base in ("examples/environmental", "experiments/environmental")
    for p in (ROOT / base).rglob("*")
    if p.is_file() and p.suffix in {".mjs", ".py", ".json", ".md"}
    and not {"results", "__pycache__"} & set(p.parts)
)
manifest = {
    str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
    for p in source_files
}
(OUT / "source-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
summary = {
    "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
    "revision": revision,
    "revision_source": revision_source,
    "node": version("node", "--version"),
    "npm": version("npm", "--version"),
    "vitest": version("node", "node_modules/vitest/vitest.mjs", "--version"),
    "platform": platform.system(),
    "architecture": platform.machine(),
    "logical_cpus_visible": os.cpu_count(),
    "environment": "Provider credentials and region settings removed; no-op/mocked inference.",
    "scope": "Component tests and one official-SDK MCP integration check. Environmental benchmark results are recorded separately.",
    "snapshot_identity": "The source-manifest hashes, rather than the baseline revision alone, identify the tested snapshot.",
    "source_manifest_sha256": hashlib.sha256(
        (OUT / "source-manifest.json").read_bytes()
    ).hexdigest(),
    "workspaces": [],
}
start = time.monotonic()
with (OUT / "build.log").open("w") as log:
    build = subprocess.run(
        ["npm", "run", "build"], cwd=ROOT, env=env,
        stdout=log, stderr=subprocess.STDOUT, timeout=180,
    )
summary["build_exit_code"] = build.returncode
if build.returncode:
    raise SystemExit("Build failed; see validation/build.log")

for name in (
    "mcp-integration", "memory-system", "agent-core",
    "standard-interface", "caller-layer", "mcp-server",
):
    report = OUT / f"{name}.json"
    command = [
        "npm", "test", "--workspace", f"packages/{name}", "--",
        "--reporter=json", f"--outputFile={report}",
    ]
    tick = time.monotonic()
    with (OUT / f"{name}.log").open("w") as log:
        result = subprocess.run(
            command, cwd=ROOT, env=env, stdout=log,
            stderr=subprocess.STDOUT, timeout=180,
        )
    data = json.loads(report.read_text()) if report.exists() else {}
    row = {
        "package": name,
        "exit_code": result.returncode,
        "files": len(data.get("testResults", [])),
        "tests": data.get("numTotalTests", 0),
        "passed": data.get("numPassedTests", 0),
        "failed": data.get("numFailedTests", 0),
        "pending": data.get("numPendingTests", 0),
        "failed_suites": data.get("numFailedTestSuites", 0),
        "report_success": data.get("success", False),
        "wall_seconds": round(time.monotonic() - tick, 3),
    }
    summary["workspaces"].append(row)
    print(json.dumps(row), flush=True)

summary["wall_seconds_including_build"] = round(time.monotonic() - start, 3)
summary["totals"] = {
    key: sum(row[key] for row in summary["workspaces"])
    for key in ("files", "tests", "passed", "failed", "pending")
}
summary["success"] = all(
    row["exit_code"] == 0 and row["report_success"] and row["failed"] == 0
    and row["failed_suites"] == 0 for row in summary["workspaces"]
)
(OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary["totals"]), flush=True)
raise SystemExit(0 if summary["success"] else 1)
