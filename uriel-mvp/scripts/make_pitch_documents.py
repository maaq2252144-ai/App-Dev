"""Create fictional Word and PDF evidence from the existing pitch statements."""
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
folder = ROOT / "data" / "pitch-demo"
for stem, title in [("01_Witness_statement", "Witness statement of Nilo Abad"),
                    ("02_Alibi_statement", "Statement of Maria Tan")]:
    paragraphs = (folder / (stem + ".txt")).read_text(encoding="utf-8").splitlines()
    paragraphs = [p.replace("—", "-") for p in paragraphs if p.strip()]
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = Inches(1)
    section.left_margin = section.right_margin = Inches(1)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(12)
    normal.paragraph_format.space_after = Pt(12)
    normal.paragraph_format.line_spacing = 1.2
    doc.styles["Title"].font.color.rgb = RGBColor(0, 0, 0)
    title_paragraph = doc.add_paragraph(title, "Title")
    for properties in [doc.styles["Title"].element.get_or_add_pPr(), title_paragraph._p.get_or_add_pPr()]:
        for border in list(properties.findall(qn("w:pBdr"))):
            properties.remove(border)
        borders = OxmlElement("w:pBdr")
        for edge in ["top", "left", "bottom", "right", "between", "bar"]:
            border = OxmlElement("w:" + edge)
            border.set(qn("w:val"), "nil")
            borders.append(border)
        properties.append(borders)
    doc.add_paragraph("\n".join(paragraphs))
    doc.sections[0].footer.paragraphs[0].text = "Fictional evidence for the Uriel product demonstration"
    doc.save(folder / (stem + ".docx"))
    styles = getSampleStyleSheet()
    styles["BodyText"].fontSize, styles["BodyText"].leading = 12, 17
    content = [Paragraph(escape(title), styles["Title"]), Spacer(1, 20)]
    for text in paragraphs:
        content += [Paragraph(escape(text), styles["BodyText"]), Spacer(1, 14)]
    SimpleDocTemplate(str(folder / (stem + ".pdf")), pagesize=letter,
                      rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=72).build(content)
    print(f"Created {stem}.docx and {stem}.pdf")
