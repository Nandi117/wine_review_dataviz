import requests
import json
import time

schema = {
    "type": "object",
    "properties": {
        "aromas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "aroma": {"type": "string"},
                    "evidence_quote": {"type": "string"}
                },
                "required": ["aroma", "evidence_quote"]
            }
        },
        "acidity": {"type": "string", "enum": ["low", "medium", "high", "not_mentioned"]},
        "tannins": {"type": "string", "enum": ["low", "medium", "high", "not_mentioned"]},
        "body": {"type": "string", "enum": ["light", "medium", "full", "not_mentioned"]},
        "oak": {"type": "string", "enum": ["present", "absent", "not_mentioned"]}
    },
    "required": ["aromas", "acidity", "tannins", "body", "oak"]
}

system_prompt = """You are a deterministic Master Sommelier sensory extraction engine.
Given a raw wine tasting note, extract ONLY physical aromas, flavors, oak aging, and structural attributes that are EXPLICITLY STATED in the text.

CRITICAL RULES:
1. Every extracted aroma MUST include the exact verbatim 'evidence_quote' from the review.
2. If body, acidity, tannins, or oak are not explicitly described in the text, you MUST output 'not_mentioned'. DO NOT GUESS based on the grape variety or wine region.
3. Completely IGNORE drinking windows ("drink from 2022", "ready now"), scores, producer history, and food pairings.
4. If no specific fruits or aromas are described, return an empty aroma list []."""

review = "Aromas of cedar and blackberry lead into a dense, full-bodied palate with firm tannins and vanilla oak."

# Test 1: format = schema
payload1 = {
    "model": "llama3:8b",
    "system": system_prompt,
    "prompt": f"Review: {review}",
    "format": schema,
    "stream": False,
    "options": {"temperature": 0.0}
}
r1 = requests.post("http://127.0.0.1:11434/api/generate", json=payload1, timeout=30)
print("With JSON Schema in format:")
print(r1.json()["response"])
