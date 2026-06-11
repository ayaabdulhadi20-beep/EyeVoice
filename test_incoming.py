import sys
sys.stdout.reconfigure(encoding='utf-8')
import requests

GREEN_API_URL = "https://7107.api.greenapi.com"
GREEN_API_INSTANCE = "7107645564"
GREEN_API_TOKEN = "bdca62cf8c444648af4b60e6d8885f05b31ac1e8d7f14790b8"

print("تنظيف جميع الإشعارات العالقة...")
count = 0
while True:
    url = f"{GREEN_API_URL}/waInstance{GREEN_API_INSTANCE}/receiveNotification/{GREEN_API_TOKEN}"
    r = requests.get(url, timeout=20)
    data = r.json()
    if not data:
        break
    count += 1
    rid = data.get("receiptId")
    t = data.get("body", {}).get("typeWebhook", "")
    print(f"  #{rid} type={t}")
    del_url = f"{GREEN_API_URL}/waInstance{GREEN_API_INSTANCE}/deleteNotification/{GREEN_API_TOKEN}/{rid}"
    requests.delete(del_url, timeout=5)

print(f"\n✅ تم تنظيف {count} إشعار عالق")
print("الآن أرسلي رسالة جديدة من رقم الممرض/الطبيب/المرافق وشغلي التطبيق")
