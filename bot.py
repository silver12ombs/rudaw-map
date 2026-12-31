import os
import re
import json
import time
import requests
import feedparser
from bs4 import BeautifulSoup

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHANNEL_ID = os.environ.get("CHANNEL_ID", "").strip()

SENT_FILE = "sent_news.json"

TELEGRAM_CHANNELS = [
    {"username": "frontlinek", "defaultType": "security"},
    {"username": "aidoco", "defaultType": "security"},
    {"username": "OutEco", "defaultType": "economy"},
    {"username": "KNIGHT_1L", "defaultType": "security"},
    {"username": "notcoin_kurdish", "defaultType": "economy"},
    {"username": "WatcherGuru", "defaultType": "economy"}
]

RSS_FEEDS = [
    {"url": "https://" + "www.rudaw.net" + "/sorani/rss", "translate": False},
    {"url": "https://" + "www.kurdistan24.net" + "/ckb/rss", "translate": False},
    {"url": "https://" + "www.aljazeera.net" + "/rss/news", "translate": True}
]

def load_sent():
    if os.path.exists(SENT_FILE):
        with open(SENT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_sent(sent_list):
    with open(SENT_FILE, "w", encoding="utf-8") as f:
        json.dump(sent_list[-300:], f, ensure_ascii=False, indent=2)

def is_sports_news(text):
    lower = text.lower()
    sports_keywords = [
        'تۆپی پێ', 'مۆندیال', 'خولی ئیسپانی', 'خولی ئینگلیزی', 'خولی ئیتاڵی', 'خولی ئەڵمانی',
        'چامپیۆنزلیگ', 'ڕیاڵ مەدرید', 'ریال مەدرید', 'بەرشەلۆنە', 'بارسێلۆنا', 'لیڤەرپوول', 'مانچستەر',
        'ئارسناڵ', 'چێڵسی', 'میسی', 'مێسی', 'ڕۆناڵدۆ', 'مباپێ', 'هالاند', 'یاریزان', 'گۆڵ', 'یاریگا',
        'وەرزش', 'كرة القدم', 'ريال مدريد', 'برشلونة', 'رياضة', 'مباراة', 'football', 'soccer', 'fifa', 'uefa'
    ]
    return any(k in lower for k in sports_keywords)

def clean_links_and_tags(text):
    text = re.sub(r'https?://\S+', '', text)
    text = re.sub(r't\.me/\S+', '', text)
    text = re.sub(r'@\w+', '', text)
    return text.strip()

def needs_kurdish_translation(text):
    if re.search(r'[ڕڵڤێۆەگچپژ]', text):
        return False
    return bool(re.search(r'[؀-ۿ]', text) or re.search(r'[a-zA-Z]{4,}', text))

def translate_to_kurdish(text):
    if not needs_kurdish_translation(text):
        return text
    try:
        clean = re.sub(r'^(JUST IN|BREAKING|عاجل)\s*[:|]\s*', 'بەپەلە: ', text, flags=re.I)
        url = "https://" + "https://googleapis.com" + "/translate_a/single"
        params = {"client": "gtx", "sl": "auto", "tl": "ckb", "dt": "t", "q": clean}
        res = requests.get(url, params=params, timeout=10).json()
        translated = "".join([item[0] for item in res[0]])
        return translated.replace("ئەمەریکا", "ئەمریکا").replace("بیتکۆین", "بیتکۆین (BTC)")
    except Exception:
        return text

def detect_type_emoji(text, fallback):
    lower = text.lower()
    if any(k in lower for k in ['هێرش', 'بۆردوومان', 'تەقینەوە', 'سەربازی', 'مووشەک', 'درۆن', 'شەڕ', 'هجوم', 'قصف', 'war', 'attack', 'missile']):
        return "🔴"
    if any(k in lower for k in ['دۆلار', 'زێڕ', 'بیتکۆین', 'کریپتۆ', 'نەوت', 'ئابووری', 'بانک', 'bitcoin', 'crypto', 'gold', 'oil', 'economy']):
        return "🟣"
    if any(k in lower for k in ['باران', 'لافاو', 'بوومەلەرزە', 'کەشوهەوا', 'زلزال', 'earthquake']):
        return "🟡"
    return {"security": "🔴", "economy": "🟣", "weather": "🟡"}.get(fallback, "🟢")

def send_telegram_message(msg):
    if not BOT_TOKEN or not CHANNEL_ID:
        raise ValueError("BOT_TOKEN یان CHANNEL_ID بەتاڵە!")
    url = "https://" + "api.telegram.org" + "/bot" + BOT_TOKEN + "/sendMessage"
    payload = {
        "chat_id": CHANNEL_ID,
        "text": msg,
        "parse_mode": "HTML"
    }
    res = requests.post(url, json=payload, timeout=15)
    data = res.json()
    if not data.get("ok"):
        raise RuntimeError(f"هەڵەی تێلێگرام: {data}")
    return True

def fetch_telegram_channels(sent_ids):
    new_items = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for ch in TELEGRAM_CHANNELS:
        try:
            page_url = "https://" + "t.me" + "/s/" + ch["username"]
            res = requests.get(page_url, headers=headers, timeout=15)
            soup = BeautifulSoup(res.text, "html.parser")
            messages = soup.select(".tgme_widget_message_wrap")[-3:]
            for msg in messages:
                text_el = msg.select_one(".tgme_widget_message_text")
                link_el = msg.select_one("a.tgme_widget_message_date")
                if not text_el or not link_el:
                    continue
                msg_id = link_el["href"]
                if msg_id in sent_ids:
                    continue
                raw_text = clean_links_and_tags(text_el.get_text(separator="\n"))
                if len(raw_text) < 10 or is_sports_news(raw_text):
                    continue
                lines = [l.strip() for l in raw_text.split("\n") if len(l.strip()) > 4]
                short_title = lines[0] if lines else raw_text
                if len(short_title) > 250:
                    short_title = short_title[:247] + "..."
                title_ku = clean_links_and_tags(translate_to_kurdish(short_title))
                if len(title_ku) < 8 or is_sports_news(title_ku):
                    continue
                new_items.append({
                    "id": msg_id,
                    "title": title_ku,
                    "emoji": detect_type_emoji(raw_text + " " + title_ku, ch["defaultType"])
                })
        except Exception as e:
            print(f"Error fetching {ch['username']}: {e}")
    return new_items

def fetch_rss_feeds(sent_ids):
    new_items = []
    for feed in RSS_FEEDS:
        try:
            parsed = feedparser.parse(feed["url"])
            for entry in parsed.entries[:4]:
                news_id = entry.get("id") or entry.get("link")
                if not news_id or news_id in sent_ids:
                    continue
                title = clean_links_and_tags(entry.get("title", ""))
                if not title or is_sports_news(title):
                    continue
                title_ku = clean_links_and_tags(translate_to_kurdish(title)) if feed["translate"] else title
                if len(title_ku) < 8 or is_sports_news(title_ku):
                    continue
                new_items.append({
                    "id": news_id,
                    "title": title_ku,
                    "emoji": detect_type_emoji(title_ku, "general")
                })
        except Exception as e:
            print(f"Error RSS: {e}")
    return new_items

def main():
    sent_ids = load_sent()
    all_news = []
    all_news.extend(fetch_telegram_channels(sent_ids))
    all_news.extend(fetch_rss_feeds(sent_ids))

    print(f"ژمارەی هەواڵە دۆزراوەکان: {len(all_news)}")

    for item in all_news:
        message = f"{item['emoji']} <b>{item['title']}</b>"
        send_telegram_message(message)
        sent_ids.append(item["id"])
        time.sleep(1.5)

    save_sent(sent_ids)

if __name__ == "__main__":
    main()
