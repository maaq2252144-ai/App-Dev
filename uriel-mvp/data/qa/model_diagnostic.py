import httpx
response=httpx.post('http://localhost:11434/api/chat',json={'model':'qwen2.5:7b','stream':False,'format':'json','messages':[{'role':'user','content':'Return JSON with key answer: What is 2 plus 2?'}]},timeout=120)
print(response.json())
