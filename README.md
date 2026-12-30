# AI Visibility Checker

A free, browser-only tool that tells you whether the AI search crawlers can actually reach your site.

Paste your `robots.txt` and it shows, for 10 crawlers, whether they are **allowed**, **blocked**, or have **no rule** - plus the exact rule that matched, a verdict, and a ready-to-paste fixed `robots.txt`. A second tab generates an `llms.txt`.

**Live demo:** https://sangda.github.io/ai-visibility-checker/ (GitHub Pages) - mirror: https://wbapp-u4dv36uotddl37vrzbjhtq.app.workbuddy.cc/?sharecode=DATNQVLYRI

## Data study (Dec 2026)

We fetched `/robots.txt` and `/llms.txt` from the Tranco top 1,000 domains and parsed the rules for 18 AI crawlers (10 training, 8 search / user-triggered). Headline numbers: 27.8% of the 550 reachable sites block at least one AI training crawler, 20.7% block GPTBot, 12.2% block OAI-SearchBot, and 22.5% publish an `llms.txt`.

- Read it: https://sangda.github.io/ai-visibility-checker/ai-crawler-study.html
- Raw data: `study_data.json`, script: `fetch_study.py`, page generator: `build_page.py`

## What it checks

| Crawler | What it does |
|---|---|
| `OAI-SearchBot` | ChatGPT search / live citations |
| `ChatGPT-User` | ChatGPT opening a page on user request |
| `GPTBot` | OpenAI model training (not search) |
| `Claude-SearchBot` | Claude search / citations |
| `Claude-User` | Claude fetching a page on user request |
| `ClaudeBot` | Anthropic model training |
| `PerplexityBot` | Perplexity search index |
| `Google-Extended` | Gemini training (does NOT control AI Overviews) |
| `Googlebot` | Google Search - needed for AI Overviews |
| `CCBot` | Common Crawl (feeds many models) |

It follows the basics of RFC 9309: groups are matched by exact user-agent token, falling back to `User-agent: *`; the longest matching path wins, and `Allow` wins ties.

## Why this exists

A common mistake: a site owner pastes a "block AI scraper" template (`User-agent: *` + `Disallow: /`, or blocks GPTBot and friends) and accidentally locks out the AI **search** crawlers too - so when someone asks ChatGPT, Claude or Perplexity about them, their pages are invisible. Blocking training is a business choice; blocking search is usually a self-inflicted wound.

## What it does NOT check

- WAF / CDN / IP-level blocks (a firewall can block bots that `robots.txt` allows)
- `meta robots` / `X-Robots-Tag: noindex`
- Whether your content is *extractable* (plain text vs JS-only vs images)
- Schema / structured data

Those three are what a human audit is for. If you want that done for you: [AI Visibility Audit on Fiverr](https://www.fiverr.com/sangrongda/audit-your-site-for-ai-search-visibility-crawlers-and-schema) (from $20, manual, evidence-based, PDF + spreadsheet).

## Run locally

It is a single static file with no dependencies, no build step and no network calls:

```bash
# just open index.html in any browser
```

## Privacy

Everything runs in your browser. Nothing is uploaded, stored or logged. There is no backend.

## License

MIT
