#!/usr/bin/env python3
"""Learning digest from saved links: add links without duplicates, and report what to read and what was learned.

Usage:
  python3 digest.py add new.json [--existing links.json] [--plan plan.json] [--today D]
      new.json: [{"url": "...", "title": "...", "mins": 12, "topic": "t3"?, "note": "..."}] (or plain URL strings).
      Cleans the URL (tracking parameters, fragments), skips links already saved, guesses the type
      (video, paper, docs, course, podcast, repo, article) and, with --plan, the plan topic by title words.
      Prints {"docs": [{"id", "data"}], "skipped": [...]}: write each to links/<id>.
  python3 digest.py digest links.json [--plan plan.json] [--days 7] [--today D] [--md]
      The digest: what was read in the last --days with its takeaways, the unread backlog by topic,
      3 to read next (the current or next plan topic first, short ones first), and stale links
      (saved over 30 days ago, unread) to archive or schedule.

A link: {"url", "title", "type", "topic", "tags": [], "mins", "added", "status": "saved"|"read"|"archived",
         "readAt", "summary": "2-3 lines", "takeaways": ["..."], "cards": ["card ids"], "note"}
Standard library only; never fetches anything. Prints JSON (or Markdown with --md).
"""
import argparse
import datetime as dt
import json
import re
import sys
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING = re.compile(r"^(utm_|fbclid$|gclid$|mc_|ref$|ref_src$|si$|igshid$|spm$|_hs)")
STALE_DAYS = 30
TYPES = [("video", r"youtube\.com|youtu\.be|vimeo\.com|loom\.com"), ("podcast", r"podcasts\.apple|spotify\.com/episode|overcast"),
         ("paper", r"arxiv\.org|\.pdf($|\?)|doi\.org|acm\.org|ieee"), ("repo", r"github\.com|gitlab\.com"),
         ("course", r"coursera|udemy|edx\.org|pluralsight|cloudskillsboost|skillbuilder|linkedin\.com/learning"),
         ("docs", r"docs\.|/docs/|developer\.|learn\.microsoft|readthedocs|/documentation")]
STOP = set("the a an and or of to in on for with how what why is are your you guide intro introduction part vs using".split())


def d(s):
    return dt.date.fromisoformat(str(s)[:10])


def load(path):
    if not path:
        return []
    data = json.load(sys.stdin if path == "-" else open(path, encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("docs") or data.get("links") or [dict(v, id=k) for k, v in data.items() if isinstance(v, dict)]
    return [{**(x.get("data") or {}), "id": str(x.get("id", "")).split("/")[-1]} if isinstance(x, dict) and "data" in x
            else ({"url": x} if isinstance(x, str) else x) for x in data]


def clean_url(u):
    u = str(u or "").strip()
    if not re.match(r"https?://", u):
        u = "https://" + u
    p = urlsplit(u)
    host = p.netloc.lower().removeprefix("www.").removeprefix("m.")
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not TRACKING.match(k.lower())]
    if host == "youtu.be":
        host, path, q = "youtube.com", "/watch", [("v", p.path.strip("/"))] + q
    else:
        path = p.path.rstrip("/") or "/"
    if host == "youtube.com":
        q = [(k, v) for k, v in q if k in ("v", "list")]
    return urlunsplit(("https", host, path, urlencode(q), ""))


def kind_of(url):
    return next((k for k, pat in TYPES if re.search(pat, url, re.I)), "article")


def words(s):
    return {w for w in re.findall(r"[a-z0-9][a-z0-9+#.-]*", str(s).lower()) if w not in STOP and len(w) > 1}


def guess_topic(title, plan):
    best, score = None, 0
    for t in (plan or {}).get("topics") or []:
        n = len(words(title) & words(t.get("title") or t.get("name", "")))
        if n > score:
            best, score = t.get("id"), n
    return best


def link_id(url):
    p = urlsplit(url)
    base = re.sub(r"[^a-z0-9]+", "-", (p.netloc.split(".")[-2] if "." in p.netloc else p.netloc) + "-" + p.path + "-" + p.query).strip("-")
    return base[:60].strip("-") or "link"


def cmd_add(a):
    today = (d(a.today) if a.today else dt.date.today()).isoformat()
    existing = load(a.existing)
    plan = json.load(open(a.plan, encoding="utf-8")) if a.plan else None
    seen = {clean_url(x.get("url")): x.get("id") for x in existing if x.get("url")}
    ids = {x.get("id") for x in existing}
    docs, skipped = [], []
    for raw in load(a.new):
        if not raw.get("url"):
            skipped.append({"why": "no url", "title": raw.get("title")})
            continue
        url = clean_url(raw["url"])
        if url in seen:
            skipped.append({"url": url, "why": "already saved", "id": seen[url]})
            continue
        lid, k = link_id(url), 2
        while lid in ids:
            lid, k = f"{link_id(url)}-{k}", k + 1
        ids.add(lid)
        seen[url] = lid
        title = (raw.get("title") or "").strip() or url
        data = {"url": url, "title": title[:200], "type": raw.get("type") or kind_of(url),
                "topic": raw.get("topic") or guess_topic(title, plan), "tags": raw.get("tags") or [],
                "mins": raw.get("mins"), "added": raw.get("added") or today, "status": "saved", "note": raw.get("note", "")}
        if plan:
            data["plan"] = plan.get("id")
        docs.append({"id": lid, "data": data})
    print(json.dumps({"docs": docs, "skipped": skipped}, indent=1, ensure_ascii=False))


def current_topics(plan, today):
    """Topic ids in the order the plan reaches them from today: today's/next sessions first."""
    order = []
    for s in sorted((plan or {}).get("sessions") or [], key=lambda s: s.get("date", "")):
        if s.get("date", "") >= today.isoformat() and not s.get("done") and s.get("topic") and s["topic"] not in order:
            order.append(s["topic"])
    return order


def digest(links, plan, today, days):
    since = today - dt.timedelta(days=days)
    names = {t.get("id"): t.get("title") or t.get("name") for t in (plan or {}).get("topics") or []}
    live = [x for x in links if x.get("status") != "archived"]
    read = [x for x in live if x.get("status") == "read" and x.get("readAt") and d(x["readAt"]) > since]
    unread = [x for x in live if x.get("status", "saved") == "saved"]
    backlog = {}
    for x in sorted(unread, key=lambda x: x.get("added", "")):
        backlog.setdefault(names.get(x.get("topic"), x.get("topic") or "No topic"), []).append(x)
    order = current_topics(plan, today)
    rank = lambda x: (order.index(x["topic"]) if x.get("topic") in order else len(order), (x.get("mins") or 30), x.get("added", ""))
    nxt = sorted(unread, key=rank)[:3]
    stale = [x for x in unread if x.get("added") and (today - d(x["added"])).days > STALE_DAYS]
    brief = lambda x: {"id": x.get("id"), "title": x.get("title"), "url": x.get("url"), "type": x.get("type"),
                       "topic": names.get(x.get("topic"), x.get("topic")), "mins": x.get("mins")}
    return {"today": today.isoformat(), "days": days,
            "read": [dict(brief(x), summary=x.get("summary"), takeaways=x.get("takeaways") or [], cards=len(x.get("cards") or [])) for x in read],
            "readMins": sum(x.get("mins") or 0 for x in read),
            "cardsMade": sum(len(x.get("cards") or []) for x in read),
            "needsDigest": [brief(x) for x in read if not x.get("takeaways")],
            "unread": len(unread), "unreadMins": sum(x.get("mins") or 0 for x in unread),
            "backlog": {k: [brief(x) for x in v] for k, v in backlog.items()},
            "next": [brief(x) for x in nxt], "stale": [brief(x) for x in stale]}


def md(r):
    out = [f"**Learning digest, last {r['days']} days**: {len(r['read'])} read" + (f" ({r['readMins']} min)" if r["readMins"] else "")
           + (f", {r['cardsMade']} quiz cards made" if r["cardsMade"] else "") + f"; {r['unread']} unread" + (f" (~{r['unreadMins']} min)" if r["unreadMins"] else "") + "."]
    for x in r["read"]:
        out += ["", f"**{x['title']}**" + (f" · {x['topic']}" if x.get("topic") else "")]
        if x.get("summary"):
            out.append(x["summary"])
        out += [f"- {t}" for t in x["takeaways"][:3]]
    if r["needsDigest"]:
        out += ["", "Read but not digested yet: " + ", ".join(x["title"] for x in r["needsDigest"]) + "."]
    if r["next"]:
        out += ["", "**Read next**"] + [f"- [{x['title']}]({x['url']})" + "".join(f" · {v}" for v in (x.get("topic"), f"{x['mins']} min" if x.get("mins") else None, x.get("type")) if v) for x in r["next"]]
    if r["stale"]:
        out += ["", f"Saved over {STALE_DAYS} days and unread: " + ", ".join(x["title"] for x in r["stale"][:5]) + ". Archive, or schedule one?"]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add"); p.add_argument("new"); p.add_argument("--existing"); p.add_argument("--plan"); p.add_argument("--today")
    p = sub.add_parser("digest"); p.add_argument("links"); p.add_argument("--plan"); p.add_argument("--days", type=int, default=7)
    p.add_argument("--today"); p.add_argument("--md", action="store_true")
    a = ap.parse_args()
    if a.cmd == "add":
        cmd_add(a)
        return
    today = d(a.today) if a.today else dt.date.today()
    plan = json.load(open(a.plan, encoding="utf-8")) if a.plan else None
    r = digest(load(a.links), plan, today, a.days)
    print(md(r) if a.md else json.dumps(r, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
