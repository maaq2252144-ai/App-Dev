import httpx

client = httpx.Client(base_url='http://127.0.0.1:8002', timeout=20)
case = client.post('/api/workspace/cases', json={'name':'Demo: two accounts, one event','number':'FICTIONAL DEMO','court':'For product demonstration only'}).json()['id']
docs = [
    ('01_Witness_statement.txt', 'FICTIONAL DEMONSTRATION DOCUMENT\nWitness: Nilo Abad\nOn 12 October 2026, I saw Ben Tan loading boxes at the warehouse at 9:00 PM. I was standing at the warehouse entrance and saw him clearly.'),
    ('02_Alibi_statement.txt', 'FICTIONAL DEMONSTRATION DOCUMENT\nWitness: Maria Tan\nOn 12 October 2026, Ben Tan was at the house with me at 9:00 PM. We were having dinner together. He did not leave the house that evening.'),
    ('03_Receipt.txt', 'FICTIONAL DEMONSTRATION DOCUMENT\nReceipt for office paper purchased on 10 October 2026. Total amount: 250 pesos.'),
]
for name, text in docs:
    response = client.post(f'/api/workspace/cases/{case}/evidence',files={'file':(name,text.encode())})
    response.raise_for_status()
print({'case_id':case, 'health':client.get('/api/health').json()['ollama']})
