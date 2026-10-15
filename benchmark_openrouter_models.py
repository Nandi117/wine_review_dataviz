import os
import sys
import json
import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
import numpy as np

# Load API key
api_key = ''
with open('.env', 'r', encoding='utf-8') as f:
    for line in f:
        if line.strip().startswith('OPENROUTER_API_KEY='):
            api_key = line.strip().split('=', 1)[1].strip()
            break

if not api_key:
    raise ValueError("OPENROUTER_API_KEY not found in .env")

HEADERS = {
    'Authorization': f'Bearer {api_key}',
    'HTTP-Referer': 'http://localhost:5173',
    'X-Title': 'Wine Sensory Benchmark',
    'Content-Type': 'application/json'
}

SOMMELIER_PROMPT = """You are a deterministic Master Sommelier sensory extraction engine.
Given a raw wine tasting note, extract ALL physical aromas, flavors, oak aging, and structural attributes that are EXPLICITLY STATED in both the nose and palate descriptions.

Output valid JSON matching this exact schema:
{
  "aromas": [{"aroma": "canonical aroma", "evidence_quote": "exact verbatim substring"}],
  "acidity": "low" | "medium" | "high" | "not_mentioned",
  "tannins": "low" | "medium" | "high" | "not_mentioned",
  "body": "light" | "medium" | "full" | "not_mentioned",
  "oak": "present" | "absent" | "not_mentioned"
}

CRITICAL RULES:
1. Every extracted aroma MUST include the exact verbatim 'evidence_quote' from the review.
2. If body, acidity, tannins, or oak are not explicitly described in the text, you MUST output 'not_mentioned'. DO NOT GUESS.
3. Completely IGNORE drinking windows, scores, producer history, and food pairings.
4. Extract ALL mentioned fruits, spices, oak, florals, and herbs. Do not stop at 3."""

def extract_single_review(item, model_name, timeout=30):
    review_text = item.get('raw_review', '')
    if not review_text:
        return {'wine_id': item.get('wine_id'), 'verified_aromas': [], 'palate': {}, 'error': 'Empty review'}
    
    payload = {
        'model': model_name,
        'messages': [
            {'role': 'system', 'content': SOMMELIER_PROMPT},
            {'role': 'user', 'content': f'Review: {review_text}'}
        ],
        'temperature': 0.0,
        'max_tokens': 768,
        'response_format': {'type': 'json_object'}
    }
    
    t0 = time.time()
    try:
        r = requests.post('https://openrouter.ai/api/v1/chat/completions', headers=HEADERS, json=payload, timeout=timeout)
        latency = time.time() - t0
        
        if r.status_code != 200:
            return {'wine_id': item.get('wine_id'), 'error': f"HTTP {r.status_code}: {r.text[:100]}", 'latency': latency}
            
        res_json = r.json()
        usage = res_json.get('usage', {})
        content = res_json['choices'][0]['message']['content']
        
        # Clean markdown wrappers if present
        trimmed = content.strip()
        if trimmed.startswith("```"):
            lines = trimmed.splitlines()
            if lines and lines[0].startswith("```"): lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"): lines = lines[:-1]
            trimmed = "\n".join(lines).strip()
            
        parsed = json.loads(trimmed)
        raw_aromas = parsed.get('aromas', [])
        
        # Deterministic verification gate
        verified_aromas = []
        rejected = 0
        raw_lower = review_text.lower()
        for a in raw_aromas:
            q = a.get('evidence_quote', '').strip().lower()
            term = a.get('aroma', '').strip().lower()
            if q and q in raw_lower:
                verified_aromas.append(a.get('aroma', '').strip())
            else:
                rejected += 1
                
        palate = {
            'acidity': parsed.get('acidity', 'not_mentioned'),
            'tannins': parsed.get('tannins', 'not_mentioned'),
            'body': parsed.get('body', 'not_mentioned'),
            'oak': parsed.get('oak', 'not_mentioned')
        }
        
        return {
            'wine_id': item.get('wine_id'),
            'title': item.get('title'),
            'cluster_id': item.get('cluster_id'),
            'verified_aromas': verified_aromas,
            'extracted_count': len(raw_aromas),
            'verified_count': len(verified_aromas),
            'rejected_count': rejected,
            'palate': palate,
            'prompt_tokens': usage.get('prompt_tokens', 0),
            'completion_tokens': usage.get('completion_tokens', 0),
            'latency': latency
        }
    except Exception as e:
        return {'wine_id': item.get('wine_id'), 'error': str(e), 'latency': time.time() - t0}

def run_benchmark(model_name, dataset, max_workers=20, out_path=None):
    print(f"\n" + "="*70)
    print(f"BENCHMARKING: {model_name} on {len(dataset)} wines (Workers: {max_workers})")
    print("="*70)
    
    start_time = time.time()
    results = []
    errors = 0
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(extract_single_review, item, model_name): item for item in dataset}
        completed = 0
        for f in as_completed(futures):
            res = f.result()
            results.append(res)
            completed += 1
            if res.get('error'):
                errors += 1
            if completed % 100 == 0 or completed == len(dataset):
                elapsed = time.time() - start_time
                rps = completed / elapsed if elapsed > 0 else 0
                print(f"Progress: {completed}/{len(dataset)} ({completed/len(dataset)*100:.1f}%) | Speed: {rps:.1f} wines/sec | Errors: {errors}")
                
    total_time = time.time() - start_time
    valid_results = [r for r in results if not r.get('error')]
    
    aroma_counts = [r['verified_count'] for r in valid_results]
    zero_aromas = sum(1 for c in aroma_counts if c == 0)
    total_prompt_tokens = sum(r.get('prompt_tokens', 0) for r in valid_results)
    total_compl_tokens = sum(r.get('completion_tokens', 0) for r in valid_results)
    
    stats = {
        'model': model_name,
        'total_wines': len(dataset),
        'successful_wines': len(valid_results),
        'errors': errors,
        'total_time_seconds': round(total_time, 2),
        'throughput_wines_per_sec': round(len(dataset) / total_time, 2),
        'avg_aromas_per_wine': round(float(np.mean(aroma_counts)), 2) if aroma_counts else 0,
        'median_aromas': round(float(np.median(aroma_counts)), 1) if aroma_counts else 0,
        'max_aromas': int(np.max(aroma_counts)) if aroma_counts else 0,
        'zero_aroma_wines': zero_aromas,
        'zero_aroma_percentage': round(zero_aromas / len(valid_results) * 100, 2) if valid_results else 0,
        'total_verified_aromas': sum(aroma_counts),
        'total_prompt_tokens': total_prompt_tokens,
        'total_completion_tokens': total_compl_tokens,
    }
    
    if out_path:
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump({'stats': stats, 'results': results}, f, indent=2)
            
    print(f"\n--- Results for {model_name} ---")
    for k, v in stats.items():
        print(f"  {k}: {v}")
        
    return stats

if __name__ == '__main__':
    with open('data_pipeline/cache/sample_1000_reviews.json', 'r', encoding='utf-8') as f:
        wines_1000 = json.load(f)
        
    # We test:
    # 1. Google Gemini 2.5 Flash Lite (Premier budget model)
    # 2. Meta Llama 3.1 8B Instruct (Premier open weights model)
    # 3. Free model test on first 50 wines (to measure free tier behavior)
    
    gemini_stats = run_benchmark('google/gemini-2.5-flash-lite', wines_1000, max_workers=25, out_path='data_pipeline/cache/benchmark_gemini_2_5_flash_lite.json')
    llama_stats = run_benchmark('meta-llama/llama-3.1-8b-instruct', wines_1000, max_workers=20, out_path='data_pipeline/cache/benchmark_llama_3_1_8b.json')
    
    # Free tier test on 50 wines
    free_stats = run_benchmark('google/gemma-4-26b-a4b-it:free', wines_1000[:50], max_workers=2, out_path='data_pipeline/cache/benchmark_gemma_free.json')
