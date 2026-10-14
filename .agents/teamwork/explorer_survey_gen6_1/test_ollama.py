import requests
import json
import time

system_prompt = """You are a deterministic Master Sommelier sensory extraction engine.
Given a raw wine tasting note, extract ONLY physical aromas, flavors, oak aging, and structural attributes that are EXPLICITLY STATED in the text.
Output valid JSON matching:
{
  "aromas": [{"aroma": "canonical aroma", "evidence_quote": "exact verbatim substring"}],
  "acidity": "low" | "medium" | "high" | "not_mentioned",
  "tannins": "low" | "medium" | "high" | "not_mentioned",
  "body": "light" | "medium" | "full" | "not_mentioned",
  "oak": "present" | "absent" | "not_mentioned"
}

CRITICAL RULES:
1. Every extracted aroma MUST include the exact verbatim 'evidence_quote' from the review.
2. If body, acidity, tannins, or oak are not explicitly described in the text, you MUST output 'not_mentioned'. DO NOT GUESS based on the grape variety or wine region.
3. Completely IGNORE drinking windows, scores, producer history, and food pairings.
4. If no specific fruits or aromas are described, return an empty aroma list []."""

review = "Crisp green apple and Meyer lemon aromas give way to bright, mouthwatering acidity and a clean mineral finish. Unoaked with medium body."

payload = {
    "model": "llama3:8b",
    "system": system_prompt,
    "prompt": f"Review: {review}",
    "format": "json",
    "stream": False,
    "options": {"temperature": 0.0}
}

t0 = time.time()
r = requests.post("http://127.0.0.1:11434/api/generate", json=payload, timeout=30)
t1 = time.time()

print(f"Status: {r.status_code}, Latency: {(t1-t0):.2f}s")
resp_json = r.json()
print("Raw JSON output:")
print(resp_json.get("response"))

data = json.loads(resp_json.get("response"))
review_lower = review.lower()
print("\nVerifications:")
for item in data.get("aromas", []):
    quote = item.get("evidence_quote", "").lower().strip()
    match = quote in review_lower
    print(f"  Aroma: {item.get('aroma')} | Quote: '{quote}' | Verbatim in text: {match}")

print("Structure:", {k: data[k] for k in ["acidity", "tannins", "body", "oak"] if k in data})
