import os
import json
import time
import requests
from bs4 import BeautifulSoup

# وەرگرتنی زانیارییە نهێنییەکان لە GitHub Secrets
BOT_TOKEN = os.environ.get("BOT_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

# لیستی کەناڵەکان (وەک ئەوەی لە لۆگەکەی تۆدا هەبوو)
CHANNELS = [
    "frontlinek",
    "aidoco",
    "outeco",
    "knight_11",
    "notcoin_kurdish",
    "watcherguru"
]

HISTORY_FILE = "sent_news.json"

def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_history(history):
    # تەنها دوایین 500 پەیام هەڵدەگرێت بۆ ئەوەی فایلەکە زۆر گەورە نەبێت
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history[-500:], f, ensure_ascii=False, indent=2)

def send_telegram_message(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("Error: BOT_TOKEN or CHAT_ID is missing in GitHub Secrets!")
        return False
        
    url = f"https://telegram.org{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    try:
        response = requests.post(url, json=payload, timeout=15)
        if response.status_code == 200:
            return True
        else:
            print(f"Telegram API Error: {response.text}")
            return False
    except Exception as e:
        print(f"Failed to send message: {e}")
        return False

def scrape_channel(channel, sent_history):
    # لێرەدا سلاشەکان (/) بە دروستی دانراون بۆ خوێندنەوەی پێشبینیی کەناڵەکە
    url = f"https://t.me{channel}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "html.parser")
        messages = soup.find_all("div", class_="tgme_widget_message")
        
        # پشکنینی دوایین 3 پۆستی کەناڵەکە
        for msg in messages[-3:]:
            post_id = msg.get("data-post")
            if not post_id or post_id in sent_history:
                continue
                
            text_div = msg.find("div", class_="tgme_widget_message_text")
            if text_div:
                # پاراستنی دێڕە نوێیەکان لە ناو پەیامەکەدا
                for br in text_div.find_all("br"):
                    br.replace_with("\n")
                message_text = text_div.get_text().strip()
                
                if message_text:
                    final_message = f"📢 <b>سەرچاوە: @{channel}</b>\n\n{message_text}\n\n🔗 https://t.me{post_id}"
                    
                    if send_telegram_message(final_message):
                        print(f"Sent successfully: {post_id}")
                        sent_history.append(post_id)
                        time.sleep(2)  # وەستانێکی کورت بۆ ئەوەی تێلیگرام بلۆکی نەکات
                        
    except Exception as e:
        print(f"Error {channel}: {e}")

def main():
    sent_history = load_history()
    for channel in CHANNELS:
        scrape_channel(channel, sent_history)
    save_history(sent_history)

if __name__ == "__main__":
    main()
