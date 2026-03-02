"""
fetch_news.py
Pull RSS feeds, deduplicate, and return a clean list of articles.
"""

import json
import re
import time
from datetime import datetime, timezone

import feedparser


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def clean_html(text: str) -> str:
    """Strip HTML tags and collapse whitespace."""
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'&[a-z]+;', ' ', text)   # basic HTML entities
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def parse_published(entry) -> str:
    """Return an ISO-8601 UTC string for the entry's publication date."""
    for attr in ('published_parsed', 'updated_parsed'):
        val = getattr(entry, attr, None)
        if val:
            try:
                dt = datetime(*val[:6], tzinfo=timezone.utc)
                return dt.isoformat()
            except Exception:
                pass
    return datetime.now(timezone.utc).isoformat()


def normalize_title(title: str) -> str:
    """Reduce title to lowercase alphanumeric for fuzzy deduplication."""
    return re.sub(r'\W+', '', title.lower())[:120]


def extract_summary(entry) -> str:
    """Pull the best available summary text from a feed entry."""
    # Try 'content' list first (Atom feeds)
    content = getattr(entry, 'content', None)
    if content and isinstance(content, list):
        text = content[0].get('value', '')
        if text:
            return clean_html(text)[:600]

    for attr in ('summary', 'description'):
        val = getattr(entry, attr, '')
        if val:
            return clean_html(val)[:600]

    return ''


# ---------------------------------------------------------------------------
# Main fetch function
# ---------------------------------------------------------------------------

def fetch_rss_feeds(config: dict) -> list[dict]:
    """
    Fetch all feeds listed in config['rss_feeds'].

    Returns a deduplicated list of article dicts:
        title, source, published, summary, link
    """
    feeds: list[str] = config.get('rss_feeds', [])
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    articles: list[dict] = []

    for feed_url in feeds:
        try:
            print(f'  Fetching: {feed_url[:80]}...')
            parsed = feedparser.parse(feed_url)

            # feedparser sets bozo=True when a feed is malformed but still
            # returns partial results — keep going unless entries is empty.
            feed_source = parsed.feed.get('title', feed_url)

            for entry in parsed.entries:
                url = (entry.get('link') or '').strip()
                title = (entry.get('title') or '').strip()

                if not url or not title:
                    continue

                # --- Dedup by URL ---
                if url in seen_urls:
                    continue
                seen_urls.add(url)

                # --- Dedup by normalised title ---
                title_key = normalize_title(title)
                if title_key and title_key in seen_titles:
                    continue
                seen_titles.add(title_key)

                articles.append({
                    'title': title,
                    'source': feed_source,
                    'published': parse_published(entry),
                    'summary': extract_summary(entry),
                    'link': url,
                })

            time.sleep(0.4)   # polite delay between requests

        except Exception as exc:
            print(f'  [WARN] Could not fetch feed: {exc}')
            continue

    return articles


# ---------------------------------------------------------------------------
# CLI smoke-test
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    with open('config.json') as f:
        cfg = json.load(f)

    results = fetch_rss_feeds(cfg)
    print(f'\nTotal unique articles: {len(results)}')
    for art in results[:5]:
        print(f'  [{art["source"][:30]}] {art["title"][:80]}')
