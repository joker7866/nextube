import feedparser
from gtts import gTTS
import os
import uuid
import re
import html
from datetime import datetime
from deep_translator import GoogleTranslator

# --- Premium RSS Feed Config ---
NEWS_FEEDS = {
    'India': [
        'https://timesofindia.indiatimes.com/rssfeeds/-2128936835.cms',
        'https://feeds.feedburner.com/ndtvnews-india-news',
    ],
    'World': [
        'https://timesofindia.indiatimes.com/rssfeeds/296589292.cms',
        'https://feeds.bbci.co.uk/news/world/rss.xml',
    ],
    'Business': [
        'https://timesofindia.indiatimes.com/rssfeeds/1898055.cms',
        'https://feeds.feedburner.com/ndtvnews-business',
    ],
    'Sports': [
        'https://timesofindia.indiatimes.com/rssfeeds/4719135.cms',
        'https://feeds.feedburner.com/ndtvnews-sports',
    ],
    'Technology': [
        'https://timesofindia.indiatimes.com/rssfeeds/66949542.cms',
        'https://feeds.feedburner.com/Techcrunch',
    ],
    'Entertainment': [
        'https://timesofindia.indiatimes.com/rssfeeds/1081479906.cms',
        'https://feeds.feedburner.com/ndtvnews-lifestyle',
    ],
    'Health': [
        'https://timesofindia.indiatimes.com/rssfeeds/3908999.cms',
    ],
}

def _clean_html(raw):
    """Strip HTML tags and clean whitespace."""
    if not raw:
        return ''
    clean = re.sub(r'<[^>]+>', ' ', raw)
    clean = html.unescape(clean)
    clean = re.sub(r'\s+', ' ', clean).strip()
    return clean

def _extract_image(entry):
    """Try several ways to get the article thumbnail."""
    # media:thumbnail
    if hasattr(entry, 'media_thumbnail') and entry.media_thumbnail:
        return entry.media_thumbnail[0].get('url', '')
    # media:content
    if hasattr(entry, 'media_content') and entry.media_content:
        return entry.media_content[0].get('url', '')
    # enclosure
    if hasattr(entry, 'enclosures') and entry.enclosures:
        for enc in entry.enclosures:
            if 'image' in enc.get('type', ''):
                return enc.get('href', '')
    # Summary image tag
    if hasattr(entry, 'summary'):
        m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', entry.summary)
        if m:
            return m.group(1)
    return ''

def _fmt_time(published_str):
    """Format published time to friendly string."""
    try:
        from email.utils import parsedate_to_datetime
        dt = parsedate_to_datetime(published_str)
        now = datetime.utcnow().replace(tzinfo=dt.tzinfo)
        diff = now - dt
        mins = int(diff.total_seconds() / 60)
        if mins < 60:
            return f'{mins}m ago'
        elif mins < 1440:
            return f'{mins // 60}h ago'
        else:
            return dt.strftime('%b %d')
    except Exception:
        return published_str or 'Just now'


class NewsAssistant:
    def __init__(self, static_folder='static/audio'):
        self.static_folder = static_folder
        os.makedirs(self.static_folder, exist_ok=True)
        self.translator = GoogleTranslator(source='auto', target='hi')

    def get_news(self, category='India'):
        feeds = NEWS_FEEDS.get(category, NEWS_FEEDS['India'])
        seen_titles = set()
        news_items = []

        for feed_url in feeds:
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries:
                    title = _clean_html(entry.get('title', ''))
                    if not title or title in seen_titles:
                        continue
                    seen_titles.add(title)

                    summary_raw = entry.get('summary', entry.get('description', ''))
                    summary = _clean_html(summary_raw)
                    if len(summary) > 200:
                        summary = summary[:200] + '…'

                    image = _extract_image(entry)
                    published = _fmt_time(entry.get('published', ''))

                    news_items.append({
                        'title': title,
                        'summary': summary or title,
                        'link': entry.get('link', '#'),
                        'image': image,
                        'published': published,
                        'source': feed.feed.get('title', 'News'),
                    })

                    if len(news_items) >= 12:
                        break
            except Exception as e:
                print(f'[News] Feed error ({feed_url}): {e}')
                continue

            if len(news_items) >= 12:
                break

        return news_items

    def generate_audio(self, text, lang='hi'):
        """Translate + generate high-quality TTS audio."""
        filename = f'{uuid.uuid4()}.mp3'
        filepath = os.path.join(self.static_folder, filename)

        speaking_text = text
        if lang == 'hi':
            try:
                speaking_text = self.translator.translate(text)
            except Exception as e:
                print(f'[TTS] Translation Error: {e}')

        try:
            tts = gTTS(text=speaking_text, lang=lang, slow=False)
            tts.save(filepath)
            return filename
        except Exception as e:
            print(f'[TTS] gTTS Error: {e}')
            return None


if __name__ == '__main__':
    assistant = NewsAssistant()
    news = assistant.get_news('India')
    for n in news[:3]:
        print(n['title'], '|', n['published'])
