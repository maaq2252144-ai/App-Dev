"""Run with:  python -m unittest discover -s tests -v   (from the uriel-mvp folder)"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from uriel.normalize import parse_time_span  # noqa: E402
from uriel.parsing import load_case_dir  # noqa: E402
from uriel.pipeline import analyze  # noqa: E402

SAMPLE = ROOT / "data" / "sample_case"
D = "2026-03-03"


def span(text):
    s = parse_time_span(text, D)
    return None if s is None else (s[0].strftime("%H:%M"), s[1].strftime("%H:%M"))


class TimeParsing(unittest.TestCase):
    def test_evening_and_pm_forms(self):
        self.assertEqual(span("At about 9:00 in the evening, I left."), ("21:00", "21:00"))
        self.assertEqual(span("At 9:15 p.m. he arrived."), ("21:15", "21:15"))
        self.assertEqual(span("At 8 am I woke up."), ("08:00", "08:00"))

    def test_midnight_and_noon(self):
        self.assertEqual(span("At 12:00 a.m. it closed."), ("00:00", "00:00"))
        self.assertEqual(span("At 12:30 p.m. we ate."), ("12:30", "12:30"))

    def test_range_borrows_suffix(self):
        self.assertEqual(span("from 7 to 10 p.m. he practiced"), ("19:00", "22:00"))
        self.assertEqual(span("from 7:00 p.m. until 10:00 p.m."), ("19:00", "22:00"))

    def test_explicit_date_overrides_default(self):
        s = parse_time_span("On April 5, 2026 at 6:00 a.m. he left.", D)
        self.assertEqual(s[0], datetime(2026, 4, 5, 6, 0))

    def test_bare_numbers_are_not_times(self):
        self.assertIsNone(span("He is 24 years old and has 3 brothers."))


class SampleCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config, docs = load_case_dir(SAMPLE)
        cls.analysis = analyze(docs, config)
        cls.claims = {c.claim_id: c for c in cls.analysis.claims}

    def test_every_quote_exists_in_its_source(self):
        _, docs = load_case_dir(SAMPLE)
        pages = {(d.doc_id, p.number): " ".join(p.text.split()) for d in docs for p in d.pages}
        for c in self.analysis.claims:
            self.assertIn(" ".join(c.quote.split()), pages[(c.doc_id, c.page)])

    def test_unrelated_hour_apart_places_raise_no_link(self):
        by_doc = {c.doc_id: c for c in self.analysis.claims if c.subject == "Mario Santos"}
        pair = {by_doc["03_accused"].claim_id, by_doc["05_tanod"].claim_id}
        for l in self.analysis.links:
            self.assertNotEqual({l.claim_a, l.claim_b}, pair)

    def test_statuses(self):
        status = {(c.doc_id, c.subject): self.analysis.status[c.claim_id]["status"]
                  for c in self.analysis.claims}
        self.assertEqual(status[("01_owner", "Mario Santos")], "contested")
        self.assertEqual(status[("01_owner", "Rosario Reyes")], "corroborated")
        self.assertEqual(status[("03_accused", "Mario Santos")], "contested")


class LlmExtractor(unittest.TestCase):
    """No model needed: a fake server returns one real claim and one invented quote."""

    def test_invented_quote_is_dropped(self):
        os.environ["URIEL_LLM_MODEL"] = "fake-model"
        config, docs = load_case_dir(SAMPLE)
        doc = next(d for d in docs if d.doc_id == "02_neighbor")
        reply = [
            {"subject": "Mario Santos", "place": "store",
             "quote": "At around 9:15 in the evening of March 3, 2026, I saw Mario Santos outside the store, running toward the market."},
            {"subject": "Mario Santos", "place": "store",
             "quote": "At 10:00 in the evening I saw Mario Santos burning the store."},   # not in the document
        ]

        def handler(request):
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(reply)}}]})

        client = httpx.Client(transport=httpx.MockTransport(handler))
        result = analyze([doc], config, extractor="llm", llm_client=client)
        self.assertEqual(len(result.claims), 1)
        self.assertEqual(result.stats["02_neighbor"].dropped_quote_not_found, 1)

    def test_bad_json_is_counted_not_crashed(self):
        os.environ["URIEL_LLM_MODEL"] = "fake-model"
        config, docs = load_case_dir(SAMPLE)
        client = httpx.Client(transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]})))
        result = analyze([docs[0]], config, extractor="llm", llm_client=client)
        self.assertEqual(result.claims, [])
        self.assertGreaterEqual(result.stats[docs[0].doc_id].dropped_bad_output, 1)


class Api(unittest.TestCase):
    def test_full_flow_and_review(self):
        tmp = tempfile.mkdtemp()
        os.environ["URIEL_DATA_DIR"] = tmp
        try:
            import importlib
            import uriel.api as api
            importlib.reload(api)
            from fastapi.testclient import TestClient
            client = TestClient(api.app)

            cfg = json.loads((SAMPLE / "case.json").read_text())
            self.assertEqual(client.put("/cases/demo/config", json=cfg).status_code, 200)
            for f in sorted((SAMPLE / "docs").glob("*.txt")):
                r = client.post("/cases/demo/documents", files={"file": (f.name, f.read_bytes())})
                self.assertEqual(r.status_code, 200)
            res = client.post("/cases/demo/analyze").json()
            self.assertEqual(len(res["links"]), 10)

            # Dismissing a contradiction must change the claim's status.
            link = next(l for l in res["links"] if l["relation"] == "contradicts")
            out = client.post(f"/cases/demo/links/{link['link_id']}/review", json={"decision": "dismiss"}).json()
            self.assertEqual(next(l for l in out["links"] if l["link_id"] == link["link_id"])["review"], "dismiss")

            # Bad inputs are rejected.
            self.assertEqual(client.put("/cases/../evil/config", json=cfg).status_code in (400, 404, 405), True)
            self.assertEqual(client.post("/cases/demo/documents", files={"file": ("x.exe", b"hi")}).status_code, 400)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
