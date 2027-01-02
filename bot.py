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
TEXT_HISTORY_FILE = "sent_texts.json"
SLASH = chr(47)

# وشە و دەستەواژە قەدەغەکراوەکان (ڕیکلام، پۆستی تایبەت، یان قسەی بێمانا)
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

# وشە تەنهاکان کە بەبێ وێنە هیچ مانایەکیان نییە
NOISE_WORDS = [
    "بەپەلە",
    "عاجل",
    "breaking",
    "هات",
    "ئاگاداری",
    "سەماوە",
    "سڵاو",
    "بەیانیتان باش",
    "شەوتان شاد"
]

def load_json_file(filename):
    if os.path.exists(filename):
        try:
            with open(filename, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_json_file(filename, data, limit=500):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data[-limit:], f, ensure_ascii=False, indent=2)

def remove_all_emojis(text):
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"
        "\U0001F300-\U0001F5FF"
        "\U0001F680-\U0001F6FF"
        "\U0001F1E0-\U0001F1FF"
        "\U00002500-\U00002BEF"
        "\U00002702-\U000027B0"
        "\U000024C2-\U0001F251"
        "\U0001f926-\U0001f937"
        "\U00010000-\U0010ffff"
        "\u2640-\u2642"
        "\u2600-\u2B55"
        "\u200d"
        "\u23cf"
        "\u23e9"
        "\u231a"
        "\ufe0f"
        "\u3030"
        "]+",
        flags=re.UNICODE
    )
    return emoji_pattern.sub('', text)

def clean_text(text):
    text = re.sub(r'https?:\S+|t\.me\S+', '', text)
    text = re.sub(r'@\w+', '', text)
    text = remove_all_emojis(text)
    text = re.sub(r'(.)\1{3,}', r'\1', text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines).strip()

def is_duplicate_news(new_text, sent_texts):
    # پشکنین بۆ ئەوەی بزانێت ئەم هەواڵە پێشتر لە کەناڵێکی ترەوە نێردراوە یان نا
    clean_new = re.sub(r'\s+', ' ', new_text).strip().lower()
    if len(clean_new) < 10:
        return False
        
    # پشکنینی دوایین 150 هەواڵی نێردراو
    for old_text in sent_texts[-150:]:
        # ئەگەر ڕێژەی لێکچوونی دەقەکان لە 68% زیاتر بێت، بە دووبارە دادەنرێت
        similarity = difflib.SequenceMatcher(None, clean_new, old_text).ratio()
        if similarity >= 0.68:
            return True
    return False

def should_send_post(text, has_image):
    for phrase in BLOCKED_PHRASES:
        if phrase in text:
            return False

    if has_image and len(text) >= 4:
        return True

    if text.lower() in NOISE_WORDS:
        return False

    words = text.split()
    if len(words) < 3 and len(text) < 15:
        return False

    return True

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

def scrape_channel(channel, sent_history, sent_texts):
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
                
            image_url = extract_image_url(msg)
            has_image = bool(image_url)
            text_div = msg.find("div", class_="tgme_widget_message_text")
            
            raw_text = ""
            if text_div:
                for br in text_div.find_all("br"):
                    br.replace_with("\n")
                raw_text = text_div.get_text().strip()
                
            cleaned_text = clean_text(raw_text)
            
            if cleaned_text and should_send_post(cleaned_text, has_image):
                kurdish_text = translate_to_kurdish(cleaned_text)
                kurdish_text = remove_all_emojis(kurdish_text).strip()
                
                if should_send_post(kurdish_text, has_image):
                    # پشکنینی دووبارەبوونەوەی ناوەڕۆکی هەواڵەکە لە نێوان هەموو کەناڵەکاندا
                    if is_duplicate_news(kurdish_text, sent_texts):
                        print(f"Skipped duplicate content: {post_id}")
                        sent_history.append(post_id)
                        continue
                        
                    final_message = f"🔴 {kurdish_text}"
                    
                    if send_telegram_post(final_message, image_url):
                        print(f"Sent news: {post_id} (Image: {has_image})")
                        sent_history.append(post_id)
                        sent_texts.append(re.sub(r'\s+', ' ', kurdish_text).strip().lower())
                        time.sleep(2)
            else:
                sent_history.append(post_id)
                        
    except Exception as e:
        print(f"Error {channel}: {e}")

def main():
    sent_history = load_json_file(HISTORY_FILE)
    sent_texts = load_json_file(TEXT_HISTORY_FILE)
    
    for channel in CHANNELS:
        scrape_channel(channel, sent_history, sent_texts)
        
    save_json_file(HISTORY_FILE, sent_history, limit=600)
    save_json_file(TEXT_HISTORY_FILE, sent_texts, limit=200)

if __name__ == "__main__":
    main()
