"""Quick test for Gemini API connection"""
import sys
import os
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, ".")
from ai_engine import GeminiEngine

API_KEY = "AQ.Ab8RN6KCNEiuZ0-D4kyOD9R4gdlVCZ5y4033ERD3cbKejh5mBA"
engine = GeminiEngine(api_key=API_KEY)

print("=" * 50)
print(f"AI Engine enabled: {engine.enabled}")
print("=" * 50)

# Test 1: Smart predictions
print("\n--- Test: Smart Predictions ---")
result = engine.get_smart_predictions("\u0623\u0646\u0627", "ar", "\u0623\u062d\u0645\u062f", "201")
if result:
    print("SUCCESS! Predictions:")
    for i, p in enumerate(result):
        print(f"  {i+1}. {p}")
else:
    print("FAILED - No predictions returned (API key may be invalid or quota exceeded)")

# Test 2: Smart replies
print("\n--- Test: Smart Replies ---")
replies = engine.generate_smart_replies("\u0643\u064a\u0641 \u062d\u0627\u0644\u0643 \u0627\u0644\u064a\u0648\u0645\u061f", "\u0627\u0644\u0637\u0628\u064a\u0628", "ar", "\u0623\u062d\u0645\u062f")
if replies:
    print("SUCCESS! Smart replies:")
    for i, r in enumerate(replies):
        print(f"  {i+1}. {r}")
else:
    print("FAILED - No replies returned")

print("\n" + "=" * 50)
print("Test complete")
