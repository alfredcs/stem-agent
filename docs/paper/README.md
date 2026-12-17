# STEM Agent environmental workflow manuscript

`stem_agent.tex` is the canonical revised manuscript. `stem_agent.pdf` and
`stem_agent.docx` are generated outputs. The paper now studies dependency-scoped
replay admission on public environmental observations and reports both replay
savings and failures under undeclared corruption.

The experiment contains 144 held-out tasks, seven policies, eight conditions,
and three HTTP access paths: 24,192 requests. Component counts come from
`validation/summary.json`. The numerical tools and planner are deterministic;
there are no live-model, clinical, or field-deployment performance claims.

## Main materials

| Path | Purpose |
| --- | --- |
| `stem_agent.tex`, `.pdf`, `.docx` | Canonical manuscript and generated exports |
| `draw_architecture.py`, `architecture.svg/.pdf/.png` | Evaluated path; editable vector source and exports |
| `cognitive_pipeline.tex` | Workflow-admission algorithm |
| `references.bib` | Published reasoning/memory references and current relevant prior work |
| `reviewer_response.md` | Finding-by-finding disposition and unresolved author items |
| `preprint_changes.md` | Disclosure and corrections relative to arXiv v1 |
| `author_declarations.md`, `submission_readiness.json` | Author facts and submission readiness |
| `validation/` | Source manifest, test results, document checks, and citation checks with explicit verification scope |
| `../../experiments/environmental/` | Frozen protocol, EPA provenance, labels, results, and analysis |
| `dist/stem_agent_experiment_supplement.tar.gz` | Complete source and experiment supplement |
| `dist/stem_agent_arxiv_v2.tar.gz` | Prepared replacement-preprint source; not posted |
| `stem_agent_publication_bundle.zip` | Journal review package, including the supplement |

## Build documents

Use Python 3 and Tectonic, or `pdflatex` plus `bibtex`:

```bash
python3 docs/paper/build.py
```

Figures require CairoSVG. The Word export also requires Pandoc (or
`pypandoc_binary`) and `python-docx`:

```bash
python3 -m pip install cairosvg python-docx pypandoc_binary
python3 docs/paper/build.py --figure --word
```

`TECTONIC` and `PANDOC` may specify executable paths. The builder generates count
macros and test rows from recorded results, checks unresolved references and
overfull boxes, and exports the algorithm and result tables as editable Word
content. The numeric style is portable; it is not a verified journal template.

## Reproduce validation and experiments

```bash
npm ci --ignore-scripts --no-audit --no-fund
python3 docs/paper/collect_validation.py --output-dir /tmp/stem-component-results
LOG_LEVEL=silent node experiments/environmental/run.mjs --output /tmp/stem-environment-results
python3 experiments/environmental/analyze.py --input /tmp/stem-environment-results --figures
```

The component runner builds first and removes provider credentials from its
subprocess environment. Local sockets are required. The independent experiment
runner preserves recorded results when given `--output`. Matplotlib/NumPy are
needed only to regenerate scientific figures. See the experiment README for
split definitions, version assumptions, comparison limits, and negative results.

## Package

After updating the recorded outputs and building the paper:

```bash
python3 docs/paper/build_supplement.py
python3 docs/paper/package_submission.py
```

The source supplement verifies every included source against the validation
manifest. Its `reproduce.py` checks checksums, rebuilds, runs the complete suite,
and compares all environmental outcomes and work counts while ignoring timing.
The package excludes credentials, installed dependencies, caches, and historical
drafts. The old manuscript and records are preserved under `history/` locally.

## Submission status

The software is licensed under [Apache-2.0](../../LICENSE). Both authors'
affiliations and email addresses were confirmed on September 11, 2026. Final
author attestations, contributions, funding, conflicts, institutional release,
the EMNLP-draft status, and current journal instructions remain pending as listed
in `author_declarations.md`. The journal website returned an
HTTP 403 challenge; formatting, fees, and current submission policy have not been
verified. A local release/tag is not a published or permanently archived release.
No journal submission, email, arXiv replacement, or public push has been made.
