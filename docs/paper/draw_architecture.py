#!/usr/bin/env python3
"""Draw the evaluated workflow path as editable SVG and vector/raster exports."""
from html import escape
from pathlib import Path
import cairosvg

HERE = Path(__file__).resolve().parent
parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="845" viewBox="0 0 1100 845">',
'<defs><marker id="arrow" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto"><path d="M0,0 L9,4.5 L0,9" fill="#334155"/></marker></defs>',
'<rect width="1100" height="845" fill="white"/>']

def text(x, y, lines, size=19, weight='normal', anchor='middle'):
    for i, line in enumerate(lines):
        parts.append(f'<text x="{x}" y="{y+i*(size+9)}" font-family="DejaVu Sans,sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="#152238">{escape(line)}</text>')

def box(x,y,w,h,title,lines,fill='#eef5fa'):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="#55758d" stroke-width="1.6"/>')
    text(x+w/2,y+31,[title],19,'bold')
    text(x+w/2,y+62,lines,16)

def arrow(coords,dashed=False):
    dash=' stroke-dasharray="7 5"' if dashed else ''
    parts.append(f'<path d="{coords}" fill="none" stroke="#334155" stroke-width="2"{dash} marker-end="url(#arrow)"/>')

box(40,25,300,95,'REST','POST /api/v1/chat'.splitlines())
box(400,25,300,95,'Legacy A2A',['tasks/send'])
box(760,25,300,95,'AG-UI',['Server-sent events'])
arrow('M190 120 L190 148 L390 148 L390 169')
arrow('M550 120 L550 169')
arrow('M910 120 L910 148 L710 148 L710 169')
box(230,170,640,90,'Configured StemAgent workflow handler',['Canonical task inputs and host-supplied execution scope'])
arrow('M550 260 L550 309')
box(40,310,300,150,'Executable candidate',['Ordered tool traces','Explicit input/output bindings','Separate calibration tasks'])
box(400,310,300,150,'Replay admission',['Fingerprint → cached evidence','Miss → execute and verify','Reject or admit'])
box(760,310,300,150,'Declared dependencies',['Tool schemas and data versions','Quality policy and verifier','Current tool capabilities'])
arrow('M340 385 L399 385',True)
arrow('M760 385 L702 385',True)
arrow('M550 460 L550 519')
text(588,497,['admitted'],14)
box(400,520,300,100,'Execution engine',['Bind → authorize → execute'])
box(40,520,300,100,'Evidence log',['Replay verdicts and step outcomes'],'#f4f4f4')
arrow('M400 560 L342 560',True)
box(760,520,300,100,'Separate remote check',['Official MCP SDK','Streamable HTTP fixture'],'#f4f4f4')
arrow('M550 620 L550 684')
box(180,685,740,100,'Environmental tools through the MCP manager',['Read archived observations → normalize/filter → aggregate with provenance'])
text(550,815,['Benchmark tools run locally on public EPA records; no model inference.'],15)
parts.append('</svg>')
svg='\n'.join(parts)
(HERE/'architecture.svg').write_text(svg)
cairosvg.svg2pdf(bytestring=svg.encode(),write_to=str(HERE/'architecture.pdf'))
cairosvg.svg2png(bytestring=svg.encode(),write_to=str(HERE/'architecture.png'),scale=2)
print('Generated architecture.svg, architecture.pdf, architecture.png')
