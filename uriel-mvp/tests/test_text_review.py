import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from uriel import settings, store, workspace
from uriel.api import app
from scripts.benchmark_ocr import metrics


class TextReview(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.saved={k:getattr(settings,k) for k in ('DATA_DIR','DB_PATH','UPLOAD_DIR')}
        root=Path(self.tmp.name)
        settings.DATA_DIR,settings.DB_PATH,settings.UPLOAD_DIR=root,root/'test.db',root/'uploads'
        self.client=TestClient(app)
        self.client.__enter__()
        self.case=self.client.post('/api/workspace/cases',json={'name':'Fictional OCR review test'}).json()['id']
        self.doc=self.client.post(f'/api/workspace/cases/{self.case}/evidence',files={'file':('witness.txt',b'I saw Ben at home at 9 PM.')}).json()['id']

    def tearDown(self):
        self.client.__exit__(None,None,None)
        for k,v in self.saved.items():setattr(settings,k,v)
        self.tmp.cleanup()

    def correction(self,text='I saw Ben at home at 9 PM.',version=0):
        return self.client.post(f'/api/workspace/evidence/{self.doc}/pages/1/review',json={'text':text,'base_revision':version,'note':'Checked against the original fictional text'})

    def test_review_preserves_original_and_history_and_blocks_old_writes(self):
        original=self.client.get(f'/api/workspace/evidence/{self.doc}/file').content
        result=self.correction('I saw Ben at home at 9:00 PM.')
        self.assertEqual(result.status_code,200,result.text)
        p=result.json()['pages'][0]
        self.assertEqual(p['original_text'],'I saw Ben at home at 9 PM.')
        self.assertEqual(p['text'],'I saw Ben at home at 9:00 PM.')
        self.assertTrue(p['reviewed'])
        self.assertEqual(self.correction().status_code,409)
        self.assertEqual(self.client.get(f'/api/workspace/evidence/{self.doc}/file').content,original)
        history=self.client.get(f'/api/workspace/evidence/{self.doc}/pages/1/history').json()
        self.assertEqual(len(history['versions']),1)
        self.assertEqual(history['versions'][0]['kind'],'review')
        with store.conn() as db:
            raw=json.loads(db.execute('SELECT pages FROM documents WHERE id=?',(self.doc,)).fetchone()[0])
        self.assertEqual(raw[0]['text'],'I saw Ben at home at 9 PM.')

    def test_text_changes_mark_facts_and_comparisons_outdated(self):
        b=self.client.post(f'/api/workspace/cases/{self.case}/evidence',files={'file':('other.txt',b'Ben was elsewhere.')}).json()['id']
        payload={'doc_a':{'id':self.doc,'text_version':0},'doc_b':{'id':b,'text_version':0},
                 'links':[{'a':{'page':1,'quote':'I saw Ben'},'b':{'page':1,'quote':'Ben was elsewhere.'},'relation':'contradicts','explanation':'Different places'}]}
        with store.conn() as db:
            db.execute("INSERT INTO workspace_jobs(id,case_id,doc_a,doc_b,status,payload) VALUES(?,?,?,?,'completed',?)",('old-job',self.case,self.doc,b,json.dumps(payload)))
        store.save_result('facts',[self.doc],{'text_version':0,'facts':[]})
        review='/api/workspace/jobs/old-job/links/0/review'
        self.assertEqual(self.client.post(review,json={'decision':'confirm'}).status_code,200)
        self.assertEqual(len(workspace.snapshot()['cases'][0]['summary']['contradictions']),1)
        self.assertEqual(self.correction().status_code,200)
        case=workspace.snapshot()['cases'][0]
        self.assertTrue(case['findings'][0]['stale'])
        self.assertEqual(case['summary']['contradictions'],[])
        self.assertTrue(store.latest_facts(self.doc)['stale'])
        self.assertEqual(self.client.post(review,json={'decision':'confirm'}).status_code,409)
        exported=self.client.get(f'/api/workspace/cases/{self.case}/summary').text
        self.assertNotIn('Different places',exported)

    def test_image_preview_rerun_and_review_keep_all_versions(self):
        fixture=Path(__file__).resolve().parent.parent/'data/sample_scans/03_driver.png'
        doc=self.client.post(f'/api/workspace/cases/{self.case}/evidence',files={'file':('scan.png',fixture.read_bytes())}).json()['id']
        p=store.get_document(doc)['pages'][0]
        self.assertIn('words',p)
        self.assertIn('confidence',p['words'][0])
        before=self.client.get(f'/api/workspace/evidence/{doc}/file').content
        image=self.client.get(f'/api/workspace/evidence/{doc}/pages/1/image')
        self.assertEqual(image.status_code,200)
        self.assertTrue(image.content.startswith(b'\x89PNG'))
        self.assertEqual(self.client.get(f'/api/workspace/evidence/{doc}/pages/999/image').status_code,404)
        mocked={'text':'Improved OCR text','words':[],'ocr':{'uncertain_words':0}}
        with patch('uriel.text_review.ocr.analyze_image',return_value=mocked):
            r=self.client.post(f'/api/workspace/evidence/{doc}/pages/1/ocr',json={'base_revision':0})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['pages'][0]['text'],'Improved OCR text')
        self.assertFalse(r.json()['pages'][0]['reviewed'])
        rev=r.json()['pages'][0]['revision']
        r=self.client.post(f'/api/workspace/evidence/{doc}/pages/1/review',json={'text':'Checked OCR text','base_revision':rev,'note':'Checked original'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['pages'][0]['ocr_text'],'Improved OCR text')
        history=self.client.get(f'/api/workspace/evidence/{doc}/pages/1/history').json()
        self.assertEqual(len(history['versions']),2)
        self.assertEqual(self.client.get(f'/api/workspace/evidence/{doc}/file').content,before)

    def test_whitespace_only_edits_are_rejected(self):
        self.assertEqual(self.correction(' ').status_code,422)


class BenchmarkMetrics(unittest.TestCase):
    def test_metrics_detect_negation_and_digit_errors(self):
        r=metrics('Ben was not home at 9 PM.','Ben was home at 8 PM.',['not','9 PM'])
        self.assertGreater(r['character_error_rate'],0)
        self.assertGreater(r['word_error_rate'],0)
        self.assertEqual(r['missing_critical_terms'],['not','9 PM'])
        self.assertEqual(metrics('a  b\n','a b',[])['word_error_rate'],0)
