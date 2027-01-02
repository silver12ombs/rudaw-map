import os
import re
import io
import json
import time
import requests
import feedparser
from bs4 import BeautifulSoup
from staticmap import StaticMap, CircleMarker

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
    {"url": "https://rudaw.net", "translate": False},
    {"url": "https://kurdistan24.net", "translate": False},
    {"url": "https://aljazeera.net", "translate": True}
]

LOCATIONS = [
    {"keys": ["هەولێر", "أربيل", "erbil"], "lat": 36.1911, "lng": 44.0092, "zoom": 10},
    {"keys": ["سلێمانی", "السليمانية", "sulaymaniyah"], "lat": 35.5613, "lng": 45.4304, "zoom": 10},
    {"keys": ["دهۆک", "دهوك", "duhok"], "lat": 36.8669, "lng": 42.9503, "zoom": 10},
    {"keys": ["کەرکووک", "كركوك", "kirkuk"], "lat": 35.4681, "lng": 44.3922, "zoom": 10},
    {"keys": ["هەڵەبجە", "حلبجة", "halabja"], "lat": 35.1778, "lng": 45.9861, "zoom": 11},
    {"keys": ["زاخۆ", "زاخو", "zakho"], "lat": 37.1487, "lng": 42.6859, "zoom": 11},
    {"keys": ["کوردستان", "كردستان", "kurdistan"], "lat": 36.3000, "lng": 44.3000, "zoom": 7},
    {"keys": ["قامیشلۆ", "القامشلي", "qamishli", "هەسەدە", "قسد", "sdf"], "lat": 37.0500, "lng": 41.2200, "zoom": 9},
    {"keys": ["کۆبانێ", "عين العرب", "kobani"], "lat": 36.8909, "lng": 38.3535, "zoom": 10},
    {"keys": ["حەسەکە", "الحسكة", "hasakah"], "lat": 36.5024, "lng": 40.7477, "zoom": 9},
    {"keys": ["بەغدا", "بغداد", "baghdad"], "lat": 33.3152, "lng": 44.3661, "zoom": 9},
    {"keys": ["بەسرە", "البصرة", "basra"], "lat": 30.5085, "lng": 47.7804, "zoom": 9},
    {"keys": ["موسڵ", "الموصل", "mosul"], "lat": 36.3489, "lng": 43.1577, "zoom": 9},
    {"keys": ["عێراق", "العراق", "iraq"], "lat": 33.2232, "lng": 43.6793, "zoom": 6},
    {"keys": ["تاران", "طهران", "tehran"], "lat": 35.6892, "lng": 51.3890, "zoom": 9},
    {"keys": ["ئێران", "إيران", "iran"], "lat": 32.4279, "lng": 53.6880, "zoom": 5},
    {"keys": ["ئەنقەرە", "أنقرة", "ankara"], "lat": 39.9334, "lng": 32.8597, "zoom": 9},
    {"keys": ["ئیستانبوڵ", "إسطنبول", "istanbul"], "lat": 41.0082, "lng": 28.9784, "zoom": 9},
    {"keys": ["تورکیا", "تركيا", "turkey"], "lat": 38.9637, "lng": 35.2433, "zoom": 6},
    {"keys": ["دیمەشق", "دمشق", "damascus"], "lat": 33.5138, "lng": 36.2765, "zoom": 9},
    {"keys": ["حەلەب", "حلب", "aleppo"], "lat": 36.2021, "lng": 37.1343, "zoom": 9},
    {"keys": ["سووریا", "سوريا", "syria"], "lat": 34.8021, "lng": 38.9968, "zoom": 6},
    {"keys": ["غەززە", "غزة", "gaza"], "lat": 31.5017, "lng": 34.4668, "zoom": 10},
    {"keys": ["ئیسرائیل", "إسرائيل", "israel", "تەلئەبیب", "قودس"], "lat": 31.0461, "lng": 34.8516, "zoom": 7},
    {"keys": ["لوبنان", "لبنان", "lebanon", "بەیرووت"], "lat": 33.8938, "lng": 35.5018, "zoom": 8},
    {"keys": ["یەمەن", "اليمن", "yemen", "سەنعا"], "lat": 15.5527, "lng": 48.5164, "zoom": 6},
    {"keys": ["ئیمارات", "دووبەی", "دبي", "uae", "dubai"], "lat": 24.4539, "lng": 54.3773, "zoom": 7},
    {"keys": ["ئۆکراینا", "أوكرانيا", "ukraine", "کیێڤ"], "lat": 48.3794, "lng": 31.1656, "zoom": 6},
    {"keys": ["ڕووسیا", "روسيا", "russia", "مۆسکۆ"], "lat": 55.7558, "lng": 37.6173, "zoom": 5},
    {"keys": ["ئەمریکا", "واشنتن", "washington", "usa", "trump", "ترەمپ"], "lat": 38.9072, "lng": -77.0369, "zoom": 5},
    {"keys": ["بیتکۆین", "bitcoin", "کریپتۆ", "crypto", "دۆلار", "زێڕ"], "lat": 40.7128, "lng": -74.0060, "zoom": 8}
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
    noise_phrases = [
        r'Peace breakout\s*\|?\s*شکاندنی ئاشتی',
        r'FrontLine\s*\|?\s*بەرەی جەنگ',
        r'THE DARK KNIGHT',
        r'Watcher Guru',
        r'NotCoin Kurdish',
        r'ئابووریناس'
    ]
    for pattern in noise_phrases:
        text = re.sub(pattern, '', text, flags=re.I)
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    return '\n'.join(lines).strip()

def is_junk_post(text):
    clean = re.sub(r'[:|\-—\.\s؟!]', '', text).lower()
    junk_list = [
        'justin', 'breaking', 'عاجل', 'نوێترینهەواڵ', 'بەپەلە',
        'peacebreakout', 'شکاندنیاشتی', 'frontline', 'بەرەییجەنگ'
    ]
    return clean in junk_list or len(clean) < 18
def needs_kurdish_translation(text):
    if re.search(r'[ڕڵڤێۆەگچپژ]', text):
        return False
    return bool(re.search(r'[؀-ۿ]', text) or re.search(r'[a-zA-Z]{4,}', text))

def translate_to_kurdish(text):
    if not needs_kurdish_translation(text):
        return text
    try:
        clean = re.sub(r'^(JUST IN|BREAKING|عاجل)\s*[:|\-—]\s*', 'بەپەلە: ', text, flags=re.I)
        url = "https://googleapis.com"
        params = {"client": "gtx", "sl": "auto", "tl": "ckb", "dt": "t", "q": clean}
        res = requests.get(url, params=params, timeout=12).json()
        translated = "".join([item[0] for item in res[0]])
        return translated.replace("ئەمەریکا", "ئەمریکا").replace("بیتکۆین", "بیتکۆین (BTC)")
    except Exception:
        return text

def detect_type_emoji(text, fallback):
    lower = text.lower()
    if any(k in lower for k in ['هێرش', 'بۆردوومان', 'تەقینەوە', 'سەربازی', 'مووشەک', 'درۆن', 'شەڕ', 'هجوم', 'قصف', 'war', 'attack', 'missile']):
        return "🔴", "#ff3b30"
    if any(k in lower for k in ['دۆلار', 'زێڕ', 'بیتکۆین', 'کریپتۆ', 'نەوت', 'ئابووری', 'بانک', 'bitcoin', 'crypto', 'gold', 'oil', 'economy']):
        return "🟣", "#af52de"
    if any(k in lower for k in ['باران', 'لافاو', 'بوومەلەرزە', 'کەشوهەوا', 'زلزال', 'earthquake']):
        return "🟡", "#ffcc00"
    colors = {"security": ("🔴", "#ff3b30"), "economy": ("🟣", "#af52de"), "weather": ("🟡", "#ffcc00")}
    return colors.get(fallback, ("🟢", "#34c759"))

def detect_location(text):
    lower = text.lower()
    for loc in LOCATIONS:
        if any(k in lower for k in loc["keys"]):
            return loc["lat"], loc["lng"], loc["zoom"]
    return 35.5000, 44.5000, 6

def generate_map_image(lat, lng, zoom, color):
    try:
        tile_url = "https://cartocdn.com{z}/{x}/{y}.png"
        m = StaticMap(650, 360, url_template=tile_url)
        m.add_marker(CircleMarker((lng, lat), color, 26))
        m.add_marker(CircleMarker((lng, lat), "#ffffff", 16))
        m.add_marker(CircleMarker((lng, lat), color, 11))
        image = m.render(zoom=zoom)
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        buf.seek(0)
        return buf
    except Exception as e:
        print(f"Map error: {e}")
        return None

def send_telegram_post(msg, map_buf=None):
    if not BOT_TOKEN or not CHANNEL_ID:
        return
    base_url = f"https://telegram.org{BOT_TOKEN}"
    if map_buf and len(msg) <= 1000:
        url = f"{base_url}/sendPhoto"
        files = {"photo": ("map.png", map_buf, "image/png")}
        data = {"chat_id": CHANNEL_ID, "caption": msg, "parse_mode": "HTML"}
        res = requests.post(url, data=data, files=files, timeout=20).json()
        if res.get("ok"):
            return
    url = f"{base_url}/sendMessage"
    payload = {"chat_id": CHANNEL_ID, "text": msg, "parse_mode": "HTML"}
    requests.post(url, json=payload, timeout=15)

def format_post_text(emoji, text):
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    footer = "\n\n📡 @hawall16 | هەواڵی بەپەلە"
    if len(lines) > 1:
        body = f"{emoji} <b>{lines[0]}</b>\n\n" + "\n\n".join(lines[1:])
    else:
        body = f"{emoji} <b>{text}</b>"
    return (body + footer)[:1000]

def fetch_telegram_channels(sent_ids):
    new_items = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for ch in TELEGRAM_CHANNELS:
        try:
            page_url = f"https://t.me{ch['username']}"
            res = requests.get(page_url, headers=headers, timeout=15)
            soup = BeautifulSoup(res.text, "html.parser")
            for msg in soup.select(".tgme_widget_message_wrap")[-3:]:
                text_el = msg.select_one(".tgme_widget_message_text")
                link_el = msg.select_one("a.tgme_widget_message_date")
                if not text_el or not link_el:
                    continue
                msg_id = link_el["href"]
                if msg_id in sent_ids:
                    continue
                raw_text = clean_links_and_tags(text_el.get_text(separator="\n"))
                if is_junk_post(raw_text) or is_sports_news(raw_text):
                    continue
                if len(raw_text) > 850:
                    raw_text = raw_text[:847] + "..."
                full_ku = clean_links_and_tags(translate_to_kurdish(raw_text))
                if is_junk_post(full_ku) or is_sports_news(full_ku):
                    continue
                emoji, color = detect_type_emoji(raw_text + " " + full_ku, ch["defaultType"])
                loc = detect_location(raw_text + " " + full_ku)
                new_items.append({"id": msg_id, "text": full_ku, "emoji": emoji, "color": color, "loc": loc})
        except Exception as e:
            print(f"Error {ch['username']}: {e}")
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
                summary = clean_links_and_tags(BeautifulSoup(entry.get("summary", ""), "html.parser").get_text())
                full_text = f"{title}\n{summary[:450]}" if summary and summary != title and len(summary) > 15 else title
                if is_junk_post(full_text) or is_sports_news(full_text):
                    continue
                full_ku = clean_links_and_tags(translate_to_kurdish(full_text)) if feed["translate"] else full_text
                if is_junk_post(full_ku) or is_sports_news(full_ku):
                    continue
                emoji, color = detect_type_emoji(full_ku, "general")
                loc = detect_location(full_ku)
                new_items.append({"id": news_id, "text": full_ku, "emoji": emoji, "color": color, "loc": loc})
        except Exception as e:
            print(f"Error RSS: {e}")
    return new_items

def main():
    sent_ids = load_sent()
    all_news = []
    all_news.extend(fetch_telegram_channels(sent_ids))
    all_news.extend(fetch_rss_feeds(sent_ids))

    for item in all_news:
        msg = format_post_text(item["emoji"], item["text"])
        map_buf = None
        if item["loc"]:
            lat, lng, zoom = item["loc"]
            map_buf = generate_map_image(lat, lng, zoom, item["color"])
        send_telegram_post(msg, map_buf)
        sent_ids.append(item["id"])
        time.sleep(2)

    save_sent(sent_ids)

if __name__ == "__main__":
    main()

