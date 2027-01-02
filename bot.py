import os
import json
import time
import requests
from bs4 import BeautifulSoup
from deep_translator import GoogleTranslator

BOT_TOKEN = os.environ.get("BOT_TOKEN")
CHANNEL_ID = os.environ.get("CHANNEL_ID")

CHANNELS = [
    "frontlinek",
    "aidoco",
    "outeco",
    "knight_11",
    "notcoin_kurdish",
    "watcherguru"
]

HISTORY_FILE = "sent_news.json"
SLASH = chr(47)

def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_history(history):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history[-500:], f, ensure_ascii=False, indent=2)

def translate_to_kurdish(text):
    kurdish_chars = set("پچژڤگڵڕێۆە")
    if any(char in kurdish_chars for char in text):
        return text
        
    try:
        translated = GoogleTranslator(source='auto', target='ckb').translate(text)
        return translated if translated else text
    except Exception as e:
        print(f"Translation error: {e}")
        return text

def send_telegram_message(text):
    if not BOT_TOKEN or not CHANNEL_ID:
        print("Error: BOT_TOKEN or CHANNEL_ID is missing!")
        return False
        
    api_url = "https:" + SLASH + SLASH + "api.telegram.org" + SLASH + "bot" + str(BOT_TOKEN) + SLASH + "sendMessage"
    payload = {
        "chat_id": CHANNEL_ID,
        "text": text,
        "disable_web_page_preview": True
    }
    try:
        response = requests.post(api_url, json=payload, timeout=15)
        if response.status_code == 200:
            return True
        else:
            print(f"Telegram API Error: {response.text}")
            return False
    except Exception as e:
        print(f"Failed to send message: {e}")
        return False

def scrape_channel(channel, sent_history):
    url = "https:" + SLASH + SLASH + "t.me" + SLASH + "s" + SLASH + channel
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "html.parser")
        messages = soup.find_all("div", class_="tgme_widget_message")
        
        for msg in messages[-3:]:
            post_id = msg.get("data-post")
            if not post_id or post_id in sent_history:
                continue
                
            text_div = msg.find("div", class_="tgme_widget_message_text")
            if text_div:
                for br in text_div.find_all("br"):
                    br.replace_with("\n")
                message_text = text_div.get_text().strip()
                
                if message_text:
                    clean_kurdish_text = translate_to_kurdish(message_text)
                    final_message = f"🔴 {clean_kurdish_text}"
                    
                    if send_telegram_message(final_message):
                        print(f"Sent successfully: {post_id}")
                        sent_history.append(post_id)
                        time.sleep(2)
                        
    except Exception as e:
        print(f"Error {channel}: {e}")

def main():
    sent_history = load_history()
    for channel in CHANNELS:
        scrape_channel(channel, sent_history)
    save_history(sent_history)

if __name__ == "__main__":
    main()
