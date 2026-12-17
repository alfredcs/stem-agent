#!/usr/bin/env python3
"""Verify the source supplement, run the suite, and reproduce deterministic outcomes."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tests-only', action='store_true')
    args = parser.parse_args()
    for line in (ROOT / 'SHA256SUMS').read_text().splitlines():
        expected, name = line.split('  ', 1)
        path = ROOT / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise SystemExit(f'Checksum mismatch or missing file: {name}')
    print('All distributed files match SHA256SUMS.', flush=True)
    if not (ROOT / 'node_modules/vitest/vitest.mjs').is_file():
        raise SystemExit('Install dependencies: npm ci --ignore-scripts --no-audit --no-fund')
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('AWS_', 'ANTHROPIC_', 'BEDROCK_', 'OPENAI_'))
           and k not in {'LLM_PROVIDER', 'DOMAIN_PERSONA', 'MCP_SERVERS'}}
    env.update(LOG_LEVEL='silent', AWS_EC2_METADATA_DISABLED='true', NO_COLOR='1')
    expected = json.loads((ROOT / 'docs/paper/validation/summary.json').read_text())
    output = ROOT / 'results'
    subprocess.run([sys.executable, str(ROOT / 'docs/paper/collect_validation.py'),
                    '--output-dir', str(output / 'tests')], cwd=ROOT, env=env, check=True)
    actual = json.loads((output / 'tests/summary.json').read_text())
    fields = ('package', 'files', 'tests', 'passed', 'failed', 'pending')
    same_counts = ([{k: r[k] for k in fields} for r in expected['workspaces']]
                   == [{k: r[k] for k in fields} for r in actual['workspaces']])
    check = {
        'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'source_checksums_verified': True, 'package_counts_match': same_counts,
        'source_manifest_matches': actual['source_manifest_sha256'] == expected['source_manifest_sha256'],
        'totals': actual['totals'], 'tests_success': actual['success'],
    }
    if not same_counts or not actual['success'] or not check['source_manifest_matches']:
        raise SystemExit('Component validation differs from the supplied record.')
    if not args.tests_only:
        fresh = output / 'environmental'
        with (output / 'environmental.log').open('w') as log:
            subprocess.run(['node', 'experiments/environmental/run.mjs', '--output', str(fresh)],
                           cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        subprocess.run([sys.executable, 'experiments/environmental/analyze.py', '--input', str(fresh)],
                       cwd=ROOT, env=env, check=True)
        reference = ROOT / 'experiments/environmental/results/final'
        def comparable(path):
            return [{k: v for k, v in json.loads(line).items() if k not in {'elapsedMs', 'httpMs'}}
                    for line in path.read_text().splitlines()]
        expected_rows = comparable(reference / 'raw.jsonl')
        actual_rows = comparable(fresh / 'raw.jsonl')
        check['environmental_requests'] = len(actual_rows)
        check['environmental_outcomes_and_work_match'] = actual_rows == expected_rows
        if actual_rows != expected_rows:
            raise SystemExit('Environmental outcomes or work counts differ; inspect fresh results.')
    check['success'] = True
    (output / 'reproduction-check.json').write_text(json.dumps(check, indent=2) + '\n')
    print(f"Reproduced {actual['totals']['passed']} tests in {actual['totals']['files']} files.")
    if not args.tests_only:
        print(f"Reproduced all {check['environmental_requests']} environmental request outcomes and work counts.")


if __name__ == '__main__':
    main()
