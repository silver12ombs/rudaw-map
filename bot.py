import os
import re
import json
import time
import requests
import feedparser
from bs4 import BeautifulSoup

BOT_TOKEN = os.environ.get("BOT_TOKEN")
CHANNEL_ID = os.environ.get("CHANNEL_ID")

SENT_FILE = "sent_news.json"

TELEGRAM_CHANNELS = [
    {"username": "frontlinek", "name": "FrontLine | بەرەی جەنگ", "defaultType": "security"},
    {"username": "aidoco", "name": "Peace Breakout | شکاندنی ئاشتی", "defaultType": "security"},
    {"username": "OutEco", "name": "ئابووریناس", "defaultType": "economy"},
    {"username": "KNIGHT_1L", "name": "THE DARK KNIGHT", "defaultType": "security"},
    {"username": "notcoin_kurdish", "name": "NotCoin Kurdish", "defaultType": "economy"},
    {"username": "WatcherGuru", "name": "Watcher Guru", "defaultType": "economy"}
]

RSS_FEEDS = [
    {"name": "ڕووداو", "url": "https://rudaw.net", "translate": False},
    {"name": "کوردستان ٢٤", "url": "https://kurdistan24.net", "translate": False},
    {"name": "ئەلجەزیرە", "url": "https://aljazeera.net", "translate": True}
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

def needs_kurdish_translation(text):
    if re.search(r'[ڕڵڤێۆەگچپژ]', text):
        return False
    return bool(re.search(r'[؀-ۿ]', text) or re.search(r'[a-zA-Z]{4,}', text))

def translate_to_kurdish(text):
    if not needs_kurdish_translation(text):
        return text
    try:
        clean = re.sub(r'^(JUST IN|BREAKING|عاجل)\s*[:|]\s*', 'بەپەلە: ', text, flags=re.I)
        url = "https://googleapis.com"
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
    url = f"https://telegram.org{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHANNEL_ID,
        "text": msg,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    requests.post(url, json=payload, timeout=10)

def fetch_telegram_channels(sent_ids):
    new_items = []
    for ch in TELEGRAM_CHANNELS:
        try:
            res = requests.get(f"https://t.me{ch['username']}", timeout=10)
            soup = BeautifulSoup(res.text, "html.parser")
            messages = soup.select(".tgme_widget_message_wrap")[-5:]
            for msg in messages:
                text_el = msg.select_one(".tgme_widget_message_text")
                link_el = msg.select_one("a.tgme_widget_message_date")
                if not text_el or not link_el:
                    continue
                msg_id = link_el["href"]
                if msg_id in sent_ids:
                    continue
                raw_text = text_el.get_text(separator="\n").strip()
                if len(raw_text) < 10 or is_sports_news(raw_text):
                    continue
                lines = [l.strip() for l in raw_text.split("\n") if len(l.strip()) > 4]
                short_title = lines[0] if lines else raw_text
                if len(short_title) > 220:
                    short_title = short_title[:217] + "..."
                title_ku = translate_to_kurdish(short_title)
                if is_sports_news(title_ku):
                    continue
                new_items.append({
                    "id": msg_id,
                    "title": title_ku,
                    "source": ch["name"],
                    "url": msg_id,
                    "emoji": detect_type_emoji(raw_text + " " + title_ku, ch["defaultType"])
                })
        except Exception:
            continue
    return new_items

def fetch_rss_feeds(sent_ids):
    new_items = []
    for feed in RSS_FEEDS:
        try:
            parsed = feedparser.parse(feed["url"])
            for entry in parsed.entries[:5]:
                news_id = entry.get("id") or entry.get("link")
                if not news_id or news_id in sent_ids:
                    continue
                title = entry.get("title", "").strip()
                if is_sports_news(title):
                    continue
                title_ku = translate_to_kurdish(title) if feed["translate"] else title
                if is_sports_news(title_ku):
                    continue
                new_items.append({
                    "id": news_id,
                    "title": title_ku,
                    "source": feed["name"],
                    "url": entry.get("link", ""),
                    "emoji": detect_type_emoji(title_ku, "general")
                })
        except Exception:
            continue
    return new_items

def fetch_earthquakes(sent_ids):
    new_items = []
    try:
        res = requests.get("https://usgs.gov", timeout=10).json()
        for eq in res.get("features", []):
            eq_id = eq.get("id")
            if eq_id in sent_ids:
                continue
            lng, lat, _ = eq["geometry"]["coordinates"]
            if 20 <= lat <= 45 and 25 <= lng <= 65:
                mag = round(eq["properties"]["mag"], 1)
                place_ku = translate_to_kurdish(eq["properties"]["place"])
                new_items.append({
                    "id": eq_id,
                    "title": f"بوومەلەرزەیەک بە گوڕی {mag} پلەی ڕێختەر ڕوویدا ({place_ku})",
                    "source": "USGS فەرمی",
                    "url": eq["properties"]["url"],
                    "emoji": "🟡"
                })
    except Exception:
        pass
    return new_items

def main():
    sent_ids = load_sent()
    all_news = []
    all_news.extend(fetch_telegram_channels(sent_ids))
    all_news.extend(fetch_rss_feeds(sent_ids))
    all_news.extend(fetch_earthquakes(sent_ids))

    for item in all_news:
        message = (
            f"{item['emoji']} <b>{item['title']}</b>\n\n"
            f"📡 سەرچاوە: {item['source']}\n"
            f"🔗 <a href=\"{item['url']}\">بینینی سەرچاوە</a> | "
            f"🗺 <a href=\"https://github.io\">نەخشەی زیندوو</a>"
        )
        send_telegram_message(message)
        sent_ids.append(item["id"])
        time.sleep(1.5)

    save_sent(sent_ids)

if __name__ == "__main__":
    main()
