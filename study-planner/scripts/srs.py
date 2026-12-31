#!/usr/bin/env python3
"""Spaced-repetition quiz cards: add, pick what's due, grade, and report weak topics. Standard library only.

Usage:
  python3 srs.py add new.json --plan aws-saa [--existing cards.json] [--today D]   # new cards -> docs, duplicates skipped
  python3 srs.py due cards.json [--today D] [--plan ID] [--limit 20]               # today's quiz, overdue first
  python3 srs.py grade cards.json grades.json [--today D] [--deadline D]           # [{"id": .., "grade": "good"}] -> updated docs
  python3 srs.py stats cards.json [--today D] [--plan ID]                          # accuracy per topic, weak topics, next 7 days, streak
  python3 srs.py mistakes log.json [--today D] [--plan ID]                         # why answers go wrong, by reason and topic
  python3 srs.py leeches cards.json [--plan ID]                                    # cards forgotten 3+ times, and how to rewrite each
  python3 srs.py cram cards.json [--mins 60] [--mistakes log.json] [--plan ID]     # last-days review: weakest topics first

A mistake (practice-test miss): {"date": "2026-12-08", "plan": "aws-saa", "topic": "t1", "why": "knowledge",
"q": "what was asked, in your own words", "a": "the right answer and why"}. why: knowledge (didn't know it),
mixed-up (confused two things), misread, careless, time, guess. mistakes also returns "cards" ready for add.

A card: {"id": "aws-saa-iam-3", "plan": "aws-saa", "topic": "t1", "q": "...", "a": "...",
         "box": 0, "due": "2026-12-08", "reps": 0, "lapses": 0, "last": null, "hist": [{"d": "2026-12-08", "g": "good"}]}
Grades: again (forgot), hard (got it, slowly), good, easy.
Boxes and the days until the next review: 1 -> 1, 2 -> 3, 3 -> 7, 4 -> 14, 5 -> 30. "again" sends a card back
to box 1; "hard" keeps its box at half the wait; "good" moves it up one; "easy" up two.
With a deadline, no wait is longer than half the days left, so every card comes back before the exam.
The dashboard (assets/study-planner.html) uses the same rules. Prints JSON; files may be "-" for stdin.
"""
import argparse
import datetime as dt
import json
import re
import sys

INTERVAL = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30}
GRADES = ("again", "hard", "good", "easy")
CORRECT = {"again": 0.0, "hard": 1.0, "good": 1.0, "easy": 1.0}


def d(s):
    return dt.date.fromisoformat(str(s)[:10])


def load(path):
    if not path:
        return []
    data = json.load(sys.stdin if path == "-" else open(path))
    if isinstance(data, dict):
        data = data.get("docs") or data.get("cards") or []
    # accept ArtifactData-style {"id", "data"} rows as well as bare cards
    return [{**(c.get("data") or {}), "id": c.get("id", "").split("/")[-1]} if "data" in c else c for c in data]


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")[:30] or "x"


def norm(q):
    return re.sub(r"[^a-z0-9]+", " ", str(q).lower()).strip()


def schedule(card, grade, today, deadline=None):
    if grade not in GRADES:
        raise ValueError(f"grade must be one of {GRADES}, got {grade!r}")
    box = int(card.get("box") or 0)
    if grade == "again":
        box, wait = 1, 1
        card["lapses"] = int(card.get("lapses") or 0) + 1
    elif grade == "hard":
        box = max(1, box)
        wait = max(1, INTERVAL[box] // 2)
    else:
        box = min(5, max(1, box + (1 if grade == "good" else 2)))
        wait = INTERVAL[box]
    if deadline:
        left = (deadline - today).days
        if left > 1:
            wait = min(wait, max(1, left // 2))
        else:
            wait = 1
    card.update(box=box, due=(today + dt.timedelta(days=wait)).isoformat(), last=today.isoformat(),
                reps=int(card.get("reps") or 0) + 1)
    card["hist"] = (card.get("hist") or [])[-9:] + [{"d": today.isoformat(), "g": grade}]
    return card


def add(new, existing, plan, today):
    seen = {norm(c.get("q")) for c in existing}
    used = {c.get("id") for c in existing}
    docs, skipped, warn = [], [], []
    for c in new:
        q, a = str(c.get("q", "")).strip(), str(c.get("a", "")).strip()
        if not q or not a:
            warn.append(f"skipped a card without a question or answer: {q[:40]!r}")
            continue
        if norm(q) in seen:
            skipped.append(q)
            continue
        seen.add(norm(q))
        base = f"{slug(plan)}-{slug(c.get('topic') or 'general')}"
        n = 1
        while f"{base}-{n}" in used:
            n += 1
        cid = f"{base}-{n}"
        used.add(cid)
        docs.append({"id": cid, "data": {"plan": plan, "topic": c.get("topic"), "q": q, "a": a, "box": 0,
                                         "due": today.isoformat(), "reps": 0, "lapses": 0, "last": None, "hist": []}})
    return {"docs": docs, "duplicates": skipped, "warnings": warn}


def due(cards, today, plan=None, limit=20):
    t = today.isoformat()
    pool = [c for c in cards if (not plan or c.get("plan") == plan) and str(c.get("due") or t) <= t and not c.get("suspended")]
    pool.sort(key=lambda c: (str(c.get("due") or t), int(c.get("box") or 0), -int(c.get("lapses") or 0)))
    return {"due": len(pool), "cards": pool[:limit],
            "new": sum(1 for c in pool if not c.get("reps")),
            "minutes": max(1, round(len(pool[:limit]) * 0.5)) if pool else 0}


def grade(cards, grades, today, deadline=None):
    by = {c["id"]: c for c in cards}
    docs, missing, first = [], [], {}
    for g in grades:  # a card asked again in the same quiz keeps its first grade: that is what they remembered
        first.setdefault(g.get("id"), g)
    grades = list(first.values())
    for g in grades:
        c = by.get(g.get("id"))
        if not c:
            missing.append(g.get("id"))
            continue
        schedule(c, g.get("grade"), today, deadline)
        docs.append({"id": c["id"], "data": {k: v for k, v in c.items() if k != "id"}})
    right = sum(CORRECT[g["grade"]] for g in grades if g.get("id") in by)
    return {"docs": docs, "missing": missing, "score": f"{int(right)}/{len(docs)}"}


def stats(cards, today, plan=None):
    cards = [c for c in cards if not plan or c.get("plan") == plan]
    since = (today - dt.timedelta(days=30)).isoformat()
    per = {}
    days = set()
    for c in cards:
        t = c.get("topic") or "general"
        row = per.setdefault(t, {"topic": t, "cards": 0, "mature": 0, "graded": 0, "right": 0.0, "due": 0})
        row["cards"] += 1
        row["mature"] += int(c.get("box") or 0) >= 4
        row["due"] += str(c.get("due") or "") <= today.isoformat()
        for h in c.get("hist") or []:
            days.add(h["d"])
            if h["d"] >= since:
                row["graded"] += 1
                row["right"] += CORRECT.get(h["g"], 0)
    rows = []
    for r in per.values():
        r["accuracy"] = round(100 * r["right"] / r["graded"]) if r["graded"] else None
        r.pop("right")
        rows.append(r)
    rows.sort(key=lambda r: (r["accuracy"] if r["accuracy"] is not None else 101))
    weak = [r["topic"] for r in rows if r["accuracy"] is not None and r["graded"] >= 3 and r["accuracy"] < 70]
    week = {}
    for i in range(7):
        k = (today + dt.timedelta(days=i)).isoformat()
        week[k] = sum(1 for c in cards if (str(c.get("due") or "") <= k if i == 0 else str(c.get("due") or "") == k))
    streak, k = 0, today
    if k.isoformat() not in days:
        k -= dt.timedelta(days=1)  # today not done yet doesn't break the streak
    while k.isoformat() in days:
        streak += 1
        k -= dt.timedelta(days=1)
    g = sum(r["graded"] for r in rows)
    return {"cards": len(cards), "mature": sum(r["mature"] for r in rows),
            "accuracy_30d": round(sum((r["accuracy"] or 0) * r["graded"] for r in rows) / g) if g else None,
            "topics": rows, "weak": weak, "next_7_days": week, "quiz_streak": streak}


WHY = {"knowledge": "learn it: one short session on the topic, then cards",
       "mixed-up": "make a side-by-side of the two things you confuse, then a card for the difference",
       "misread": "underline what is asked (NOT, EXCEPT, MOST, cheapest) before looking at the answers",
       "careless": "leave the last 10 minutes to recheck flagged questions",
       "time": "practise in timed sets; move on after 90 seconds and flag it",
       "guess": "treat a lucky guess as a miss: make a card for it"}


def mistakes(log, today, plan=None):
    rows = [m for m in log if (not plan or m.get("plan") in (None, plan)) and m.get("date")]
    since, half = (today - dt.timedelta(days=28)).isoformat(), (today - dt.timedelta(days=14)).isoformat()
    rows = [m for m in rows if since <= str(m["date"])[:10] <= today.isoformat()]
    why, topic = {}, {}
    for m in rows:
        k = m.get("why") if m.get("why") in WHY else "knowledge"
        why[k] = why.get(k, 0) + 1
        t = topic.setdefault(m.get("topic") or "general", {"topic": m.get("topic") or "general", "misses": 0, "last14": 0, "before": 0})
        t["misses"] += 1
        t["last14" if str(m["date"])[:10] > half else "before"] += 1
    reasons = [{"why": k, "count": n, "share": round(100 * n / len(rows)), "fix": WHY[k]} for k, n in sorted(why.items(), key=lambda kv: -kv[1])]
    slips = sum(why.get(k, 0) for k in ("misread", "careless", "time"))
    return {"misses": len(rows), "reasons": reasons, "topics": sorted(topic.values(), key=lambda t: -t["misses"]),
            "exam_technique_share": round(100 * slips / len(rows)) if rows else None,
            "cards": [{"topic": m.get("topic"), "q": m["q"], "a": m["a"]} for m in rows
                      if m.get("q") and m.get("a") and m.get("why") not in ("misread", "careless", "time")]}


def leeches(cards, today, plan=None, limit=5):
    """Leeches: cards forgotten again and again. Repeating them doesn't work; rewriting them does."""
    pool = [c for c in cards if (not plan or c.get("plan") == plan) and not c.get("suspended")]
    rows = []
    for c in pool:
        lapses = int(c.get("lapses") or 0)
        recent = [h["g"] for h in (c.get("hist") or [])[-5:]]
        if lapses >= 3 or recent.count("again") >= 3:
            a = str(c.get("a") or "")
            fix = "split it: one fact per card" if len(a) > 120 or a.count(",") >= 3 else "rewrite it with a cue: an example, a contrast or a picture"
            rows.append({"id": c.get("id"), "topic": c.get("topic"), "q": c.get("q"), "a": a, "lapses": lapses, "fix": fix})
    return {"leeches": len(rows), "cards": sorted(rows, key=lambda r: -r["lapses"])[:limit]}


def cram(cards, today, mins=60, log=(), plan=None):
    """Split the minutes over the weakest topics. Weakness: forgotten cards, low boxes and recent practice-test misses."""
    cards = [c for c in cards if (not plan or c.get("plan") == plan) and not c.get("suspended")]
    misses = {t["topic"]: t["misses"] for t in mistakes(list(log), today, plan)["topics"]}
    per = {}
    for c in cards:
        t = per.setdefault(c.get("topic") or "general", {"weak": 0, "cards": []})
        w = 2 * int(c.get("lapses") or 0) + max(0, 3 - int(c.get("box") or 0))
        t["weak"] += w
        if w:
            t["cards"].append((w, c))
    for name in misses:
        per.setdefault(name, {"weak": 0, "cards": []})
    rows = [(v["weak"] / max(1, len(v["cards"])) + 2 * misses.get(k, 0), k, v) for k, v in per.items()]
    rows = sorted((r for r in rows if r[0] > 0), key=lambda r: (-r[0], r[1]))[:max(1, mins // 10)]
    total = sum(r[0] for r in rows)
    out = []
    for score, name, v in rows:
        out.append({"topic": name, "mins": max(5, 5 * round(mins * score / total / 5)), "misses": misses.get(name, 0),
                    "cards": [{"id": c.get("id"), "q": c.get("q"), "a": c.get("a")} for _, c in sorted(v["cards"], key=lambda x: -x[0])[:8]]})
    # rounding can overshoot: take it back from the longest blocks
    while sum(t["mins"] for t in out) > mins and any(t["mins"] > 5 for t in out):
        max(out, key=lambda t: t["mins"])["mins"] -= 5
    return {"mins": mins, "topics": out, "strong": sorted(k for k, v in per.items() if k not in {t["topic"] for t in out})}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["add", "due", "grade", "stats", "mistakes", "cram", "leeches"])
    ap.add_argument("file")
    ap.add_argument("grades", nargs="?")
    ap.add_argument("--plan")
    ap.add_argument("--existing")
    ap.add_argument("--today")
    ap.add_argument("--deadline")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--mins", type=int, default=60)
    ap.add_argument("--mistakes")
    a = ap.parse_args()
    today = d(a.today) if a.today else dt.date.today()
    if a.cmd == "add":
        if not a.plan:
            sys.exit("add needs --plan")
        new = json.load(sys.stdin if a.file == "-" else open(a.file))
        out = add(new, load(a.existing), a.plan, today)
    elif a.cmd == "mistakes":
        out = mistakes(load(a.file), today, a.plan)
    elif a.cmd == "cram":
        out = cram(load(a.file), today, a.mins, load(a.mistakes), a.plan)
    elif a.cmd == "leeches":
        out = leeches(load(a.file), today, a.plan)
    elif a.cmd == "due":
        out = due(load(a.file), today, a.plan, a.limit)
    elif a.cmd == "grade":
        if not a.grades:
            sys.exit("grade needs a grades file")
        out = grade(load(a.file), json.load(open(a.grades)), today, d(a.deadline) if a.deadline else None)
    else:
        out = stats(load(a.file), today, a.plan)
    json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
