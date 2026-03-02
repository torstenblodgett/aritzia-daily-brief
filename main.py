"""
main.py
Orchestrates the full Aritzia Daily Brief pipeline.

Pipeline
--------
  1. Load config
  2. Fetch RSS feeds         (fetch_news.py)
  3. Score articles          (relevance_scoring.py)
  4. Generate brief via Claude (generate_brief.py)
  5. Send email              (send_email.py)
"""

import json
import sys
import traceback
from datetime import datetime

from fetch_news import fetch_rss_feeds
from relevance_scoring import score_story
from generate_brief import generate_brief
from send_email import send_email


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def log(msg: str) -> None:
    ts = datetime.now().strftime('%H:%M:%S')
    print(f'[{ts}] {msg}')


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    log('=== Aritzia Daily Brief — pipeline start ===')

    # ── 1. Config ──────────────────────────────────────────────────────────
    with open('config.json') as f:
        config = json.load(f)
    log('Config loaded')

    # ── 2. Fetch ───────────────────────────────────────────────────────────
    log(f'Fetching {len(config.get("rss_feeds", []))} RSS feeds...')
    articles = fetch_rss_feeds(config)
    log(f'Fetched {len(articles)} unique articles')

    if not articles:
        log('No articles retrieved — check RSS feed URLs in config.json')
        sys.exit(0)

    # ── 3. Score ───────────────────────────────────────────────────────────
    log('Scoring articles for Aritzia relevance...')
    scored = [score_story(a, config) for a in articles]

    high = sum(1 for s in scored if s['impact'] == 'High')
    med  = sum(1 for s in scored if s['impact'] == 'Medium')
    low  = sum(1 for s in scored if s['impact'] == 'Low')
    log(f'Scores → High: {high}  Medium: {med}  Low: {low}')

    # ── 4. Generate ────────────────────────────────────────────────────────
    log('Generating briefing with Claude...')
    briefing = generate_brief(scored, config)
    log(f'Briefing ready ({len(briefing):,} chars)')

    # ── 5. Send ────────────────────────────────────────────────────────────
    log('Sending email...')
    send_email(briefing, config)

    log('=== Pipeline complete ===')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nAborted by user.')
        sys.exit(0)
    except Exception as exc:
        print(f'\n[ERROR] Pipeline failed: {exc}')
        traceback.print_exc()
        sys.exit(1)
