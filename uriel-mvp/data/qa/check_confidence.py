from pathlib import Path
import json
import time
import httpx

root = Path(__file__).resolve().parents[2]
client = httpx.Client(base_url="http://127.0.0.1:8002", timeout=60)
case = client.post('/api/workspace/cases', json={'name':'Fictional demo Word and PDF confidence'}).json()['id']
ids = []
for filename in ['01_Witness_statement.docx', '02_Alibi_statement.pdf']:
    path = root / 'data/pitch-demo' / filename
    response = client.post(f'/api/workspace/cases/{case}/evidence', files={'file':(filename,path.read_bytes())})
    response.raise_for_status()
    ids.append(response.json()['id'])
job = client.post(f'/api/workspace/cases/{case}/comparisons',json={'document_ids':ids}).json()['job_ids'][0]
print('Started real-model Word/PDF comparison', flush=True)
for _ in range(180):
    workspace = client.get('/api/workspace').json()
    current = next(c for c in workspace['cases'] if c['id']==case)
    result = next(j for j in current['queue'] if j['id']==job)
    if result['status'] in ('completed','failed'):
        assert result['status']=='completed', result
        assert current['findings'], 'Expected a source-linked finding for the fictional conflicting statements'
        assert all(f['confidence'] in ('high','medium','low') for f in current['findings'])
        assert all(f['review'] is None for f in current['findings'])
        (root/'data/qa/confidence-result.json').write_text(json.dumps({'case_id':case,'job_id':job,'levels':[f['confidence'] for f in current['findings']]}))
        print('PASS: Word/PDF comparison completed; model confidence:', [f['confidence'] for f in current['findings']], flush=True)
        break
    time.sleep(2)
else:
    raise TimeoutError('Real comparison did not finish in six minutes')
