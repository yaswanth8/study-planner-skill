#!/usr/bin/env python3
"""Build, check, track and re-plan a study plan. Standard library only.

Usage:
  python3 plan.py build spec.json [--today YYYY-MM-DD]   # topics + dates + time -> day-by-day sessions
  python3 plan.py check plan.json                        # capacity and sanity warnings
  python3 plan.py status plan.json [--today YYYY-MM-DD]  # on track? today's sessions, overdue, per topic
  python3 plan.py replan plan.json [--today YYYY-MM-DD]  # move missed sessions forward from today
  python3 plan.py ready plan.json [--today YYYY-MM-DD]   # exam readiness from practice-test scores
  python3 plan.py week plan.json [--today YYYY-MM-DD]    # this week: planned vs done, last week, next week
  python3 plan.py ics plan.json --out study.ics          # open sessions as calendar events

spec.json (what build reads; everything but goal, deadline and topics has a default):
  {"id": "aws-saa", "goal": "Pass AWS Solutions Architect Associate", "kind": "cert",
   "done_means": "80%+ on two full practice exams, then pass", "start": "2026-12-07",
   "deadline": "2027-01-31", "capacity": {"mon": 60, "tue": 60, "wed": 60, "thu": 60, "fri": 30, "sat": 120, "sun": 0},
   "topics": [{"title": "IAM and security", "hours": 5}, {"title": "VPC networking", "hours": 6}],
   "mocks": 2, "pass_score": 72}
Optional: "daysOff": ["2026-12-25", {"from": "2027-01-02", "to": "2027-01-05"}] (no study on those dates).
A done practice test can carry "score" (percent). pass_score is the exam's pass mark (default 70). For an exam not
scored in percent add "scale": [0, 9] (IELTS) or [260, 340] (GRE). A done session can carry "actual" minutes:
status then reports the real pace and `replan --pace` resizes what's left by it.

Rules (see references/planning.md): plan to 80% of each day's minutes; every 7th day is light (half);
the day before the deadline is review only; sessions are 20-60 minutes of learning, plus one practice
session per topic; a short daily quiz once there is something to review; mock tests in the final stretch.
Prints JSON. Exit code 0 even when the plan does not fit: read "fits" and "suggest".
"""
import argparse
import datetime as dt
import json
import math
import re
import sys

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DEFAULT_CAP = {"mon": 60, "tue": 60, "wed": 60, "thu": 60, "fri": 60, "sat": 120, "sun": 0}
FILL = 0.8          # plan to 80% of the time they have
MAX_CHUNK = 60      # longest learning session
MIN_CHUNK = 20      # shortest learning session
PRACTICE_SHARE = 0.25
MAX_PER_DAY = 3     # sessions per day, not counting the quiz
MOCK_MINS = {"cert": 120, "exam": 120, "interview": 60, "language": 45, "skill": 60}
DEFAULT_MOCKS = {"cert": 2, "exam": 2, "interview": 2, "language": 1, "skill": 1}


def d(s):
    return dt.date.fromisoformat(str(s)[:10])


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")[:40] or "x"


def days_off(plan):
    """Dates with no study: "2026-12-25", or a range {"from": .., "to": ..}."""
    out = set()
    for x in plan.get("daysOff") or []:
        a, b = (d(x["from"]), d(x.get("to") or x["from"])) if isinstance(x, dict) else (d(x), d(x))
        while a <= b:
            out.add(a)
            a += dt.timedelta(days=1)
    return out


def capacity(plan, day):
    if plan.get("daysOff") and day in days_off(plan):
        return 0
    cap = {**DEFAULT_CAP, **(plan.get("capacity") or {})}
    return int(cap.get(DAYS[day.weekday()], 0) or 0)


def day_limits(plan, first, last):
    """Minutes we may plan on each date from first to last inclusive, light days already halved."""
    start = d(plan["start"])
    deadline = d(plan["deadline"])
    out = {}
    day = first
    while day <= last:
        lim = math.floor(capacity(plan, day) * FILL)
        light = ((day - start).days % 7 == 6) or day == deadline - dt.timedelta(days=1)
        if light:
            lim //= 2
        out[day.isoformat()] = {"limit": lim, "light": light}
        day += dt.timedelta(days=1)
    return out


def review_mins(limit):
    return 0 if limit < 20 else min(15, max(10, limit // 4))


PART = re.compile(r" \(part \d+ of \d+\)$")


def topic_items(plan):
    """One learn item and one practice item per topic; place() cuts them into sessions."""
    items = []
    for i, t in enumerate(plan["topics"]):
        tid = t.get("id") or f"t{i + 1}"
        t["id"] = tid
        total = max(2 * MIN_CHUNK, round(float(t.get("hours", 2)) * 60 / 5) * 5)
        practice = max(MIN_CHUNK, round(total * PRACTICE_SHARE / 5) * 5)
        items.append({"topic": tid, "kind": "learn", "text": f"Learn {t['title']}", "mins": total - practice})
        items.append({"topic": tid, "kind": "practice",
                      "text": f"Practice {t['title']}: questions, then add quiz cards for what you missed", "mins": practice})
    return items


def mock_items(plan):
    kind = plan.get("kind", "cert")
    n = plan.get("mocks", DEFAULT_MOCKS.get(kind, 1))
    label = {"interview": "Mock interview (timed, out loud)", "language": "Speaking and listening test"}.get(kind, "Full practice test (timed)")
    out = []
    for k in range(int(n or 0)):
        out.append({"topic": None, "kind": "mock", "text": f"{label} {k + 1} of {n}", "mins": MOCK_MINS.get(kind, 90)})
        out.append({"topic": None, "kind": "practice", "text": f"Go through every miss from test {k + 1}; add quiz cards", "mins": 30})
    return out


def is_mock_review(s):
    return s["kind"] == "practice" and not s.get("topic") and s["text"].startswith("Go through every miss")


def place(plan, work, mocks, first, done_sessions=()):
    """Greedy placement from `first` to the day before the deadline. Returns (sessions, leftover, limits)."""
    deadline = d(plan["deadline"])
    last = deadline - dt.timedelta(days=1)
    limits = day_limits(plan, first, last) if first <= last else {}
    dates = list(limits)
    used = {k: 0 for k in dates}
    count = {k: 0 for k in dates}
    for s in done_sessions:
        if s["date"] in used:
            used[s["date"]] += s["mins"]
            count[s["date"]] += s["kind"] != "review"
    had_learning = any(s["kind"] in ("learn", "practice") for s in done_sessions)
    study = [k for k in dates if limits[k]["limit"] >= MIN_CHUNK]

    # Mock tests go on the roomiest days of the final stretch (last ~20% of study days, never the last day),
    # each followed by a review of its misses on the next study day.
    pairs, orphans = [], []
    for m in mocks:
        if m["kind"] == "mock":
            pairs.append([m])
        elif pairs and len(pairs[-1]) == 1:
            pairs[-1].append(m)
        else:
            orphans.append(m)  # a test already taken whose misses are not reviewed yet
    mock_days, final = [], set()
    if pairs and len(study) >= 2:
        window = study[:-1][-max(2 * len(pairs), math.ceil(len(study) * 0.2)):]
        final = set(window)
        pool = window[:-1] if len(window) > 1 else window
        best = sorted(pool, key=lambda k: (-capacity(plan, d(k)), k))
        chosen = []
        for k in best:
            if len(chosen) == len(pairs):
                break
            if all(abs((d(k) - d(c)).days) > 1 for c in chosen):
                chosen.append(k)
        mock_days = sorted(chosen)

    sessions = []
    queue = [dict(i) for i in orphans + list(work)]
    for k in dates:
        lim = limits[k]["limit"]
        if lim < MIN_CHUNK:
            continue
        rv = review_mins(lim) if had_learning else 0
        room = lim - used[k] - rv
        placed = False
        if k in mock_days and pairs:
            pair = pairs.pop(0)
            m = dict(pair[0])
            m["mins"] = min(m["mins"], capacity(plan, d(k)) - used[k] - rv)  # a test may use the whole day
            if m["mins"] >= MIN_CHUNK:
                sessions.append({**m, "date": k})
                used[k] += m["mins"]
                count[k] += 1
                room = 0
                placed = True
                if len(pair) > 1:
                    at = 0
                    while at < len(queue) and is_mock_review(queue[at]):
                        at += 1
                    queue.insert(at, dict(pair[1]))  # its review goes first on the next study day
        while queue and count[k] < MAX_PER_DAY and room >= MIN_CHUNK:
            it = queue[0]
            piece = min(it["mins"], room, MAX_CHUNK)
            if piece < it["mins"] and it["mins"] - piece < MIN_CHUNK:
                piece = it["mins"] - MIN_CHUNK
            if piece < MIN_CHUNK and piece != it["mins"]:
                break
            piece -= piece % 5 if piece != it["mins"] else 0
            sessions.append({**it, "date": k, "mins": piece})
            used[k] += piece
            count[k] += 1
            room -= piece
            placed = True
            it["mins"] -= piece
            if it["mins"] <= 0:
                queue.pop(0)
        if rv and (placed or used[k] == 0):
            label = "Quiz: today's due cards, weakest topics first" if k in final else "Quiz: today's due cards"
            sessions.append({"topic": None, "kind": "review", "text": label, "mins": rv, "date": k})
            used[k] += rv
        if placed:
            had_learning = True
    leftover = queue + [p for pr in pairs for p in pr]
    sessions.sort(key=lambda s: (s["date"], {"mock": 0, "learn": 1, "practice": 2, "review": 3}.get(s["kind"], 4)))
    relabel(sessions)
    return sessions, leftover, limits


def relabel(sessions):
    """Label a topic's learn (and practice) sessions "part k of n" in date order."""
    groups = {}
    for s in sorted(sessions, key=lambda s: s["date"]):
        if s["kind"] in ("learn", "practice") and s.get("topic"):
            s["text"] = PART.sub("", s["text"])
            groups.setdefault((s["topic"], s["kind"]), []).append(s)
    for g in groups.values():
        if len(g) > 1:
            for i, s in enumerate(g):
                s["text"] += f" (part {i + 1} of {len(g)})"


def number(plan, sessions, start_at=1):
    n = start_at
    for s in sessions:
        if not s.get("id"):
            s["id"] = f"s{n}"
            n += 1
        s.setdefault("done", False)
    return sessions


def summarize(plan, sessions, leftover, limits):
    planned = sum(s["mins"] for s in sessions)
    cap = sum(v["limit"] for v in limits.values())
    short = sum(i["mins"] for i in leftover)
    learn_dates = [s["date"] for s in sessions if s["kind"] in ("learn", "practice")]
    out = {"study_days": sum(1 for v in limits.values() if v["limit"] >= MIN_CHUNK),
           "planned_mins": planned, "room_mins": cap, "learn_ends": max(learn_dates) if learn_dates else None,
           "fits": not leftover, "shortfall_mins": short, "suggest": []}
    if leftover:
        days = max(1, out["study_days"])
        extra = math.ceil(short / days / FILL / 5) * 5
        out["suggest"].append(f"Add about {extra} minutes a day on study days")
        end = end_if_unchanged(plan)
        if end:
            out["suggest"].append(f"Or move the deadline to {end}")
        out["suggest"].append("Or cut scope: drop or shorten the lowest-priority topics")
    return out


def end_if_unchanged(plan):
    trial = json.loads(json.dumps(plan))
    deadline = d(plan["deadline"])
    for weeks in range(1, 53):
        trial["deadline"] = (deadline + dt.timedelta(weeks=weeks)).isoformat()
        trial["topics"] = json.loads(json.dumps(plan["topics"]))
        s, left, _ = place(trial, topic_items(trial), mock_items(trial), d(trial["start"]))
        if not left:
            return trial["deadline"]
    return None


def build(spec, today):
    plan = dict(spec)
    if not plan.get("goal") or not plan.get("deadline") or not plan.get("topics"):
        sys.exit("spec needs goal, deadline and topics")
    plan.setdefault("kind", "cert")
    plan.setdefault("start", today.isoformat())
    plan.setdefault("id", slug(plan["goal"]))
    plan["capacity"] = {**DEFAULT_CAP, **(plan.get("capacity") or {})}
    plan["topics"] = [dict(t) for t in plan["topics"]]
    if d(plan["deadline"]) <= d(plan["start"]):
        sys.exit("deadline must be after start")
    sessions, left, limits = place(plan, topic_items(plan), mock_items(plan), d(plan["start"]))
    plan["sessions"] = number(plan, sessions)
    plan["status"] = "active"
    plan["summary"] = summarize(plan, sessions, left, limits)
    plan["unplaced"] = left
    return plan


def check(plan):
    deadline = d(plan["deadline"])
    limits = day_limits(plan, d(plan["start"]), deadline - dt.timedelta(days=1))
    per = {}
    warn = []
    for s in plan.get("sessions", []):
        per.setdefault(s["date"], []).append(s)
        if s["mins"] > 120:
            warn.append(f"{s['id']} is {s['mins']} min: split it")
        if d(s["date"]) >= deadline:
            warn.append(f"{s['id']} is on or after the deadline")
    days = []
    for k, v in limits.items():
        ss = per.get(k, [])
        mins = sum(s["mins"] for s in ss)
        lim = capacity(plan, d(k)) if any(s["kind"] == "mock" for s in ss) else v["limit"]  # a test day may use it all
        row = {"date": k, "planned": mins, "limit": lim, "light": v["light"]}
        if mins > lim:
            row["over"] = mins - lim
            warn.append(f"{k} is {mins - lim} min over its {lim} min limit")
        if v["limit"] == 0 and ss:
            warn.append(f"{k} is a day off but has sessions")
        days.append(row)
    topics = {s.get("topic") for s in plan.get("sessions", [])}
    for t in plan.get("topics", []):
        if t.get("id") not in topics:
            warn.append(f"topic '{t['title']}' has no sessions")
    if plan.get("kind") in ("cert", "exam") and not any(s["kind"] == "mock" for s in plan.get("sessions", [])):
        warn.append("no practice test before the exam")
    return {"ok": not warn, "warnings": warn, "days": days}


def pace(plan):
    """Real minutes against planned, from sessions logged with "actual". Needs 3 to say anything."""
    rows = [s for s in plan.get("sessions", []) if s.get("done") and s["kind"] in ("learn", "practice")
            and isinstance(s.get("actual"), (int, float)) and s["actual"] > 0 and s.get("mins")]
    if len(rows) < 3:
        return None
    ratio = round(sum(s["actual"] for s in rows) / sum(s["mins"] for s in rows), 2)
    open_ = sum(s["mins"] for s in plan.get("sessions", []) if not s.get("done") and s["kind"] in ("learn", "practice"))
    return {"sessions": len(rows), "ratio": ratio, "extra_mins": round(open_ * (ratio - 1)),
            "advice": f"sessions take {ratio:g}x the plan: run replan --pace" if ratio >= 1.2 else
                      f"faster than planned ({ratio:g}x): replan --pace frees time for practice" if ratio <= 0.8 else "on pace"}


def status(plan, today):
    t = today.isoformat()
    ss = plan.get("sessions", [])
    work = [s for s in ss if s["kind"] != "review"]
    due = [s for s in work if s["date"] < t]
    behind = [s for s in due if not s.get("done")]
    done = [s for s in work if s.get("done")]
    lim = day_limits(plan, today, today).get(t, {"limit": 0})["limit"] if d(plan["deadline"]) > today else 0
    usual = max([v["limit"] for v in day_limits(plan, d(plan["start"]), d(plan["start"]) + dt.timedelta(days=6)).values()] or [60])
    behind_mins = sum(s["mins"] for s in behind)
    topics = []
    for tp in plan.get("topics", []):
        mine = [s for s in work if s.get("topic") == tp["id"]]
        topics.append({"id": tp["id"], "title": tp["title"], "done": sum(1 for s in mine if s.get("done")), "total": len(mine)})
    return {
        "goal": plan["goal"], "deadline": plan["deadline"], "days_left": (d(plan["deadline"]) - today).days,
        "done_sessions": len(done), "total_sessions": len(work),
        "done_mins": sum(s["mins"] for s in done), "total_mins": sum(s["mins"] for s in work),
        "pct": round(100 * len(done) / len(work)) if work else 0,
        "behind_sessions": len(behind), "behind_mins": behind_mins,
        "on_track": behind_mins <= usual,
        "advice": ("on track" if behind_mins == 0 else
                   "slightly behind: catch up this week" if behind_mins <= usual else
                   "behind: run replan to move missed sessions forward"),
        "today": [s for s in ss if s["date"] == t], "today_limit": lim,
        "overdue": sorted(behind, key=lambda s: s["date"])[:3],
        "topics": topics, "pace": pace(plan),
    }


def merge(items):
    """Join consecutive open pieces of the same topic and kind back into one item before re-placing."""
    out = []
    for it in items:
        if out and it.get("topic") and (out[-1].get("topic"), out[-1]["kind"]) == (it.get("topic"), it["kind"]):
            out[-1]["mins"] += it["mins"]
        else:
            out.append(dict(it))
    return out


def replan(plan, today, scale=1.0):
    """Keep what is done; drop missed quizzes (the card queue covers them); re-place every other open session from today."""
    t = today.isoformat()
    first = max(today, d(plan["start"])) if plan.get("start") else today
    ss = plan.get("sessions", [])
    done = [s for s in ss if s.get("done")]
    todo = [dict(s) for s in ss if not s.get("done") and s["kind"] != "review"]
    todo.sort(key=lambda s: (s["date"], int(re.sub(r"\D", "", s.get("id", "0")) or 0)))
    work = [s for s in todo if s["kind"] != "mock" and not is_mock_review(s)]
    mocks = [s for s in todo if s["kind"] == "mock" or is_mock_review(s)]
    moved = sum(1 for s in todo if s["date"] < t)
    for s in todo:
        s.pop("date", None)
        s.pop("id", None)
        s["text"] = PART.sub("", s["text"])
    work = merge(work)
    if scale != 1:
        for s in work:
            s["mins"] = max(MIN_CHUNK, round(s["mins"] * scale / 5) * 5)
    new, left, limits = place(plan, work, mocks, first, done_sessions=done)
    for s in new:
        if s["kind"] == "review":
            s.pop("id", None)
    top = max([int(re.sub(r"\D", "", s.get("id", "0")) or 0) for s in ss] or [0])
    out = dict(plan)
    relabel(done + new)
    out["sessions"] = sorted(done + number(plan, new, top + 1), key=lambda s: (s["date"], int(re.sub(r"\D", "", s["id"]) or 0)))
    out["unplaced"] = left
    out["summary"] = summarize(plan, new, left, limits)
    out["moved"] = moved
    out["dropped_reviews"] = sum(1 for s in ss if s["kind"] == "review" and not s.get("done") and s["date"] < t)
    return out


def ready(plan, today):
    """Readiness from practice-test scores: the last two against pass_score + 5% of the scale as margin."""
    target = float(plan.get("pass_score") or 70)
    lo, hi = plan.get("scale") or (0, 100)
    margin, u = round((hi - lo) * 0.05, 1), "%" if (lo, hi) == (0, 100) else ""
    scored = sorted((s for s in plan.get("sessions", []) if s["kind"] == "mock" and s.get("done") and isinstance(s.get("score"), (int, float))),
                    key=lambda s: s.get("doneAt") or s["date"])
    left = (d(plan["deadline"]) - today).days
    open_mocks = [s for s in plan.get("sessions", []) if s["kind"] == "mock" and not s.get("done")]
    out = {"pass_score": target, "scores": [{"date": (s.get("doneAt") or s["date"])[:10], "score": s["score"]} for s in scored],
           "days_left": left, "mocks_left": len(open_mocks)}
    if not scored:
        out.update(call="unknown", why="No practice-test score yet." + (f" First one is on {open_mocks[0]['date']}." if open_mocks else " Add one: it's the best predictor."))
        return out
    last = [s["score"] for s in scored[-2:]]
    trend = round(scored[-1]["score"] - scored[-2]["score"], 1) if len(scored) >= 2 else None
    out["trend"] = trend
    if min(last) >= target + margin:
        out.update(call="ready", why=f"Last {'two scores' if len(last) == 2 else 'score'} {', '.join(f'{x:g}{u}' for x in last)} clear the {target:g}{u} pass mark with margin.")
    elif last[-1] >= target:
        out.update(call="almost", why=f"{last[-1]:g}{u} passes, but " + (f"the test before was {last[0]:g}{u}" if last[-1] >= target + margin else f"with under {margin:g} points of margin")
                   + f"; one more test at {target + margin:g}{u} or above makes it safe.")
    else:
        gap = round(target + margin - last[-1], 1)
        out.update(call="not-yet", why=f"{last[-1]:g}{u} is {gap:g} points short of a safe {target + margin:g}{u}.")
        if left <= 10:
            out["consider"] = "The exam is close; if it can be moved, a 1-2 week delay usually costs less than a retake."
    return out


def week(plan, today):
    mon = today - dt.timedelta(days=today.weekday())
    def span(a):
        b = a + dt.timedelta(days=6)
        ss = [s for s in plan.get("sessions", []) if a.isoformat() <= s["date"] <= b.isoformat() and s["kind"] != "review"]
        return {"from": a.isoformat(), "to": b.isoformat(), "planned_mins": sum(s["mins"] for s in ss),
                "done_mins": sum(s["mins"] for s in ss if s.get("done")), "sessions": len(ss), "done": sum(1 for s in ss if s.get("done"))}
    extra = [s for s in plan.get("sessions", []) if s.get("done") and s.get("unplanned") and mon.isoformat() <= s["date"] <= today.isoformat()]
    this = span(mon)
    this["unplanned_mins"] = sum(s["mins"] for s in extra)
    return {"this_week": this, "last_week": span(mon - dt.timedelta(days=7)), "next_week": span(mon + dt.timedelta(days=7))}


def ics(plan):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//study-planner//EN", "CALSCALE:GREGORIAN"]
    esc = lambda t: re.sub(r"([,;\\])", r"\\\1", str(t))
    by_day = {}
    for s in plan.get("sessions", []):
        if not s.get("done"):
            by_day.setdefault(s["date"], []).append(s)
    titles = {t["id"]: t["title"] for t in plan.get("topics", [])}
    for day, ss in sorted(by_day.items()):
        mins = sum(x["mins"] for x in ss)
        main = next((x for x in ss if x["kind"] != "review"), ss[0])
        title = f"Study {mins} min: " + (titles.get(main.get("topic")) or main["text"])
        desc = "\\n".join(esc(f"{x['mins']} min {x['text']}") for x in ss)
        nxt = (d(day) + dt.timedelta(days=1)).isoformat().replace("-", "")
        lines += ["BEGIN:VEVENT", f"UID:{plan.get('id', 'plan')}-{day}@study-planner", f"DTSTAMP:{day.replace('-', '')}T000000Z",
                  f"DTSTART;VALUE=DATE:{day.replace('-', '')}", f"DTEND;VALUE=DATE:{nxt}", f"SUMMARY:{esc(title)}",
                  f"DESCRIPTION:{desc}", "END:VEVENT"]
    dl = plan["deadline"]
    lines += ["BEGIN:VEVENT", f"UID:{plan.get('id', 'plan')}-deadline@study-planner", f"DTSTAMP:{dl.replace('-', '')}T000000Z",
              f"DTSTART;VALUE=DATE:{dl.replace('-', '')}", f"SUMMARY:{esc(plan['goal'])}", "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lines) + "\r\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "check", "status", "replan", "ready", "week", "ics"])
    ap.add_argument("file")
    ap.add_argument("--today")
    ap.add_argument("--out")
    ap.add_argument("--pace", action="store_true", help="replan: resize what's left by the real pace")
    a = ap.parse_args()
    today = d(a.today) if a.today else dt.date.today()
    data = json.load(sys.stdin if a.file == "-" else open(a.file))
    if a.cmd == "build":
        out = build(data, today)
    elif a.cmd == "check":
        out = check(data)
    elif a.cmd == "status":
        out = status(data, today)
    elif a.cmd == "ready":
        out = ready(data, today)
    elif a.cmd == "week":
        out = week(data, today)
    elif a.cmd == "ics":
        with open(a.out or "study.ics", "w", encoding="utf-8", newline="") as f:
            f.write(ics(data))
        print(json.dumps({"wrote": a.out or "study.ics"}))
        return
    else:
        p = pace(data) if a.pace else None
        out = replan(data, today, p["ratio"] if p else 1.0)
        if a.pace:
            out["pace"] = p or "log real minutes on at least 3 sessions first"
    json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
