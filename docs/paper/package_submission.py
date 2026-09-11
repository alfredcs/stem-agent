#!/usr/bin/env python3
"""Package journal-review materials and an aligned, unposted arXiv replacement."""
import hashlib
import io
from pathlib import Path
import tarfile
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DIST = HERE / 'dist'
DIST.mkdir(exist_ok=True)

# Flatten only the manuscript's external figure path for the arXiv source root.
tex = (HERE / 'stem_agent.tex').read_text().replace('../../experiments/environmental/results/final/', '')
arxiv_files = {name: (HERE / name).read_bytes() for name in (
    'references.bib', 'cognitive_pipeline.tex', 'results_generated.tex', 'architecture.pdf',
    'algorithm.sty', 'algorithmic.sty', 'preprint_changes.md',
)}
arxiv_files['stem_agent.tex'] = tex.encode()
arxiv_files['correctness.pdf'] = (ROOT / 'experiments/environmental/results/final/correctness.pdf').read_bytes()
arxiv_files['README.txt'] = b'Prepared replacement source for arXiv:2603.22359. Main file: stem_agent.tex. Not posted. Final author declarations and approval are required.\n'
arxiv = DIST / 'stem_agent_arxiv_v2.tar.gz'
with tarfile.open(arxiv, 'w:gz') as bundle:
    for name, content in sorted(arxiv_files.items()):
        info = tarfile.TarInfo(name)
        info.size = len(content)
        info.mode = 0o644
        bundle.addfile(info, io.BytesIO(content))
arxiv.with_name(arxiv.name + '.sha256').write_text(hashlib.sha256(arxiv.read_bytes()).hexdigest() + '  ' + arxiv.name + '\n')

names = [
    'stem_agent.pdf', 'stem_agent.tex', 'stem_agent.docx', 'architecture.svg', 'architecture.pdf', 'architecture.png',
    'references.bib', 'journal-numeric.csl', 'cognitive_pipeline.tex', 'results_generated.tex',
    'algorithm.sty', 'algorithmic.sty', 'cover_letter.md', 'cover_letter.docx', 'author_declarations.md',
    'publication_review.md', 'editorial_audit.md', 'revision_assessment.md', 'reviewer_response.md',
    'preprint_changes.md', 'submission_readiness.json', 'README.md',
    'build.py', 'update_results.py', 'draw_architecture.py', 'export_word.py', 'collect_validation.py',
    'check_documents.py',
    'build_supplement.py', 'package_submission.py', 'supplement/README.md', 'supplement/reproduce.py',
]
files = [HERE / name for name in names]
files.append(ROOT / 'LICENSE')
files.extend(p for p in (HERE / 'validation').glob('*') if p.suffix in {'.json', '.log', '.tex'})
files.extend(p for p in DIST.glob('*') if p.is_file() and (p.name.endswith('.tar.gz') or p.name.endswith('.sha256')))
archive = HERE / 'stem_agent_publication_bundle.zip'
with ZipFile(archive, 'w', ZIP_DEFLATED) as bundle:
    bundle.writestr('BUNDLE_README.txt', '''STEM Agent journal review package

Main manuscript: docs/paper/stem_agent.pdf
Editable manuscript: docs/paper/stem_agent.docx
Author actions: docs/paper/author_declarations.md and submission_readiness.json
Reproducible source and data: docs/paper/dist/stem_agent_experiment_supplement.tar.gz
Prepared arXiv replacement: docs/paper/dist/stem_agent_arxiv_v2.tar.gz

The source supplement contains all runtime sources, data, raw results, and reproduction scripts.
This package is for author/editorial review. Nothing has been submitted or posted.
''')
    checksums = []
    for file in sorted(set(files)):
        relative = file.relative_to(ROOT).as_posix()
        bundle.write(file, relative)
        checksums.append(f'{hashlib.sha256(file.read_bytes()).hexdigest()}  {relative}')
    bundle.writestr('SHA256SUMS', '\n'.join(checksums) + '\n')
print(archive)
print(arxiv)
