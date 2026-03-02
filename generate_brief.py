"""
generate_brief.py
Filter scored stories, organise into sections, call Claude, return plain-text brief.
"""

import json
import os
from datetime import datetime

import anthropic

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SECTION_LABELS: dict[str, str] = {
    'aritzia_and_peers':        'ARITZIA & PEERS',
    'mall_and_landlords':       'MALL & LANDLORDS',
    'consumer_and_retail_pulse':'CONSUMER & RETAIL PULSE',
    'macro_and_markets':        'MACRO & MARKETS',
    'retail_real_estate':       'RETAIL REAL ESTATE',
}

THRESHOLD_MAP: dict[str, int] = {'High': 8, 'Medium': 5, 'Low': 0}


# ---------------------------------------------------------------------------
# Section categorisation
# ---------------------------------------------------------------------------

def categorize_story(story: dict, config: dict) -> str:
    """
    Assign story to the most appropriate section by keyword density.
    Falls back to 'consumer_and_retail_pulse'.
    """
    kw    = config.get('keywords', {})
    text  = (story.get('title', '') + ' ' + story.get('summary', '')).lower()

    def hits(keyword_list: list[str]) -> int:
        return sum(1 for k in keyword_list if k.lower() in text)

    scores = {
        'aritzia_and_peers':        hits(kw.get('aritzia', []) + kw.get('peers', [])) * 3,
        'retail_real_estate':       hits(kw.get('real_estate', [])) * 2,
        'mall_and_landlords':       hits(kw.get('mall_and_landlords', [])) * 2,
        'macro_and_markets':        hits(kw.get('macro', [])) * 2,
        'consumer_and_retail_pulse':hits(kw.get('consumer', [])),
    }

    best = max(scores, key=lambda k: scores[k])
    # If all scores are 0, assign to consumer pulse as catch-all
    return best if scores[best] > 0 else 'consumer_and_retail_pulse'


# ---------------------------------------------------------------------------
# Bundle builder
# ---------------------------------------------------------------------------

def build_story_bundle(sections: dict[str, list], config: dict) -> str:
    """Format organised sections into a structured text block for the Claude prompt."""
    enabled = config.get('sections', {})
    lines: list[str] = []

    for section_key, label in SECTION_LABELS.items():
        if not enabled.get(section_key, True):
            continue
        stories = sections.get(section_key, [])
        if not stories:
            continue

        lines.append(f'\n=== {label} ===')
        for s in stories:
            lines.append(
                f'TITLE: {s["title"]}\n'
                f'SOURCE: {s["source"]}\n'
                f'DATE: {s["published"][:10]}\n'
                f'LINK: {s["link"]}\n'
                f'SUMMARY: {s.get("summary", "No summary available.")}\n'
                f'IMPACT: {s["impact"]} (score {s["score"]}/11)\n'
            )

    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# Main generation function
# ---------------------------------------------------------------------------

def generate_brief(scored_stories: list[dict], config: dict) -> str:
    """
    1. Filter to Medium+ stories
    2. Assign to sections
    3. Send bundle to Claude
    4. Return plain-text briefing string
    """
    threshold  = config.get('impact_threshold', 'Medium')
    min_score  = THRESHOLD_MAP.get(threshold, 5)
    max_claude = config.get('max_stories_for_claude', 25)

    filtered = [s for s in scored_stories if s['score'] >= min_score]
    filtered.sort(key=lambda x: x['score'], reverse=True)
    filtered = filtered[:max_claude]

    today = datetime.now().strftime('%A, %B %d, %Y')

    if not filtered:
        return (
            f'ARITZIA DAILY BRIEF | {today}\n'
            '============================================================\n\n'
            '30-SECOND EXECUTIVE SUMMARY\n'
            '- No material stories surfaced today above the relevance threshold.\n'
            '- RSS feeds were polled successfully.\n'
            '- Consider expanding keyword list or lowering impact_threshold in config.json.\n\n'
            '============================================================\n'
            'END OF BRIEF\n'
        )

    # ── Assign to sections ────────────────────────────────────────────────
    max_per = config.get('max_items_per_section', 5)
    sections: dict[str, list] = {k: [] for k in SECTION_LABELS}

    for story in filtered:
        section = categorize_story(story, config)
        if len(sections[section]) < max_per:
            sections[section].append(story)

    story_bundle = build_story_bundle(sections, config)

    # ── Claude prompt ─────────────────────────────────────────────────────
    prompt = f"""You are a senior retail analyst preparing a concise daily intelligence briefing for Aritzia's leadership team.

Today is {today}.

Below are today's pre-scored and categorised news stories:
{story_bundle}

Generate the briefing as PLAIN TEXT ONLY.

STRICT RULES:
- No HTML, no markdown, no asterisks, no bold/italic formatting
- Section headers in ALL CAPS
- Bullet points use only a plain hyphen: -
- Total length: under 1,000 words (5-minute read)
- Tone: investment memo, executive, no fluff, no filler sentences
- Do not repeat the same insight across sections
- Do not fabricate information not present in the source material
- Omit any section that has no stories

EXACT OUTPUT FORMAT — follow this precisely:

ARITZIA DAILY BRIEF | {today}
============================================================

30-SECOND EXECUTIVE SUMMARY
- [Most critical insight for Aritzia today — one sentence]
- [Second most critical insight — one sentence]
- [Third most critical insight — one sentence]

============================================================

[SECTION NAME IN ALL CAPS — e.g. ARITZIA & PEERS]
------------------------------------------------------------

[Story headline, reprinted verbatim]
[1-2 sentence factual summary of what happened]
Why it matters: [1 sentence explaining the direct relevance or risk/opportunity for Aritzia]
Impact: [High or Medium]
Source: [Source Name] | [Full URL]

[blank line between stories]

[Repeat block for every story in this section]

[blank line between sections]

[Next section header]
------------------------------------------------------------
[stories...]

============================================================
END OF BRIEF"""

    # ── Call Claude ───────────────────────────────────────────────────────
    # Uses ANTHROPIC_API_KEY from environment automatically.
    # Model: claude-haiku-4-5-20251001 keeps cost minimal (~$0.01-0.03/day).
    # Upgrade to 'claude-sonnet-4-6' for richer, more nuanced prose.
    client = anthropic.Anthropic()

    response = client.messages.create(
        model='claude-haiku-4-5-20251001',
        max_tokens=2048,
        messages=[{'role': 'user', 'content': prompt}],
    )

    return response.content[0].text


# ---------------------------------------------------------------------------
# CLI smoke-test  (requires ANTHROPIC_API_KEY in env)
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    from datetime import timezone

    with open('config.json') as f:
        cfg = json.load(f)

    sample = [
        {
            'title': 'Aritzia opens flagship on Fifth Avenue, targets $100M in US revenue',
            'source': 'Retail Dive',
            'published': datetime.now(timezone.utc).isoformat(),
            'summary': (
                'Aritzia unveiled a 12,000 sq ft flagship on Fifth Avenue, '
                'its largest US store, as it accelerates its push toward $100M in American revenue.'
            ),
            'link': 'https://example.com/aritzia-fifth-ave',
            'score': 10,
            'impact': 'High',
            'score_breakdown': {'aritzia_relevance': 3, 'mall_impact': 3, 'margin_impact': 2, 'time_sensitivity': 2},
        },
        {
            'title': 'Bank of Canada holds rate at 4.5% as consumer spending cools',
            'source': 'Globe and Mail',
            'published': datetime.now(timezone.utc).isoformat(),
            'summary': (
                'The Bank of Canada held its overnight rate steady, citing declining consumer '
                'confidence and softening discretionary retail sales in Q4.'
            ),
            'link': 'https://example.com/boc-rate-hold',
            'score': 7,
            'impact': 'Medium',
            'score_breakdown': {'aritzia_relevance': 1, 'mall_impact': 1, 'margin_impact': 3, 'time_sensitivity': 2},
        },
    ]

    brief = generate_brief(sample, cfg)
    print(brief)
