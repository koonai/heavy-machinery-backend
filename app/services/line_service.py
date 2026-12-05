
import http.client
import json

LINE_CHANNEL_ACCESS_TOKEN = "y45YnaeiDjb91iKSpvTn4iPnR+KS0hZy/n4tvi0Jbr1P6/q0MKW+feY9C/IZGMLQ5wxrx6JRBMlj2ZO+NvJLI8MVQdJern0IYXF167Dho6PEN3V2BAz0xIZ1qu0PwC/xd0OUc7taCNkvzvy3uTpJ4wdB04t89/1O/w1cDnyilFU="

def send_line_push_message(line_user_id: str, message_text: str) -> bool:
    if not line_user_id or not LINE_CHANNEL_ACCESS_TOKEN or LINE_CHANNEL_ACCESS_TOKEN.startswith("ใส่_"):
        print("[LINE Skip] ยังไม่ได้ตั้งค่า Token หรือ Driver ไม่มี LINE ID")
        return False

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LINE_CHANNEL_ACCESS_TOKEN.strip()}",
    }
    payload = json.dumps({
        "to": line_user_id.strip(),
        "messages": [
            {
                "type": "text",
                "text": message_text,
            }
        ],
    })

    try:
        conn = http.client.HTTPSConnection("api.line.me", timeout=10)
        conn.request("POST", "/v2/bot/message/push", body=payload, headers=headers)
        res = conn.getresponse()
        body = res.read().decode("utf-8")
        print("LINE API Status:", res.status)
        print("LINE API Body:", body)
        conn.close()
        return res.status == 200
    except Exception as e:
        print(f"[LINE Error] Exception: {e}")
        return False

