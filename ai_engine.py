"""
ai_engine.py - محرك الذكاء الاصطناعي لـ EyeVoice
يعتمد على Gemini API للتكملة التلقائية الذكية والردود
"""
import os
import re
import time
import requests
import threading

class GeminiEngine:
    """محرك Gemini AI للتكملة التلقائية الذكية والردود على الرسائل"""

    MODELS = [
        "gemini-2.0-flash-lite",
        "gemini-2.0-flash",
        "gemini-1.5-flash",
    ]

    def __init__(self, api_key=None):
        # الأولوية للمفتاح الممرر، ثم لمتغير البيئة، ثم فارغ
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.base_url = "https://generativelanguage.googleapis.com/v1beta/models"
        self.cache = {}
        self.cache_ttl = 60
        self.max_cache = 100
        self.enabled = bool(self.api_key and self.api_key.strip())
        self._lock = threading.Lock()
        self._current_model_idx = 0
        self._quota_wait_until = 0

    def _call_gemini(self, prompt, max_tokens=150):
        if not self.enabled or time.time() < self._quota_wait_until:
            return None

        for attempt in range(len(self.MODELS)):
            model_idx = (self._current_model_idx + attempt) % len(self.MODELS)
            model_name = self.MODELS[model_idx]
            try:
                url = f"{self.base_url}/{model_name}:generateContent?key={self.api_key}"
                payload = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "maxOutputTokens": max_tokens,
                        "temperature": 0.7,
                    },
                }
                response = requests.post(url, json=payload, timeout=10)

                if response.status_code == 200:
                    data = response.json()
                    parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    if parts:
                        self._current_model_idx = model_idx
                        return parts[0].get("text", "")
                elif response.status_code == 429:
                    continue
            except Exception:
                continue

        self._quota_wait_until = time.time() + 30
        return None

    
    
    def _get_cached(self, key):
        with self._lock:
            if key in self.cache:
                entry = self.cache[key]
                if time.time() - entry["time"] < self.cache_ttl:
                    return entry["data"]
                del self.cache[key]
        return None

    def _set_cache(self, key, data):
        with self._lock:
            if len(self.cache) >= self.max_cache:
                oldest = min(self.cache, key=lambda k: self.cache[k]["time"])
                del self.cache[oldest]
            self.cache[key] = {"data": data, "time": time.time()}

    @staticmethod
    def _clean_lines(raw_text):
        lines = [ln.strip() for ln in raw_text.strip().split("\n") if ln.strip()]
        clean = []
        for ln in lines:
            ln = re.sub(r"^[\d]+[.\-\)]\s*", "", ln)
            ln = re.sub(r"^\*+\s*", "", ln)
            ln = re.sub(r"^[-–•]\s*", "", ln)
            ln = ln.strip('"').strip("'").strip()
            if ln: clean.append(ln)
        return clean

    def get_smart_predictions(self, current_text, lang, patient_name="", room=""):
        if not self.enabled or not current_text.strip(): return None
        
        cache_key = f"pred_{current_text}_{lang}"
        cached = self._get_cached(cache_key)
        if cached: return cached

        prompt = (
            f'أنت مساعد طبي ذكي. المريض "{patient_name}" في الغرفة {room} يكتب بعينيه.\n'
            f'النص الحالي: "{current_text}". أكمل بـ 3 اقتراحات طبية قصيرة.\n'
            f'أجب بـ 3 سطور فقط بدون ترقيم وبدون شرح.' if lang == "ar" else
            f'You are a smart medical assistant. Patient "{patient_name}" in room {room} is typing using eye tracking.\n'
            f'Text so far: "{current_text}". Complete with 3 short medical suggestions.\n'
            f'Reply with ONLY 3 lines, no numbering, no explanation:'
        )

        result = self._call_gemini(prompt)
        if result:
            predictions = self._clean_lines(result)[:3]
            while len(predictions) < 3: predictions.append("...")
            self._set_cache(cache_key, predictions)
            return predictions
        return None

    def generate_smart_replies(self, incoming_message, sender_name, lang, patient_name=""):
        if not self.enabled: return None
        
        cache_key = f"reply_{incoming_message}_{lang}"
        cached = self._get_cached(cache_key)
        if cached: return cached

        prompt = (
            f'المريض "{patient_name}" تلقى رسالة من {sender_name}: "{incoming_message}".\n'
            f'اقترح 3 ردود قصيرة جداً (3-6 كلمات) ومناسبة لمريض في مستشفى. بدون ترقيم.' if lang == "ar" else
            f'Patient "{patient_name}" received from {sender_name}: "{incoming_message}".\n'
            f'Suggest 3 very short medical-appropriate replies (3-6 words). No numbering.'
        )

        result = self._call_gemini(prompt)
        if result:
            replies = self._clean_lines(result)[:3]
            while len(replies) < 3: replies.append("شكراً" if lang == "ar" else "Thank you")
            self._set_cache(cache_key, replies)
            return replies
            
        return ["شكراً", "الحمد لله", "أحتاج مساعدة"] if lang == "ar" else ["Thank you", "I am fine", "Need help"]