"""Evidence can leave a case without destroying its source or review history."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from uriel import settings, store, workspace
from uriel.api import app


class EvidenceRemoval(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = {k: getattr(settings, k) for k in ('DATA_DIR', 'DB_PATH', 'UPLOAD_DIR')}
        root = Path(self.tmp.name)
        settings.DATA_DIR, settings.DB_PATH, settings.UPLOAD_DIR = root, root / 'test.db', root / 'uploads'
        self.client = TestClient(app)
        self.client.__enter__()
        self.case = self.client.post('/api/workspace/cases', json={'name': 'Removal test'}).json()['id']
        self.a, self.b, self.c = [self.upload(f'Witness {label} was at home.') for label in ('A', 'B', 'C')]

    def tearDown(self):
        self.client.__exit__(None, None, None)
        for key, value in self.saved.items():
            setattr(settings, key, value)
        self.tmp.cleanup()

    def upload(self, text):
        return self.client.post(f'/api/workspace/cases/{self.case}/evidence', files={'file': ('witness.txt', text.encode())}).json()['id']

    def current(self):
        return next(c for c in workspace.snapshot()['cases'] if c['id'] == self.case)

    def remove(self, doc_id=None, case_id=None):
        return self.client.delete(f'/api/workspace/cases/{case_id or self.case}/evidence/{doc_id or self.a}')

    def restore(self, doc_id=None, case_id=None):
        return self.client.post(f'/api/workspace/cases/{case_id or self.case}/evidence/{doc_id or self.a}/restore')

    def result(self, a, b):
        return {'doc_a': {'id': a, 'filename': 'A.txt', 'text_version': 0},
                'doc_b': {'id': b, 'filename': 'B.txt', 'text_version': 0},
                'links': [{'a': {'page': 1, 'quote': 'Witness A'}, 'b': {'page': 1, 'quote': 'Witness B'},
                           'relation': 'supports', 'explanation': 'Saved corroboration', 'review': None}]}

    def job(self, name, a, b, status='completed'):
        with store.conn() as db:
            db.execute('INSERT INTO workspace_jobs(id,case_id,doc_a,doc_b,status,payload) VALUES(?,?,?,?,?,?)',
                       (name, self.case, a, b, status, json.dumps(self.result(a, b)) if status == 'completed' else None))

    def test_remove_and_restore_preserve_original_text_revisions_and_restart(self):
        source = self.client.get(f'/api/workspace/evidence/{self.a}/file').content
        self.client.post(f'/api/workspace/evidence/{self.a}/pages/1/review', json={
            'text': 'Witness A was at home.', 'base_revision': 0, 'note': 'Checked original'})
        self.assertEqual(self.remove().status_code, 200)
        self.assertNotIn(self.a, [e['id'] for e in self.current()['evidence']])
        self.assertEqual(self.client.get(f'/api/workspace/evidence/{self.a}/file').content, source)
        self.assertTrue(store.get_document(self.a)['pages'][0]['reviewed'])
        removed = self.client.get(f'/api/workspace/cases/{self.case}/removed-evidence').json()
        self.assertEqual([d['id'] for d in removed], [self.a])
        self.client.__exit__(None, None, None)
        self.client = TestClient(app)
        self.client.__enter__()
        self.assertNotIn(self.a, [e['id'] for e in self.current()['evidence']])
        self.assertEqual(self.restore().status_code, 200)
        self.assertIn(self.a, [e['id'] for e in self.current()['evidence']])
        self.assertEqual(self.client.get(f'/api/workspace/cases/{self.case}/removed-evidence').json(), [])

    def test_dependent_analysis_and_board_leave_active_case_and_return_on_restore(self):
        self.job('related', self.a, self.b)
        self.job('unrelated', self.b, self.c)
        review = '/api/workspace/jobs/related/links/0/review'
        self.assertEqual(self.client.post(review, json={'decision': 'confirm', 'note': 'Retain this review'}).status_code, 200)
        board = {'nodes': [{'id': 'a', 'exhibit': f'EX-{self.a:04d}', 'label': 'A', 'x': 10, 'y': 20},
                           {'id': 'b', 'exhibit': f'EX-{self.b:04d}', 'label': 'B', 'x': 50, 'y': 60}], 'connections': [['a', 'b']]}
        board_route = f'/api/workspace/cases/{self.case}/whiteboard'
        self.assertEqual(self.client.put(board_route, json=board).status_code, 200)
        self.assertEqual(self.remove().status_code, 200)
        case = self.current()
        self.assertEqual([q['id'] for q in case['queue']], ['unrelated'])
        self.assertEqual(case['summary']['corroborations'], [])
        self.assertEqual([n['id'] for n in case['whiteboard']['nodes']], ['b'])
        self.assertEqual(case['whiteboard']['connections'], [])
        self.assertEqual(self.client.put(board_route, json=board).status_code, 409)
        self.assertEqual(self.client.post(review, json={'decision': 'confirm'}).status_code, 409)
        self.assertEqual(self.restore().status_code, 200)
        case = self.current()
        self.assertEqual(sorted(case['whiteboard']['nodes'], key=lambda n: n['id']), sorted(board['nodes'], key=lambda n: n['id']))
        self.assertEqual(case['whiteboard']['connections'], board['connections'])
        self.assertIn('Retain this review', case['summary']['corroborations'][0])

    def test_queued_jobs_are_cancelled_and_archived_evidence_cannot_be_compared(self):
        self.job('queued-job', self.a, self.b, 'queued')
        self.job('failed-job', self.a, self.b, 'failed')
        self.assertEqual(self.remove().json()['cancelled_comparisons'], 1)
        with patch('uriel.workspace.corroborate.corroborate') as model:
            workspace.run_job('queued-job')
            model.assert_not_called()
        self.assertEqual(self.client.post(f'/api/workspace/cases/{self.case}/comparisons', json={'document_ids': [self.a, self.b]}).status_code, 400)
        self.assertEqual(self.client.post('/api/workspace/jobs/failed-job/retry').status_code, 409)
        self.assertEqual(self.restore().status_code, 200)
        with store.conn() as db:
            self.assertEqual(db.execute("SELECT status FROM workspace_jobs WHERE id='queued-job'").fetchone()[0], 'cancelled')

    def test_running_worker_finishes_before_removal(self):
        entered, finish = threading.Event(), threading.Event()
        def compare(a, b):
            entered.set()
            if not finish.wait(10):
                raise RuntimeError('Test worker timed out')
            return self.result(a['id'], b['id'])
        with patch('uriel.workspace.corroborate.corroborate', side_effect=compare):
            job = self.client.post(f'/api/workspace/cases/{self.case}/comparisons', json={'document_ids': [self.a, self.b]}).json()['job_ids'][0]
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual(self.remove().status_code, 409)
                self.assertIn(self.a, [e['id'] for e in self.current()['evidence']])
            finally:
                finish.set()
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if next(q for q in self.current()['queue'] if q['id'] == job)['status'] == 'completed':
                    break
                time.sleep(.02)
            self.assertEqual(self.remove().status_code, 200)

    def test_wrong_case_and_repeated_actions_do_not_change_evidence(self):
        other = self.client.post('/api/workspace/cases', json={'name': 'Other case'}).json()['id']
        self.assertEqual(self.remove(case_id=other).status_code, 404)
        self.assertEqual(self.restore(case_id=other).status_code, 404)
        self.assertEqual(len(self.current()['evidence']), 3)
        self.assertEqual(self.remove().status_code, 200)
        self.assertEqual(self.remove().status_code, 404)
        self.assertEqual(self.restore(case_id=other).status_code, 404)
        self.assertEqual(self.restore().status_code, 200)
        self.assertEqual(self.restore().status_code, 404)
