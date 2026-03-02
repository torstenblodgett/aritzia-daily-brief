"""
relevance_scoring.py
Score each article 0-11 across four dimensions and classify as High / Medium / Low.

Scoring breakdown
-----------------
  Aritzia relevance   0-3   (direct mention, peers, or general industry)
  Mall / traffic impact 0-3 (landlords, foot traffic, retail RE)
  Margin / cost impact  0-3 (macro, tariffs, supply chain, FX)
  Time sensitivity      0-2 (age of article)
  ─────────────────────────
  Total                 0-11

Classification
--------------
  8-11  →  High
  5-7   →  Medium
  0-4   →  Low   (filtered out before Claude sees them)
"""

import json
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _hits(text: str, keywords: list[str]) -> int:
    """Count how many keywords (case-insensitive) appear in text."""
    text_lower = text.lower()
    return sum(1 for kw in keywords if kw.lower() in text_lower)


def _age_hours(published_iso: str) -> float:
    """Return age of article in hours from now (UTC)."""
    try:
        pub = datetime.fromisoformat(published_iso)
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - pub).total_seconds() / 3600
    except Exception:
        return 20.0   # default: treat as recent-ish if date unreadable


# ---------------------------------------------------------------------------
# Main scoring function
# ---------------------------------------------------------------------------

def score_story(article: dict, config: dict) -> dict:
    """
    Score one article and return an augmented dict with:
        score            int   0-11
        score_breakdown  dict  per-dimension scores
        impact           str   'High' | 'Medium' | 'Low'
    """
    kw = config.get('keywords', {})
    text = article.get('title', '') + ' ' + article.get('summary', '')

    aritzia_kw    = kw.get('aritzia', [])
    peer_kw       = kw.get('peers', [])
    consumer_kw   = kw.get('consumer', [])
    mall_kw       = kw.get('mall_and_landlords', [])
    macro_kw      = kw.get('macro', [])
    re_kw         = kw.get('real_estate', [])

    # ── 1. Direct Aritzia relevance (0-3) ──────────────────────────────────
    if _hits(text, aritzia_kw) > 0:
        aritzia_score = 3
    elif _hits(text, peer_kw) >= 2:
        aritzia_score = 2
    elif _hits(text, peer_kw) == 1 or _hits(text, consumer_kw) >= 2:
        aritzia_score = 1
    else:
        aritzia_score = 0

    # ── 2. Mall / store-traffic impact (0-3) ───────────────────────────────
    mall_hits = _hits(text, mall_kw)
    re_hits   = _hits(text, re_kw)
    if mall_hits >= 2 or re_hits >= 2:
        mall_score = 3
    elif mall_hits == 1 or re_hits == 1:
        mall_score = 2
    elif _hits(text, ['retail', 'store', 'shopping', 'foot traffic']):
        mall_score = 1
    else:
        mall_score = 0

    # ── 3. Margin / cost impact (0-3) ──────────────────────────────────────
    supply_kw = [
        'tariff', 'import duty', 'supply chain', 'cotton', 'polyester',
        'labour cost', 'labor cost', 'freight', 'logistics cost', 'FX',
        'USD CAD', 'currency', 'wage'
    ]
    macro_hits  = _hits(text, macro_kw)
    supply_hits = _hits(text, supply_kw)
    if supply_hits >= 1:
        margin_score = 3
    elif macro_hits >= 2:
        margin_score = 2
    elif macro_hits == 1:
        margin_score = 1
    else:
        margin_score = 0

    # ── 4. Time sensitivity (0-2) ──────────────────────────────────────────
    age = _age_hours(article.get('published', ''))
    if age < 12:
        time_score = 2
    elif age < 30:
        time_score = 1
    else:
        time_score = 0

    total = aritzia_score + mall_score + margin_score + time_score

    if total >= 8:
        classification = 'High'
    elif total >= 5:
        classification = 'Medium'
    else:
        classification = 'Low'

    return {
        **article,
        'score': total,
        'score_breakdown': {
            'aritzia_relevance': aritzia_score,
            'mall_impact':       mall_score,
            'margin_impact':     margin_score,
            'time_sensitivity':  time_score,
        },
        'impact': classification,
    }


# ---------------------------------------------------------------------------
# CLI smoke-test
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    with open('config.json') as f:
        cfg = json.load(f)

    samples = [
        {
            'title': 'Aritzia beats Q3 earnings, raises full-year guidance',
            'summary': 'Aritzia posted record revenue driven by US store expansion and e-commerce growth.',
            'published': datetime.now(timezone.utc).isoformat(),
            'source': 'Financial Post',
            'link': 'https://example.com/1',
        },
        {
            'title': 'Bank of Canada holds rates, flags consumer caution',
            'summary': 'The central bank held overnight rate at 4.5%, citing weak discretionary spending.',
            'published': datetime.now(timezone.utc).isoformat(),
            'source': 'Globe and Mail',
            'link': 'https://example.com/2',
        },
        {
            'title': 'Local dog show draws crowds downtown',
            'summary': 'Thousands attended the annual canine competition at the convention centre.',
            'published': datetime.now(timezone.utc).isoformat(),
            'source': 'City News',
            'link': 'https://example.com/3',
        },
    ]

    print(f'{"Title":<55} {"Score":>5}  {"Impact"}')
    print('-' * 75)
    for s in samples:
        result = score_story(s, cfg)
        print(f'{result["title"][:54]:<55} {result["score"]:>5}  {result["impact"]}')
