from pathlib import Path
from urllib.request import urlopen
import json

base = 'http://10.168.174.192:8000'
root = Path(__file__).resolve().parents[2]
workspace = json.load(urlopen(base + '/api/workspace'))
case = next(c for c in workspace['cases'] if c['id'] == '3e8d6899da784ae4870ae764468570f3')
assert case['name'] == 'People v. Ramon Dela Vega (demo)'
folder = root / 'data/demo-case-formats'
folder.mkdir(exist_ok=True)
for prefix in ['EX-02_', 'EX-10_']:
    evidence = next(e for e in case['evidence'] if e['file'].startswith(prefix))
    data = urlopen(base + f"/api/workspace/evidence/{evidence['id']}/file").read()
    (folder / evidence['file']).write_bytes(data)
    print(evidence['file'])
    print(data.decode('utf-8'))
