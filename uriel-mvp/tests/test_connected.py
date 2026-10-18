"""End to end over real HTTP: upload -> OCR -> (fake) Ollama -> results."""
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from fastapi.testclient import TestClient

from uriel import settings

ROOT = Path(__file__).resolve().parent.parent


class FakeOllama(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send({"models": [{"name": settings.OLLAMA_MODEL}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        system = body["messages"][0]["content"]
        if "list the factual claims" in system:
            out = {"facts": [
                {"quote": "loading boxes at the warehouse", "who": "Ben Tan", "where": "warehouse",
                 "when": "nine in the evening", "confidence": "high"},
                {"quote": "this sentence is invented", "who": "x", "where": "", "when": "", "confidence": "high"},
                {"quote": "DECLARANT: Nilo Abad", "who": "", "where": "", "when": "", "confidence": "low"},
            ]}
        else:
            out = {"links": [
                {"a_quote": "loading boxes at the warehouse", "b_quote": "was at the house with me",
                 "relation": "contradicts", "confidence": "high", "explanation": "different places"},
                {"a_quote": "made up", "b_quote": "was at the house with me", "relation": "supports", "explanation": ""},
            ]}
        self._send({"message": {"content": json.dumps(out)}})


class ConnectedStack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.tmp = tempfile.TemporaryDirectory()
        settings.OLLAMA_URL = f"http://127.0.0.1:{cls.server.server_port}"
        settings.DATA_DIR = Path(cls.tmp.name)
        settings.DB_PATH = settings.DATA_DIR / "t.db"
        from uriel.api import app
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.tmp.cleanup()

    def upload(self, rel):
        p = ROOT / rel
        r = self.client.post("/api/documents", files={"file": (p.name, p.read_bytes())})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_health(self):
        h = self.client.get("/api/health").json()
        self.assertTrue(h["ollama"]["ok"])
        self.assertTrue(h["ocr"]["ok"])

    def test_scanned_pdf_and_image_are_ocrd(self):
        for rel in ("data/sample_scans/03_driver_scan.pdf", "data/sample_scans/03_driver.png"):
            up = self.upload(rel)
            self.assertEqual(up["ocr_pages"], 1)
            doc = self.client.get(f"/api/documents/{up['id']}").json()
            self.assertIn("warehouse", doc["pages"][0]["text"])

    def test_text_file_needs_no_ocr(self):
        self.assertEqual(self.upload("data/hard_case/docs/01_guard.txt")["ocr_pages"], 0)

    def test_extract_drops_invented_quotes_and_flags(self):
        d = self.upload("data/sample_scans/03_driver_scan.pdf")["id"]
        out = self.client.post(f"/api/extract/{d}").json()
        self.assertEqual(out["dropped_unverified"], 1)
        self.assertEqual(len(out["facts"]), 2)
        flags = {f["quote"]: f["flags"] for f in out["facts"]}
        self.assertIn("read_by_ocr", flags["loading boxes at the warehouse"])
        self.assertIn("unsure", flags["DECLARANT: Nilo Abad"])

    def test_corroborate_two_files(self):
        a = self.upload("data/sample_scans/03_driver_scan.pdf")["id"]
        b = self.upload("data/sample_scans/02_wife.png")["id"]
        out = self.client.post("/api/corroborate", json={"doc_a": a, "doc_b": b}).json()
        self.assertEqual(len(out["links"]), 1)
        self.assertEqual(out["links"][0]["relation"], "contradicts")
        self.assertEqual(out["dropped_unverified"], 1)

    def test_bad_requests(self):
        self.assertEqual(self.client.post("/api/corroborate", json={"doc_a": 1, "doc_b": 1}).status_code, 400)
        self.assertEqual(self.client.post("/api/extract/9999").status_code, 404)
        r = self.client.post("/api/documents", files={"file": ("x.exe", b"hi")})
        self.assertEqual(r.status_code, 400)

    def test_screens_are_served(self):
        self.assertEqual(self.client.get("/").status_code, 200)


if __name__ == "__main__":
    unittest.main()
