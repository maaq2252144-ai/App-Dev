from pathlib import Path
import pymupdf
root = Path(__file__).resolve().parents[1]
for folder in [root/'data/pitch-demo',root/'data/qa/word-render']:
    for path in folder.glob('*.pdf'):
        if path.stem not in ['01_Witness_statement','02_Alibi_statement']:
            continue
        with pymupdf.open(path) as doc:
            for n,page in enumerate(doc,1):
                out = root/'data/qa/document-previews'/f'{folder.name}-{path.stem}-{n}.png'
                out.parent.mkdir(parents=True,exist_ok=True)
                page.get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).save(out)
                print(out.name)
