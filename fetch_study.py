"""Fetch robots.txt for the Tranco top-N domains and analyse AI crawler access.

Usage: python3 fetch_study.py <tranco_csv> <out_json> [top_n=1000]
Stdlib only (urllib) so it runs anywhere.
"""
import csv
import json
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib import request, error

UA = "Mozilla/5.0 (compatible; ai-visibility-checker-study/1.0; +https://sangda.github.io/ai-visibility-checker/)"
TIMEOUT = 10

# bot token -> (display name, category)
BOTS = {
    "GPTBot": ("GPTBot (OpenAI training)", "training"),
    "ClaudeBot": ("ClaudeBot (Anthropic training)", "training"),
    "Google-Extended": ("Google-Extended (Gemini training)", "training"),
    "CCBot": ("CCBot (Common Crawl)", "training"),
    "Applebot-Extended": ("Applebot-Extended (Apple AI training)", "training"),
    "Bytespider": ("Bytespider (ByteDance)", "training"),
    "Meta-ExternalAgent": ("Meta-ExternalAgent", "training"),
    "Amazonbot": ("Amazonbot", "training"),
    "cohere-ai": ("cohere-ai", "training"),
    "Diffbot": ("Diffbot", "training"),
    "OAI-SearchBot": ("OAI-SearchBot (ChatGPT search)", "search"),
    "ChatGPT-User": ("ChatGPT-User (user-triggered fetch)", "search"),
    "Claude-SearchBot": ("Claude-SearchBot", "search"),
    "Claude-User": ("Claude-User", "search"),
    "PerplexityBot": ("PerplexityBot", "search"),
    "Perplexity-User": ("Perplexity-User", "search"),
    "DuckAssistBot": ("DuckAssistBot", "search"),
    "MistralAI-User": ("MistralAI-User", "search"),
}

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def get(url, timeout=TIMEOUT):
    req = request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with request.urlopen(req, timeout=timeout, context=ctx) as r:
            raw = r.read(200000)
            ct = r.headers.get("Content-Type", "")
            return r.status, ct, raw.decode("utf-8", "replace"), r.geturl()
    except error.HTTPError as e:
        return e.code, "", "", url
    except Exception:
        return 0, "", "", url


def parse_robots(text):
    groups = []
    cur = None
    last_was_ua = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip().lower()
        v = v.strip()
        if k == "user-agent":
            if cur is None or not last_was_ua:
                cur = {"agents": [], "rules": []}
                groups.append(cur)
            cur["agents"].append(v.lower())
            last_was_ua = True
        elif k in ("allow", "disallow"):
            last_was_ua = False
            if cur is None:
                cur = {"agents": [], "rules": []}
                groups.append(cur)
            if v:
                cur["rules"].append((k == "allow", v))
        else:
            last_was_ua = False
    return groups


def root_decision(groups, bot):
    """RFC 9309 style: groups whose user-agent matches bot token exactly, else '*'.
    Longest matching rule for path '/' decides. Returns (mentioned, blocked)."""
    b = bot.lower()
    specific = [g for g in groups if any(a == b for a in g["agents"])]
    mentioned = bool(specific)
    if not specific:
        specific = [g for g in groups if "*" in g["agents"]]
    rules = [r for g in specific for r in g["rules"]]
    best = None
    for allow, path in rules:
        if path == "/" or "/".startswith(path):
            L = len(path)
            if best is None or L > best[0] or (L == best[0] and allow and not best[1]):
                best = (L, allow)
    blocked = best is not None and not best[1]
    return mentioned, blocked


def probe(domain):
    res = {"domain": domain}
    st, ct, body, final = get("https://" + domain + "/robots.txt")
    if st == 0 or st >= 500:
        st2, ct2, body2, final2 = get("http://" + domain + "/robots.txt")
        if st2 and st2 < 500:
            st, ct, body, final = st2, ct2, body2, final2
    res["robots_status"] = st
    is_robots = st == 200 and "html" not in ct.lower() and "<html" not in body[:500].lower()
    res["has_robots"] = bool(is_robots)
    res["definitive"] = bool(is_robots or st in (404, 410))
    res["content_signal"] = "content-signal" in body.lower() if is_robots else False
    res["has_sitemap"] = ("sitemap:" in body.lower()) if is_robots else False
    if is_robots:
        groups = parse_robots(body)
        res["n_groups"] = len(groups)
        res["bots"] = {tok: dict(zip(("mentioned", "blocked"), root_decision(groups, tok))) for tok in BOTS}
    else:
        res["bots"] = {tok: {"mentioned": False, "blocked": False} for tok in BOTS}
    if res["definitive"]:
        st3, ct3, body3, _ = get("https://" + domain + "/llms.txt")
        ok3 = st3 == 200 and len(body3.strip()) > 20 and "<html" not in body3[:500].lower() and "text/html" not in ct3.lower()
        res["has_llms_txt"] = bool(ok3)
    return res


def main():
    csv_path, out_path = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
    domains = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) >= 2:
                domains.append(row[1].strip().lower())
            if len(domains) >= n:
                break
    t0 = time.time()
    results = {}
    with ThreadPoolExecutor(max_workers=32) as ex:
        futs = {ex.submit(probe, d): d for d in domains}
        done = 0
        for fut in as_completed(futs):
            d = futs[fut]
            try:
                results[d] = fut.result()
            except Exception as e:
                results[d] = {"domain": d, "error": str(e), "definitive": False}
            done += 1
            if done % 100 == 0:
                print(f"{done}/{len(domains)} {time.time()-t0:.0f}s", flush=True)

    ordered = [results[d] for d in domains]
    valid = [r for r in ordered if r.get("definitive")]
    n = len(valid)
    summary = {
        "n_domains": len(domains),
        "n_definitive": n,
        "n_unreachable": len(ordered) - n,
        "elapsed_s": round(time.time() - t0, 1),
        "with_robots_txt": sum(1 for r in valid if r.get("has_robots")),
        "no_robots_txt": sum(1 for r in valid if not r.get("has_robots")),
        "with_llms_txt": sum(1 for r in valid if r.get("has_llms_txt")),
        "with_content_signal": sum(1 for r in valid if r.get("content_signal")),
        "with_sitemap": sum(1 for r in valid if r.get("has_sitemap")),
        "bots": {},
    }
    for tok, (disp, cat) in BOTS.items():
        m = sum(1 for r in valid if r["bots"][tok]["mentioned"])
        b = sum(1 for r in valid if r["bots"][tok]["blocked"])
        summary["bots"][tok] = {"display": disp, "category": cat, "mentioned": m, "blocked": b}
    train = [t for t, (_, c) in BOTS.items() if c == "training"]
    search = [t for t, (_, c) in BOTS.items() if c == "search"]
    summary["sites_blocking_any_training"] = sum(1 for r in valid if any(r["bots"][t]["blocked"] for t in train))
    summary["sites_blocking_any_search"] = sum(1 for r in valid if any(r["bots"][t]["blocked"] for t in search))
    summary["sites_blocking_all_training"] = sum(1 for r in valid if all(r["bots"][t]["blocked"] for t in train))
    summary["sites_blocking_all_search"] = sum(1 for r in valid if all(r["bots"][t]["blocked"] for t in search))
    summary["sites_blocking_all_ai"] = sum(1 for r in valid if all(r["bots"][t]["blocked"] for t in train + search))
    summary["sites_blocking_none"] = sum(1 for r in valid if not any(r["bots"][t]["blocked"] for t in train + search))
    summary["sites_blocking_all_training_but_allowing_search"] = sum(
        1 for r in valid if all(r["bots"][t]["blocked"] for t in train) and not any(r["bots"][t]["blocked"] for t in search))
    summary["sites_mentioning_any_ai_bot"] = sum(
        1 for r in valid if any(r["bots"][t]["mentioned"] for t in train + search))

    out = {"summary": summary, "results": ordered}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
