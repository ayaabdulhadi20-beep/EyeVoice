from config import app_config

try:
    from ai_engine import GeminiEngine
    
    # نقوم بجلب المفتاح من ملف app_config الخارجي
    _api_key = app_config.get("gemini_api_key", "")
    
    if _api_key and _api_key != "YOUR_API_KEY_HERE":
        ai_engine = GeminiEngine(api_key=_api_key)
        if ai_engine.enabled:
            print("✅ محرك الذكاء الاصطناعي (Gemini) جاهز")
        else:
            print("⚠️ محرك الذكاء الاصطناعي معطل")
    else:
        print("⚠️ مفتاح Gemini API غير موجود في ملف الإعدادات - يرجى إضافته للعمل")
        ai_engine = None

except Exception as _e:
    ai_engine = None
    print(f"⚠️ تعذر تحميل محرك AI: {_e}")



prediction_dict_ar = {
    "ا": ["السلام عليكم", "الحمد لله", "أريد"],
    "أ": ["أنا تعبان", "أحتاج مساعدة", "أريد ماء"],
    # ... بقية العناصر
}



def get_predictions(current_text, lang):
    words = current_text.strip().split(" ")
    last_word = words[-1] if words else ""
    if not last_word: return ["...", "...", "..."]
    dct = prediction_dict_ar if lang == "ar" else prediction_dict_en
    
    if last_word in dct:
        preds = dct[last_word]
    else:
        # البحث عن الكلمات التي تبدأ بالحرف المدخل
        matches = [k for k in dct.keys() if k.startswith(last_word)]
        preds = dct[matches[0]] if matches else []
        
    while len(preds) < 3: preds.append("...")
    return preds[:3]