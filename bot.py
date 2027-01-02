import os
import re
import json
import time
import difflib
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
    "watcherguru",
    "Outlawism",
    "AlbertXNews",
    "HIN2014"
]

HISTORY_FILE = "sent_news.json"
SLASH = chr(47)

BLOCKED_PHRASES = [
    "لە چ ئارامییەکدا دەژیت",
    "بژی کوردستان",
    "بۆ ڕیکلام",
    "پەیوەندی بکەن",
    "کەناڵەکەمان",
    "جۆین بن",
    "سەبسکرایب",
    "تایبەت بە کەناڵ",
    "لە تێلیگرام لەگەڵمان بن",
    "فۆڵۆمان بکەن",
    "تکایە شێری بکەن"
]

def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return {"ids": data, "texts": []}
                return data
        except Exception:
            return {"ids": [], "texts": []}
    return {"ids": [], "texts": []}

def save_history(history):
    history["ids"] = history["ids"][-600:]
    history["texts"] = history["texts"][-300:]
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

def remove_all_emojis(text):
    clean = []
    for char in text:
        code = ord(char)
        if (
            0x1F000 <= code <= 0x1FAFF or
            0x2600 <= code <= 0x27BF or
            0x2300 <= code <= 0x23FF or
            0x2B00 <= code <= 0x2BFF or
            code in (0x200D, 0xFE0F)
        ):
            continue
        clean.append(char)
    return "".join(clean)

def clean_text(text):
    text = re.split(r'#\S+', text)[0]
    text = re.split(r'(?:نرخی دراوە|چەناڵی\s*:|کەناڵی\s*:|Channel\s*:)', text, flags=re.IGNORECASE)[0]
    text = re.sub(r'https?:\S+|t\.me\S+', '', text)
    text = re.sub(r'@\w+', '', text)
    text = remove_all_emojis(text)
    text = re.sub(r'(.)\1{3,}', r'\1', text)
    
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line in ["-", "--", "---", "نوێترین هەواڵ", "بەپەلە", "بەپەلە:"]:
            continue
        line = re.sub(r'^(?:نوێترین هەواڵ|بەپەلە|عاجل|BREAKING)\s*:?\s*', '', line, flags=re.IGNORECASE).strip()
        if line:
            lines.append(line)
            
    return "\n".join(lines).strip()

def normalize_for_compare(text):
    # تەنها نیشانەکانی خاڵبەندی لادەبات و پیتە کوردی و عەرەبییەکان وەک خۆیان دەهێڵێتەوە
    text = re.sub(r'[.,:؛،؟!«»"\'\-\(\)\[\]]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip().lower()
    return text

def is_duplicate_news(new_text, sent_texts):
    clean_new = normalize_for_compare(new_text)
    if len(clean_new) < 8:
        return False
        
    new_words = set(clean_new.split())
    
    for old_text in sent_texts[-250:]:
        # ١. ئەگەر ڕێژەی لێکچوونی پیتەکان ٥٥٪ یان زیاتر بێت، دووبارەیە
        if difflib.SequenceMatcher(None, clean_new, old_text).ratio() >= 0.55:
            return True
            
        # ٢. ئەگەر وشە سەرەکییەکانیان زۆر لە یەک بچن (زیاتر لە ٦٠٪ی وشەکان هاوبەش بن)
        old_words = set(old_text.split())
        if len(new_words) >= 4 and len(old_words) >= 4:
            common = new_words.intersection(old_words)
            if len(common) / min(len(new_words), len(old_words)) >= 0.60:
                return True
                
    return False

def is_valid_news(text, has_image):
    for phrase in BLOCKED_PHRASES:
        if phrase in text:
            return False

    pure_text = normalize_for_compare(text)
    words = pure_text.split()

    if has_image:
        return len(words) >= 2 and len(pure_text) >= 8

    return len(words) >= 4 and len(pure_text) >= 22

def translate_to_kurdish(text):
    kurdish_chars = set("پچژڤگڵڕێۆە")
    latin_letters = len(re.findall(r'[a-zA-Z]', text))
    if any(char in kurdish_chars for char in text) and latin_letters < 10:
        return text
        
    for attempt in range(2):
        try:
            translated = GoogleTranslator(source='auto', target='ckb').translate(text)
            if translated and translated.strip():
                return translated.strip()
        except Exception as e:
            print(f"Translation attempt {attempt+1} error: {e}")
            time.sleep(1)
            
    if latin_letters > 15:
        return ""
    return text

def extract_image_url(msg):
    photo_wrap = msg.find("a", class_="tgme_widget_message_photo_wrap")
    if photo_wrap and photo_wrap.get("style"):
        match = re.search(r"url\(['\"]?(https?://[^'\")]+)['\"]?\)", photo_wrap["style"])
        if match:
            return match.group(1)
            
    video_thumb = msg.find("i", class_="tgme_widget_message_video_thumb")
    if video_thumb and video_thumb.get("style"):
        match = re.search(r"url\(['\"]?(https?://[^'\")]+)['\"]?\)", video_thumb["style"])
        if match:
            return match.group(1)
            
    return None

def send_telegram_post(text, image_url=None):
    if not BOT_TOKEN or not CHANNEL_ID:
        print("Error: BOT_TOKEN or CHANNEL_ID is missing!")
        return False
        
    base_url = "https:" + SLASH + SLASH + "api.telegram.org" + SLASH + "bot" + str(BOT_TOKEN) + SLASH
    
    if image_url:
        try:
            img_data = requests.get(image_url, timeout=15).content
            files = {"photo": ("news.jpg", img_data, "image/jpeg")}
            data = {
                "chat_id": CHANNEL_ID,
                "caption": text[:1024]
            }
            response = requests.post(base_url + "sendPhoto", data=data, files=files, timeout=20)
            if response.status_code == 200:
                return True
        except Exception as e:
            print(f"Image error: {e}")

    payload = {
        "chat_id": CHANNEL_ID,
        "text": text,
        "disable_web_page_preview": True
    }
    try:
        response = requests.post(base_url + "sendMessage", json=payload, timeout=15)
        return response.status_code == 200
    except Exception as e:
        print(f"Send error: {e}")
        return False

def scrape_channel(channel, history):
    url = "https:" + SLASH + SLASH + "t.me" + SLASH + "s" + SLASH + channel
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "html.parser")
        messages = soup.find_all("div", class_="tgme_widget_message")
        
        for msg in messages[-2:]:
            post_id = msg.get("data-post")
            if not post_id or post_id in history["ids"]:
                continue
                
            image_url = extract_image_url(msg)
            has_image = bool(image_url)
            text_div = msg.find("div", class_="tgme_widget_message_text")
            
            raw_text = ""
            if text_div:
                for br in text_div.find_all("br"):
                    br.replace_with("\n")
                raw_text = text_div.get_text().strip()
                
            cleaned_text = clean_text(raw_text)
            
            if cleaned_text and is_valid_news(cleaned_text, has_image):
                kurdish_text = translate_to_kurdish(cleaned_text)
                kurdish_text = clean_text(kurdish_text)
                
                if kurdish_text and is_valid_news(kurdish_text, has_image):
                    if is_duplicate_news(kurdish_text, history["texts"]):
                        print(f"Skipped duplicate: {post_id}")
                        history["ids"].append(post_id)
                        continue
                        
                    final_message = f"🔴 {kurdish_text}"
                    if send_telegram_post(final_message, image_url):
                        print(f"Sent news: {post_id} (Image: {has_image})")
                        history["ids"].append(post_id)
                        history["texts"].append(normalize_for_compare(kurdish_text))
                        time.sleep(2)
            else:
                history["ids"].append(post_id)
                        
    except Exception as e:
        print(f"Error {channel}: {e}")

def main():
    history = load_history()
    for channel in CHANNELS:
        scrape_channel(channel, history)
    save_history(history)

if __name__ == "__main__":
    main()
