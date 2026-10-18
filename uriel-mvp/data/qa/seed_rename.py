import httpx

client = httpx.Client(base_url="http://127.0.0.1:8001")
case = client.post("/api/workspace/cases", json={"name": "Sample evidence review", "number": "QA-2026", "court": "Demo workspace"}).json()["id"]
response = client.post(f"/api/workspace/cases/{case}/evidence", files={"file": ("sample.txt", b"Fictional evidence for rename verification.")})
print("QA evidence:", response.status_code)
main = httpx.get("http://192.168.68.107:8000/api/workspace").json()
print({"active_jobs": [q["id"] for c in main["cases"] for q in c["queue"] if q["status"] in ("queued", "processing")]})
