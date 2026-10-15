import requests
import json
import time

with open('.env', 'r', encoding='utf-8') as f:
    for line in f:
        if line.strip().startswith('OPENROUTER_API_KEY='):
            api_key = line.strip().split('=', 1)[1].strip()

PROMPT_BATCH = """You are a deterministic Master Sommelier sensory extraction engine.
Given a JSON list of wine reviews, extract ALL physical aromas and structure for EACH review.

Output valid JSON matching this schema:
{
  "results": [
    {
      "id": <int>,
      "aromas": [{"name": "canonical singular aroma", "quote": "verbatim substring"}],
      "acid": "low" | "medium" | "high" | "not_mentioned",
      "tannin": "low" | "medium" | "high" | "not_mentioned",
      "body": "light" | "medium" | "full" | "not_mentioned",
      "oak": "present" | "absent" | "not_mentioned"
    }
  ]
}

RULES:
1. 'quote' MUST be an exact character-for-character verbatim substring from that review.
2. Structure rules:
   - Acid: 'crisp/bright/mouthwatering/tart/racy' -> 'high'; 'soft/gentle/flabby' -> 'low'.
   - Tannins: 'grippy/firm/muscular/chalky/drying' -> 'high'; 'silky/supple/smooth' -> 'medium'.
   - Body: 'rich/opulent/dense/viscous/heavy' -> 'full'; 'lean/delicate/light' -> 'light'.
   - Oak: 'new French oak/barrel/toast/cedar/vanilla' -> 'present'; 'unoaked/stainless' -> 'absent'.
   - If not indicated, output 'not_mentioned'. DO NOT GUESS.
3. Completely ignore drinking windows, scores, and food pairings."""

headers = {
    'Authorization': f'Bearer {api_key}',
    'Content-Type': 'application/json',
    'HTTP-Referer': 'http://localhost:5173',
    'X-Title': 'Batching Test'
}

with open('data_pipeline/cache/sample_1000_reviews.json', 'r', encoding='utf-8') as f:
    sample_batch = json.load(f)[:5]

user_content = [{'id': item['wine_id'], 'review': item['raw_review']} for item in sample_batch]

payload = {
    'model': 'google/gemini-2.5-flash-lite',
    'messages': [
        {'role': 'system', 'content': PROMPT_BATCH},
        {'role': 'user', 'content': json.dumps(user_content)}
    ],
    'temperature': 0.0,
    'max_tokens': 2048,
    'response_format': {'type': 'json_object'}
}

t0 = time.time()
r = requests.post('https://openrouter.ai/api/v1/chat/completions', headers=headers, json=payload, timeout=30).json()
lat = time.time() - t0

usage = r.get('usage', {})
content = json.loads(r['choices'][0]['message']['content'])
print(f"Batch of 5 wines completed in {lat:.2f}s ({lat/5:.2f}s/wine)!")
print(f"Prompt tokens: {usage.get('prompt_tokens')}, Completion tokens: {usage.get('completion_tokens')}")
print(f"Tokens per wine: {usage.get('prompt_tokens')/5:.1f} in / {usage.get('completion_tokens')/5:.1f} out")
print(f"Extracted results count: {len(content.get('results', []))}")
for res in content.get('results', []):
    print(f"  Wine {res.get('id')}: {len(res.get('aromas', []))} aromas, Acid={res.get('acid')}, Tannin={res.get('tannin')}, Body={res.get('body')}, Oak={res.get('oak')}")
