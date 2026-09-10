#!/usr/bin/env python3
"""Export an editable Word copy from the canonical LaTeX manuscript."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def algorithm_for_word():
    """Keep the editable Word pseudocode derived from the same LaTeX steps."""
    source = (HERE / "cognitive_pipeline.tex").read_text()
    body = re.search(
        r"\\begin\{algorithmic\}\[1\](.*?)\\end\{algorithmic\}",
        source, re.DOTALL,
    ).group(1)
    output = [
        r"\begin{algorithm}",
        r"\textbf{Algorithm 1. Dependency-scoped workflow admission and execution}\par",
    ]
    steps = []
    for line in body.splitlines():
        line = line.strip().replace(r"\hfill", r"\quad")
        # Word's equation converter supports upright operator text but not
        # LaTeX small capitals within a math expression.
        line = line.replace(r"\textsc{", r"\mathrm{")
        if line.startswith(r"\REQUIRE"):
            output.append(r"\textbf{Input:} " + line[len(r"\REQUIRE"):].strip() + r"\par")
        elif line.startswith(r"\ENSURE"):
            output.append(r"\textbf{Output:} " + line[len(r"\ENSURE"):].strip() + r"\par")
        elif line.startswith(r"\STATE"):
            steps.append(r"\item " + line[len(r"\STATE"):].strip())
        elif line.startswith(r"\IF{"):
            steps.append(r"\item \textbf{if} " + line[4:-1] + r" \textbf{then}")
        elif line == r"\ELSE":
            steps.append(r"\item \textbf{else}")
        elif line == r"\ENDIF":
            steps.append(r"\item \textbf{end if}")
    output.extend([r"\begin{enumerate}", *steps, r"\end{enumerate}"])
    note = source.split(r"\noindent ", 1)[1].split(r"\endgroup", 1)[0].strip()
    output.extend([note, r"\end{algorithm}"])
    return "\n".join(output)


def export():
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement

    pandoc = os.environ.get("PANDOC") or shutil.which("pandoc")
    if not pandoc:
        try:
            import pypandoc
            pandoc = pypandoc.get_pandoc_path()
        except ImportError:
            raise SystemExit("Install Pandoc or pypandoc_binary; see README.md.")

    source = (HERE / "stem_agent.tex").read_text()
    source = source.replace(r"\input{cognitive_pipeline.tex}", algorithm_for_word())
    def expand_input(match):
        return re.sub(r"\\input\{([^}]+)\}", expand_input,
                      (HERE / match.group(1)).read_text())
    source = re.sub(r"\\input\{([^}]+)\}", expand_input, source)
    source = re.sub(r"(\\includegraphics(?:\[[^]]*\])?\{)([^}]+)\.pdf\}", r"\1\2.png}", source)
    labels = {"alg:pipeline": "1"}
    for kind in ("figure", "table"):
        for number, block in enumerate(re.findall(
                r"\\begin\{" + kind + r"\}.*?\\end\{" + kind + r"\}", source, re.DOTALL), 1):
            for label in re.findall(r"\\label\{([^}]+)\}", block):
                labels[label] = str(number)
    for label, number in labels.items():
        source = source.replace(r"\ref{" + label + "}", number)
    # The appendix reference is a letter in this single-appendix manuscript.
    source = source.replace(r"\ref{app:runtime}", "A")
    # Pandoc's LaTeX reader handles basic tabular more consistently than
    # tabularx's custom Y column. The same cells and captions are retained.
    source = source.replace(
        r"\begin{tabularx}{\textwidth}{@{}l>{\raggedright\arraybackslash}p{3.2cm}Y@{}}",
        r"\begin{tabular}{lll}",
    )
    source = source.replace(r"\begin{tabularx}{\textwidth}{@{}Yrrrr@{}}", r"\begin{tabular}{lrrrr}")
    source = source.replace(r"\begin{tabularx}{\textwidth}{@{}Yrr@{}}", r"\begin{tabular}{lrr}")
    source = source.replace(
        r"\begin{tabularx}{\textwidth}{@{}lrrY@{}}", r"\begin{tabular}{lrrl}"
    ).replace(r"\end{tabularx}", r"\end{tabular}")
    source = source.replace(r"\code{/ucp/}\newline\code{checkout-sessions}",
                            r"\code{/ucp/checkout-sessions}")
    with tempfile.TemporaryDirectory(prefix="stem-word-") as temp:
        temp = Path(temp)
        tex = temp / "manuscript.tex"
        tex.write_text(source)
        ast = json.loads(subprocess.check_output(
            [pandoc, str(tex), "--from=latex", "--to=json"], cwd=HERE
        ))
        # Keep Word metadata focused on the two authors; affiliations follow
        # as editable paragraphs instead of becoming one oversized author field.
        ast["meta"]["author"] = {
            "t": "MetaList", "c": [
                {"t": "MetaInlines", "c": [{"t": "Str", "c": name}]}
                for name in ("Alfred Shen", "Aaron H. Shen")
            ]
        }
        affiliations = [
            "Alfred Shen: Amazon, Seattle, WA, USA.",
            "Aaron H. Shen: Department of Computer Science, University of California, "
            "Los Angeles, Los Angeles, CA, USA.",
            "Correspondence: alfreshe@amazon.com. Aaron H. Shen: aaronshen321@g.ucla.edu.",
        ]
        ast["blocks"] = [
            {"t": "Para", "c": [{"t": "Str", "c": line}]}
            for line in affiliations
        ] + ast["blocks"]
        ast_file = temp / "manuscript.json"
        ast_file.write_text(json.dumps(ast))
        subprocess.run([
            pandoc, str(ast_file), "--from=json", "--to=docx", "--standalone",
            "--citeproc", "--number-sections",
            "--metadata=reference-section-title:References",
            f"--bibliography={HERE / 'references.bib'}",
            f"--csl={HERE / 'journal-numeric.csl'}",
            f"--resource-path={HERE}",
            "--output", str(HERE / "stem_agent.docx"),
        ], cwd=HERE, check=True)

    document = Document(HERE / "stem_agent.docx")
    for section in document.sections:
        section.page_width = Inches(8.2677)
        section.page_height = Inches(11.6929)
        section.top_margin = section.bottom_margin = Inches(0.91)
        section.left_margin = section.right_margin = Inches(0.91)
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.1
    normal.paragraph_format.space_after = Pt(12)
    for name in ("Body Text", "First Paragraph"):
        if name in document.styles:
            document.styles[name].base_style = normal
            document.styles[name].font.size = Pt(11)
            document.styles[name].paragraph_format.space_after = Pt(12)
            document.styles[name].paragraph_format.first_line_indent = Inches(0)
    for name in ("Title", "Author", "Heading 1", "Heading 2", "Abstract"):
        if name in document.styles:
            style = document.styles[name]
            style.font.name = "Times New Roman"
            style.font.color.rgb = RGBColor(0, 0, 0)
    document.styles["Title"].font.size = Pt(16)
    document.styles["Author"].font.size = Pt(11)
    abstract_heading = next(p for p in document.paragraphs if p.style.name == "Abstract Title")
    for paragraph in list(document.paragraphs):
        if paragraph.text in affiliations:
            abstract_heading._p.addprevious(paragraph._p)
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(3)
            for run in paragraph.runs:
                run.font.size = Pt(10)
    counters = {"Image Caption": 0, "Table Caption": 0}
    in_algorithm = False
    algorithm_depth = 0
    for paragraph in document.paragraphs:
        if paragraph.text.startswith("Algorithm 1. Dependency-scoped"):
            in_algorithm = True
        if in_algorithm:
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            paragraph.paragraph_format.keep_with_next = True
            for run in paragraph.runs:
                run.font.size = Pt(10)
            if paragraph._p.pPr.numPr is not None:
                control = paragraph.text.strip()
                if control == "end if" or control == "else":
                    algorithm_depth = max(0, algorithm_depth - 1)
                paragraph.paragraph_format.left_indent = Inches(0.28 + 0.16 * algorithm_depth)
                paragraph.paragraph_format.first_line_indent = Inches(-0.28)
                if control.startswith("if ") or control == "else":
                    algorithm_depth += 1
            if paragraph.text.startswith("The application returns"):
                paragraph.paragraph_format.keep_with_next = False
                paragraph.paragraph_format.space_before = Pt(6)
                paragraph.paragraph_format.space_after = Pt(12)
                in_algorithm = False
        if paragraph.style.name in counters:
            key = paragraph.style.name
            counters[key] += 1
            label = "Figure" if key == "Image Caption" else "Table"
            run = paragraph.add_run(f"{label} {counters[key]}. ")
            run.bold = True
            paragraph.runs[0]._r.addprevious(run._r)
        if paragraph.style.name == "Captioned Figure":
            paragraph.paragraph_format.keep_with_next = True
    document.core_properties.title = "STEM Agent: Dependency-Scoped Validation of Reusable Environmental Data Workflows"
    document.core_properties.author = "Alfred Shen; Aaron H. Shen"
    document.core_properties.subject = "Environmental research software and controlled systems evaluation"
    document.core_properties.comments = ""
    for table in document.tables:
        widths = {5: (1.55, 1.40, 1.20, 1.10, 1.10), 3: (3.30, 1.00, 2.05)}[len(table.columns)]
        table.autofit = False
        for column, width in zip(table.columns, widths, strict=True):
            column.width = Inches(width)
        header = OxmlElement("w:tblHeader")
        table.rows[0]._tr.get_or_add_trPr().append(header)
        for row in table.rows:
            for cell, width in zip(row.cells, widths, strict=True):
                cell.width = Inches(width)
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.space_after = Pt(4)
                    for run in paragraph.runs:
                        run.font.size = Pt(9)
    for section in document.sections:
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field = OxmlElement("w:fldSimple")
        from docx.oxml.ns import qn
        field.set(qn("w:instr"), "PAGE")
        footer._p.append(field)
    # Preserve the figure's aspect ratio within the text width.
    max_width = Inches(6.44)
    for shape in document.inline_shapes:
        if shape.width > max_width:
            ratio = max_width / shape.width
            shape.width = int(shape.width * ratio)
            shape.height = int(shape.height * ratio)
    document.save(HERE / "stem_agent.docx")

    subprocess.run([
        pandoc, str(HERE / "cover_letter.md"), "--to=docx",
        "--output", str(HERE / "cover_letter.docx"),
    ], check=True)
    letter = Document(HERE / "cover_letter.docx")
    letter.core_properties.title = "STEM Agent cover letter"
    letter.core_properties.author = "Alfred Shen"
    letter.core_properties.comments = ""
    letter.styles["Normal"].font.name = "Times New Roman"
    letter.styles["Normal"].font.size = Pt(11)
    letter.save(HERE / "cover_letter.docx")
    print("Wrote stem_agent.docx and cover_letter.docx")


if __name__ == "__main__":
    export()
