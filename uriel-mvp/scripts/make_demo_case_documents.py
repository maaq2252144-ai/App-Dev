"""Create format variants from the existing fictional demo case originals."""
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter
from xml.sax.saxutils import escape
from pypdf import PdfReader
import pypdfium2

root = Path(__file__).resolve().parents[1]
folder = root / 'data/demo-case-formats'
preview = root / 'data/qa/demo-case-previews'
preview.mkdir(exist_ok=True)
for prefix, title in [('EX-02_', 'Affidavit of arrest'), ('EX-10_', 'Counter affidavit of accused')]:
    source = next(folder.glob(prefix + '*.txt'))
    text = source.read_text(encoding='utf-8').strip()
    paragraphs = text.split('\n\n')
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = Inches(.75)
    section.left_margin = section.right_margin = Inches(.85)
    style = doc.styles['Normal']
    style.font.name, style.font.size = 'Times New Roman', Pt(11)
    style.paragraph_format.line_spacing = 1.12
    style.paragraph_format.space_after = Pt(7)
    title_style = doc.styles['Title']
    title_style.font.name, title_style.font.size = 'Times New Roman', Pt(22)
    title_style.font.color.rgb = RGBColor(0,0,0)
    heading = doc.add_paragraph(title, 'Title')
    for properties in [title_style.element.get_or_add_pPr(), heading._p.get_or_add_pPr()]:
        borders = OxmlElement('w:pBdr')
        for edge in ['top','left','bottom','right','between','bar']:
            border = OxmlElement('w:' + edge)
            border.set(qn('w:val'),'nil')
            borders.append(border)
        properties.append(borders)
    for paragraph in paragraphs:
        doc.add_paragraph(paragraph)
    doc.save(source.with_suffix('.docx'))
    styles = getSampleStyleSheet()
    styles['BodyText'].fontName = 'Times-Roman'
    styles['BodyText'].fontSize, styles['BodyText'].leading = 11, 14
    styles['Title'].fontName, styles['Title'].fontSize = 'Times-Bold', 22
    content = [Paragraph(escape(title),styles['Title']),Spacer(1,10)]
    for paragraph in paragraphs:
        content += [Paragraph(escape(paragraph).replace('\n','<br/>'),styles['BodyText']),Spacer(1,7)]
    pdf = source.with_suffix('.pdf')
    SimpleDocTemplate(str(pdf),pagesize=letter,leftMargin=61,rightMargin=61,topMargin=54,bottomMargin=54).build(content)
    assert len(PdfReader(pdf).pages)==1, 'Original one-page evidence must remain one page'
    with pypdfium2.PdfDocument(str(pdf)) as document:
        document[0].render(scale=1.5).to_pil().save(preview/(source.stem+'.png'))
    print(source.stem + ': Word and PDF created; PDF is one page')
