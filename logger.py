import os
from datetime import datetime
import re

LOG_FILE = "EyeVoice_Log.txt"

last_event_was_important = False
pending_send = None
pending_emergency = False

def write_log(message):
    global last_event_was_important, pending_send, pending_emergency
    try:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        ignore_list = [
            "pyttsx3", "gTTS", "SAPI", "win32com", "بدء مراقبة", "تهيئة",
            "offset", "play sound", "PowerShell", "Media Player", "Green API",
            "chatId", "receiptId", "status=", "ok=", "تم النطق عبر", "استجابة",
            "إرسال واتساب | chatId", "إرسال تليجرام | chat_id", "حذف الإشعار",
            "receiveNotification"
        ]
        for word in ignore_list:
            if word in message:
                return
        
        msg = message
        
        if "📤 بدء إرسال عبر" in message and "النص:" in message:
            pending_send = message
            return
        
        if pending_send and ("✅ نجاح إرسال" in message or "تم الإرسال بنجاح" in message):
            start = pending_send
            if "whatsapp" in start:
                platform = "واتساب"
            elif "telegram" in start:
                platform = "تليجرام"
            else:
                platform = "مراسلة"
            
            match = re.search(r"إلى:\s*([^\|]+)", start)
            recipient = match.group(1).strip() if match else "جهة اتصال"
            text_match = re.search(r"النص:\s*(.+?)(?:\.\.\.)?$", start)
            content = text_match.group(1).strip() if text_match else ""
            try:
                from __main__ import selected_patient
                sender_name = selected_patient['name'] if selected_patient else "المريض"
            except:
                sender_name = "المريض"
            msg = f"تم إرسال رسالة \"{content}\" عبر {platform} من {sender_name} إلى {recipient}"
            pending_send = None
        
        elif "🚨🚨🚨 تنبيه عاجل" in message:
            pending_emergency = True
            return
        
        elif pending_emergency and "✅ نجاح إرسال تنبيه عاجل عبر تليجرام" in message:
            msg = "تم إرسال تنبيه عاجل (تليجرام) إلى: الطبيب والممرض"
            pending_emergency = False
        
        elif "🔊 بدء النطق:" in message:
            text_part = message.split("🔊 بدء النطق:")[-1].split("...")[0].strip()
            msg = f"تم النطق: \"{text_part}\""
        
        elif "📨 رسالة تليجرام واردة من" in message:
            match = re.search(r"من\s*(.+?):\s*(.+)$", message)
            if match:
                sender = match.group(1).strip()
                text = match.group(2).strip()
                msg = f"رسالة واردة (تليجرام) من {sender}: \"{text}\""
            else:
                msg = message.replace("📨 رسالة تليجرام واردة من", "📨 واردة (تليجرام) من")
        elif "📨 واتساب وارد من" in message:
            match = re.search(r"من\s*(.+?)\s*\([^)]+\):\s*(.+)$", message)
            if match:
                sender = match.group(1).strip()
                text = match.group(2).strip()
                msg = f"رسالة واردة (واتساب) من {sender}: \"{text}\""
            else:
                msg = message.replace("📨 واتساب وارد من", "📨 واردة (واتساب) من")
        
        elif "بدء تشغيل البرنامج" in message:
            msg = "🚀 بدء تشغيل البرنامج"
        elif "إغلاق البرنامج" in message:
            msg = "🛑 إغلاق البرنامج"
        else:
            pass
    
        is_important = any(x in msg for x in ["🚀", "🛑", "تم إرسال رسالة", "تم إرسال تنبيه عاجل", "تم النطق", "رسالة واردة"])
        
        if is_important:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                if last_event_was_important:
                    f.write("\n")
                f.write(f"[{timestamp}] {msg}\n")
                last_event_was_important = True
        
    except Exception as e:
        pass

def write_log_separator():
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write("="*80 + "\n")
    except:
        pass
