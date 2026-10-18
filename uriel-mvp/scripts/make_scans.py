"""Make scanned-looking test files (PNG image and image-only PDF) from a text sample.
Usage: python scripts/make_scans.py data/hard_case/docs/03_driver.txt data/scans"""
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
text = "\n".join(l for l in src.read_text(encoding="utf-8").splitlines())
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 28)
img = Image.new("RGB", (1600, 900), "white")
d = ImageDraw.Draw(img)
y = 40
for line in text.splitlines():
    d.text((50, y), line, fill="black", font=font)
    y += 44
png = out / (src.stem + ".png")
img.save(png)
pdf = pymupdf.open()
page = pdf.new_page(width=800, height=450)
page.insert_image(page.rect, filename=str(png))   # image only, no text layer = a "scanned" PDF
pdf.save(out / (src.stem + "_scan.pdf"))
print("wrote", png, out / (src.stem + "_scan.pdf"))
