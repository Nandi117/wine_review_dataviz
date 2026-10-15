import requests
import json
import time

with open('.env', 'r', encoding='utf-8') as f:
    for line in f:
        if line.strip().startswith('OPENROUTER_API_KEY='):
            api_key = line.strip().split('=', 1)[1].strip()

PROMPT_IMPROVED = """You are a deterministic Master Sommelier sensory extraction engine.
Given a raw wine tasting note, extract ALL physical aromas, flavors, oak aging, and structural attributes EXPLICITLY STATED in the nose and palate descriptions.

Output valid JSON matching this schema:
{
  "aromas": [{"name": "canonical singular aroma", "quote": "verbatim substring"}],
  "acid": "low" | "medium" | "high" | "not_mentioned",
  "tannin": "low" | "medium" | "high" | "not_mentioned",
  "body": "light" | "medium" | "full" | "not_mentioned",
  "oak": "present" | "absent" | "not_mentioned"
}

RULES:
1. 'quote' MUST be an exact verbatim character substring from the review text.
2. Structure mapping rules:
   - Acid: 'crisp', 'bright', 'mouthwatering', 'tart', 'racy', 'citrusy' -> 'high'; 'soft', 'gentle', 'flabby' -> 'low'.
   - Tannins: 'grippy', 'firm', 'muscular', 'chalky', 'drying', 'astringent' -> 'high'; 'silky', 'supple', 'smooth', 'velvety' -> 'medium'.
   - Body: 'rich', 'opulent', 'dense', 'viscous', 'heavy', 'full' -> 'full'; 'lean', 'delicate', 'light' -> 'light'.
   - Oak: 'new French oak', 'barrel', 'toast', 'cedar', 'vanilla', 'wood' -> 'present'; 'unoaked', 'stainless' -> 'absent'.
   - If not indicated in text, output 'not_mentioned'. DO NOT GUESS based on grape variety.
3. Completely ignore drinking windows, scores, pairings, and vintage history.
4. Extract ALL mentioned fruits, spices, oak, florals, earth, and herbs."""

headers = {
    'Authorization': f'Bearer {api_key}',
    'Content-Type': 'application/json',
    'HTTP-Referer': 'http://localhost:5173',
    'X-Title': 'Prompt Improvement Test'
}

with open('data_pipeline/cache/sample_1000_reviews.json', 'r', encoding='utf-8') as f:
    sample = json.load(f)[:5]

print("Testing improved prompt on 5 sample reviews...\n")
total_tokens = 0
for item in sample:
    payload = {
        'model': 'google/gemini-2.5-flash-lite',
        'messages': [
            {'role': 'system', 'content': PROMPT_IMPROVED},
            {'role': 'user', 'content': f"Review: {item['raw_review']}"}
        ],
        'temperature': 0.0,
        'max_tokens': 768,
        'response_format': {'type': 'json_object'}
    }
    t0 = time.time()
    r = requests.post('https://openrouter.ai/api/v1/chat/completions', headers=headers, json=payload).json()
    lat = time.time() - t0
    
    content = json.loads(r['choices'][0]['message']['content'])
    usage = r.get('usage', {})
    total_tokens += usage.get('completion_tokens', 0)
    
    print(f"Wine ID: {item['wine_id']} | Latency: {lat:.2f}s | Compl Tokens: {usage.get('completion_tokens')}")
    print(f"Review: {item['raw_review']}")
    print("Extracted Aromas:")
    for a in content.get('aromas', []):
        quote_ok = a.get('quote', '').lower() in item['raw_review'].lower()
        print(f"  - {a.get('name')} (quote: '{a.get('quote')}') -> Verified: {quote_ok}")
    print(f"Structure: Acid={content.get('acid')}, Tannin={content.get('tannin')}, Body={content.get('body')}, Oak={content.get('oak')}")
    print("-" * 70)

print(f"\nAvg completion tokens per wine: {total_tokens / len(sample):.1f}")

# Concurrency test with 50 workers
print("\n" + "="*70)
print("BENCHMARKING CONCURRENCY: 50 workers on 50 reviews...")
print("="*70)

from concurrent.futures import ThreadPoolExecutor, as_completed

with open('data_pipeline/cache/sample_1000_reviews.json', 'r', encoding='utf-8') as f:
    reviews_50 = json.load(f)[:50]

def call_one(item):
    text = item.get('raw_review', '')
    payload = {
        'model': 'google/gemini-2.5-flash-lite',
        'messages': [
            {'role': 'system', 'content': PROMPT_IMPROVED},
            {'role': 'user', 'content': 'Review: ' + text}
        ],
        'temperature': 0.0,
        'max_tokens': 768,
        'response_format': {'type': 'json_object'}
    }
    t0 = time.time()
    try:
        r = requests.post('https://openrouter.ai/api/v1/chat/completions', headers=headers, json=payload, timeout=30)
        lat = time.time() - t0
        if r.status_code == 200:
            return {'status': 200, 'lat': lat}
        else:
            return {'status': r.status_code, 'err': r.text[:80], 'lat': lat}
    except Exception as e:
        return {'status': 500, 'err': str(e), 'lat': time.time() - t0}

t_start = time.time()
with ThreadPoolExecutor(max_workers=50) as ex:
    futs = [ex.submit(call_one, item) for item in reviews_50]
    results = [f.result() for f in as_completed(futs)]
t_total = time.time() - t_start

success = sum(1 for r in results if r['status'] == 200)
errs = sum(1 for r in results if r['status'] != 200)
avg_lat = sum(r['lat'] for r in results) / len(results)

print(f"Results with 50 workers:")
print(f"  Total time: {t_total:.2f} seconds")
print(f"  Throughput: {len(reviews_50) / t_total:.2f} wines/second")
print(f"  Success: {success}/50 (Errors: {errs})")
print(f"  Average request latency: {avg_lat:.2f}s")

