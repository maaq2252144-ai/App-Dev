from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from uriel import ingest,corroborate
root=Path(__file__).resolve().parents[2]
docs=[]
for n,name in enumerate(['01_Witness_statement.docx','02_Alibi_statement.pdf'],1):
    docs.append({'id':n,'filename':name,'pages':ingest.ingest(name,(root/'data/pitch-demo'/name).read_bytes())})
print(corroborate.corroborate(*docs))
