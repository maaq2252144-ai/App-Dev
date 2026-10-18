"""Integration checks for persistence, source provenance and case boundaries."""
import json
import tempfile
import threading
import time
import unittest
from http.server import HTTPServer
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from uriel import settings, store, workspace, corroborate, facts
from uriel.textutil import source_passages
from uriel.api import app
from test_connected import FakeOllama


class Workspace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.saved = {k: getattr(settings, k) for k in ("DATA_DIR", "DB_PATH", "UPLOAD_DIR", "OLLAMA_URL")}
        settings.DATA_DIR, settings.DB_PATH, settings.UPLOAD_DIR = root, root / "test.db", root / "uploads"
        self.server = HTTPServer(("127.0.0.1", 0), FakeOllama)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        settings.OLLAMA_URL = f"http://127.0.0.1:{self.server.server_port}"
        self.client = TestClient(app)
        self.client.__enter__()
        self.case = self.client.post('/api/workspace/cases', json={"name":"Test case", "court":"RTC"}).json()['id']

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        for k, v in self.saved.items():
            setattr(settings, k, v)
        self.tmp.cleanup()

    def upload(self, text, case=None, name="statement.txt"):
        r = self.client.post(f'/api/workspace/cases/{case or self.case}/evidence', files={"file": (name, text.encode())})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()['id']

    def current(self):
        return next(c for c in self.client.get('/api/workspace').json()['cases'] if c['id'] == self.case)

    def wait(self, job_id):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            job = next(j for j in self.current()['queue'] if j['id'] == job_id)
            if job['status'] in ('completed','failed'):
                return job
            time.sleep(.03)
        self.fail('Queue did not complete')

    def test_upload_compare_review_export_and_persistence(self):
        a = self.upload('DECLARANT: Nilo Abad\nBen was loading boxes at the warehouse at nine in the evening.')
        b = self.upload('Ben was at the house with me at nine in the evening.')
        r = self.client.post(f'/api/workspace/cases/{self.case}/comparisons', json={"document_ids":[a,b]})
        self.assertEqual(r.status_code, 202, r.text)
        job_id = r.json()['job_ids'][0]
        self.assertEqual(self.wait(job_id)['status'], 'completed')
        c = self.current()
        self.assertEqual(len(c['flags']), 1)
        self.assertEqual(c['flags'][0]['a']['page'], 1)
        self.assertEqual(c['flags'][0]['confidence'], 'high')
        self.assertEqual(c['summary']['contradictions'], [])
        route = f'/api/workspace/jobs/{job_id}/links/0/review'
        self.assertEqual(self.client.post(route, json={"decision":"confirm","note":"Check the time"}).status_code, 200)
        c = self.current()
        self.assertEqual(len(c['flags']), 0)
        self.assertIn('Check the time', c['summary']['contradictions'][0])
        exported = self.client.get(f'/api/workspace/cases/{self.case}/summary').text
        self.assertIn('loading boxes at the warehouse', exported)
        self.assertIn('Check the time', exported)
        self.assertEqual(self.client.get(f'/api/workspace/evidence/{a}/file').status_code, 200)
        # A newly opened app session still reads the persisted records.
        self.client.__exit__(None,None,None)
        self.client = TestClient(app)
        self.client.__enter__()
        self.assertEqual(self.current()['findings'][0]['review'], 'confirm')
        self.client.post(route, json={"decision":"dismiss","note":"Reconsidered"})
        self.assertEqual(self.current()['summary']['contradictions'], [])
        self.assertEqual(self.client.post(route.replace('/0/', '/999/'), json={"decision":"confirm"}).status_code, 404)

    def test_rename_case_preserves_contents_and_persists(self):
        doc = self.upload('Saved case evidence')
        board = {"nodes":[{"id":"one","x":15,"y":20,"label":"Witness","exhibit":""}],"connections":[]}
        self.client.put(f'/api/workspace/cases/{self.case}/whiteboard', json=board)
        before = self.current()
        route = f'/api/workspace/cases/{self.case}'
        renamed = 'People v. Reyes & "Others" <2026>'
        response = self.client.patch(route, json={"name": f'  {renamed}  '})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"id":self.case, "name":renamed})
        after = self.current()
        self.assertEqual(after['name'], renamed)
        for field in ('id', 'number', 'court', 'team', 'evidence', 'whiteboard', 'findings'):
            self.assertEqual(after[field], before[field])
        self.assertEqual(after['evidence'][0]['id'], doc)
        self.assertIn(renamed, self.client.get(route + '/summary').text)
        audit_before = self.client.get('/api/workspace').json()['audit']
        self.assertTrue(any('Renamed case Test case to ' + renamed == entry['text'] for entry in audit_before))
        self.client.patch(route, json={"name":renamed})
        self.assertEqual(self.client.get('/api/workspace').json()['audit'], audit_before)
        self.client.__exit__(None,None,None)
        self.client = TestClient(app)
        self.client.__enter__()
        self.assertEqual(self.current()['name'], renamed)

    def test_rename_case_rejects_invalid_names_and_unknown_case(self):
        route = f'/api/workspace/cases/{self.case}'
        for name in ('', '   ', 'x' * 201, None):
            self.assertEqual(self.client.patch(route, json={"name":name}).status_code, 422)
        self.assertEqual(self.current()['name'], 'Test case')
        self.assertEqual(self.client.patch('/api/workspace/cases/missing', json={"name":"New name"}).status_code, 404)

    def test_case_boundaries_and_bad_uploads(self):
        a = self.upload('First statement')
        other = self.client.post('/api/workspace/cases', json={"name":"Other"}).json()['id']
        b = self.upload('Second statement', other)
        route = f'/api/workspace/cases/{self.case}/comparisons'
        self.assertEqual(self.client.post(route,json={"document_ids":[a,b]}).status_code,400)
        self.assertEqual(self.client.post(route,json={"document_ids":[a,a]}).status_code,400)
        self.assertEqual(self.client.post('/api/workspace/cases',json={"name":"  "}).status_code,422)
        for name, data in [('clip.mp4',b'video'),('empty.txt',b'')]:
            self.assertIn(self.client.post(f'/api/workspace/cases/{self.case}/evidence',files={"file":(name,data)}).status_code,(400,422))

    def test_whiteboard_validation_and_saved_coordinates(self):
        route = f'/api/workspace/cases/{self.case}/whiteboard'
        board = {"nodes":[{"id":"one","x":15,"y":20,"label":"Witness","exhibit":""}],"connections":[]}
        self.assertEqual(self.client.put(route,json=board).status_code,200)
        self.assertEqual(self.current()['whiteboard']['nodes'][0]['x'],15)
        board['connections'] = [['one','missing']]
        self.assertEqual(self.client.put(route,json=board).status_code,422)

    def test_failure_and_retry(self):
        a, b = self.upload('loading boxes at the warehouse'), self.upload('was at the house with me')
        with patch('uriel.workspace.corroborate.corroborate',side_effect=RuntimeError('Model offline')):
            job_id = self.client.post(f'/api/workspace/cases/{self.case}/comparisons',json={"document_ids":[a,b]}).json()['job_ids'][0]
            self.assertEqual(self.wait(job_id)['status'],'failed')
        self.assertEqual(self.client.post(f'/api/workspace/jobs/{job_id}/retry').status_code,202)
        self.assertEqual(self.wait(job_id)['status'],'completed')

    def test_group_selection_creates_pairwise_jobs_and_fact_cache(self):
        ids = [self.upload('loading boxes at the warehouse'), self.upload('was at the house with me'), self.upload('unrelated text')]
        jobs = self.client.post(f'/api/workspace/cases/{self.case}/comparisons',json={"document_ids":ids}).json()['job_ids']
        self.assertEqual(len(jobs),3)
        for job in jobs:
            self.assertEqual(self.wait(job)['status'],'completed')
        self.assertEqual(self.client.post(f'/api/extract/{ids[0]}').status_code,200)
        d = self.client.get(f'/api/documents/{ids[0]}').json()
        self.assertEqual(d['facts_result']['facts'][0]['quote'],'loading boxes at the warehouse')

    def test_restart_resumes_unfinished_jobs(self):
        a, b = self.upload('loading boxes at the warehouse'), self.upload('was at the house with me')
        self.client.__exit__(None,None,None)
        with store.conn() as db:
            db.execute("INSERT INTO workspace_jobs(id,case_id,doc_a,doc_b,status) VALUES(?,?,?,?,'processing')",('restart-job',self.case,a,b))
        self.client = TestClient(app)
        self.client.__enter__()
        self.assertEqual(self.wait('restart-job')['status'],'completed')


class SourceReferences(unittest.TestCase):
    def test_ocr_passages_are_preserved_and_invalid_references_dropped(self):
        a = {"id":1,"filename":"a.pdf","pages":[{"page":2,"method":"ocr","text":"| saw Ben at the warehouse."}]}
        b = {"id":2,"filename":"b.txt","pages":[{"page":1,"method":"text","text":"Ben was at home."}]}
        raw = {"links":[{"a_ref":"A1","b_ref":"B1","relation":"contradicts","explanation":"Different places"},
                         {"a_ref":"B1","b_ref":"B1","relation":"supports","explanation":"Invalid source"}]}
        with patch('uriel.ollama.chat_json',return_value=raw):
            result = corroborate.corroborate(a,b)
        self.assertEqual(result['links'][0]['a'],{"quote":"| saw Ben at the warehouse.","page":2})
        self.assertEqual(result['dropped_unverified'],1)
        with patch('uriel.ollama.chat_json',return_value={"facts":[{"ref":"S1","who":"Ben","confidence":"high"},{"ref":"S999"}]}):
            result = facts.extract_facts(a)
        self.assertEqual(result['facts'][0]['quote'],'| saw Ben at the warehouse.')
        self.assertEqual(result['facts'][0]['page'],2)
        self.assertEqual(result['dropped_unverified'],1)

    def test_character_budget_and_literal_page_slices(self):
        doc = {"pages":[{"page":3,"text":"x" * 2000},{"page":4,"text":"final paragraph"}]}
        prompt, refs, truncated = source_passages(doc,'A',100)
        self.assertLessEqual(len(prompt),100)
        self.assertTrue(truncated)
        self.assertEqual(refs['A1']['page'],3)
        self.assertIn(refs['A1']['quote'],doc['pages'][0]['text'])
