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
    # سڕینەوەی ناوی کەناڵەکان ئەگەر لە ناو دەقەکەدا هەبن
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
    # پاککردنەوەی دێڕە بەتاڵە زیادەکان
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    return '\n'.join(lines).strip()

def is_junk_post(text):
    clean = re.sub(r'[:|\-—\.\s؟!]', '', text).lower()
    junk_list = [
        'justin', 'breaking', 'عاجل', 'نوێترینهەواڵ', 'بەپەلە',
        'peacebreakout', 'شکاندنیاشتی', 'frontline', 'بەرەییجەنگ'
    ]
    if clean in junk_list or len(clean) < 18:
        return True
    return False

def needs_kurdish_translation(text):
    if re.search(r'[ڕڵڤێۆەگچپژ]', text):
        return False
    return bool(re.search(r'[؀-ۿ]', text) or re.search(r'[a-zA-Z]{4,}', text))

def translate_to_kurdish(text):
    if not needs_kurdish_translation(text):
        return text
    try:
        clean = re.sub(r'^(JUST IN|BREAKING|عاجل)\s*[:|\-—]\s*', 'بەپەلە: ', text, flags=re.I)
        url = "https://" + "https://googleapis.com" + "/translate_a/single"
        params = {"client": "gtx", "sl": "auto", "tl": "ckb", "dt": "t", "q": clean}
        res = requests.get(url, params=params, timeout=12).json()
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

def format_post_text(emoji, text):
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    if len(lines) > 1:
        title = lines[0]
        body = "\n\n".join(lines[1:])
        return f"{emoji} <b>{title}</b>\n\n{body}"
    return f"{emoji} <b>{text}</b>"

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
                if is_junk_post(raw_text) or is_sports_news(raw_text):
                    continue
                if len(raw_text) > 1200:
                    raw_text = raw_text[:1197] + "..."
                full_ku = clean_links_and_tags(translate_to_kurdish(raw_text))
                if is_junk_post(full_ku) or is_sports_news(full_ku):
                    continue
                new_items.append({
                    "id": msg_id,
                    "text": full_ku,
                    "emoji": detect_type_emoji(raw_text + " " + full_ku, ch["defaultType"])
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
                summary = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text()
                summary = clean_links_and_tags(summary)
                
                full_text = title
                if summary and summary != title and len(summary) > 15:
                    if len(summary) > 600:
                        summary = summary[:597] + "..."
                    full_text = f"{title}\n{summary}"
                
                if is_junk_post(full_text) or is_sports_news(full_text):
                    continue
                full_ku = clean_links_and_tags(translate_to_kurdish(full_text)) if feed["translate"] else full_text
                if is_junk_post(full_ku) or is_sports_news(full_ku):
                    continue
                new_items.append({
                    "id": news_id,
                    "text": full_ku,
                    "emoji": detect_type_emoji(full_ku, "general")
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
        message = format_post_text(item["emoji"], item["text"])
        send_telegram_message(message)
        sent_ids.append(item["id"])
        time.sleep(1.5)

    save_sent(sent_ids)

if __name__ == "__main__":
    main()
