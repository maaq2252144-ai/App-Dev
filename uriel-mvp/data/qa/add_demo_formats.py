from pathlib import Path
import httpx

base = 'http://10.168.174.192:8000'
case_id = '3e8d6899da784ae4870ae764468570f3'
folder = Path(__file__).resolve().parents[2] / 'data/demo-case-formats'
with httpx.Client(base_url=base, timeout=60) as client:
    before = next(c for c in client.get('/api/workspace').json()['cases'] if c['id']==case_id)
    assert before['name']=='People v. Ramon Dela Vega (demo)'
    names = ['EX-02_Affidavit_of_Arrest_PO2_Villanueva.docx','EX-10_Counter-Affidavit_of_Accused.pdf']
    for name in names:
        if any(e['file']==name for e in before['evidence']):
            continue
        response=client.post(f'/api/workspace/cases/{case_id}/evidence',files={'file':(name,(folder/name).read_bytes())})
        response.raise_for_status()
        print('Added',response.json()['exhibit'],name)
    after = next(c for c in client.get('/api/workspace').json()['cases'] if c['id']==case_id)
    assert {e['id'] for e in before['evidence']} <= {e['id'] for e in after['evidence']}
    assert all(any(e['file']==name for e in after['evidence']) for name in names)
    assert {q['id'] for q in before['queue']}=={q['id'] for q in after['queue']}, 'No comparison should start automatically'
    print('Verified: both formats available, all originals retained, no automatic comparison.')
