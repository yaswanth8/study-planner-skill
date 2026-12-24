"""Run with: python3 -m unittest discover tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "study-planner", "scripts")
F = os.path.join(ROOT, "evals", "files")


def run(script, *args, stdin=None):
    r = subprocess.run([sys.executable, os.path.join(S, script), *args], input=stdin, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def write(t, name, data):
    p = os.path.join(t, name)
    with open(p, "w") as f:
        json.dump(data, f)
    return p


class Build(unittest.TestCase):
    def setUp(self):
        self.plan = run("plan.py", "build", os.path.join(F, "aws-spec.json"))

    def test_fits_and_checks_clean(self):
        self.assertTrue(self.plan["summary"]["fits"], self.plan["summary"])
        with tempfile.TemporaryDirectory() as t:
            chk = run("plan.py", "check", write(t, "p.json", self.plan))
        self.assertEqual(chk["warnings"], [])

    def test_rules(self):
        ss = self.plan["sessions"]
        self.assertTrue(all(s["date"] < "2027-02-14" for s in ss))
        sundays = {"2026-12-13", "2026-12-20", "2027-01-03"}
        self.assertFalse([s for s in ss if s["date"] in sundays], "Sunday is a day off")
        work = [s for s in ss if s["kind"] in ("learn", "practice")]
        self.assertTrue(all(20 <= s["mins"] <= 60 for s in work if s.get("topic")))
        mocks = [s for s in ss if s["kind"] == "mock"]
        self.assertEqual(len(mocks), 2)
        self.assertFalse([s for s in ss if s["date"] == "2027-02-13" and s["kind"] != "review"], "the day before is quiz only")
        self.assertEqual(len({s["id"] for s in ss}), len(ss))
        # first day has no quiz (nothing learned yet), later study days do
        first = [s for s in ss if s["date"] == "2026-12-07"]
        self.assertFalse([s for s in first if s["kind"] == "review"])
        self.assertTrue([s for s in ss if s["date"] == "2026-12-08" and s["kind"] == "review"])

    def test_mock_review_follows_its_test(self):
        ss = self.plan["sessions"]
        for k in (1, 2):
            test = next(s for s in ss if s["kind"] == "mock" and f" {k} of " in s["text"])
            rev = next(s for s in ss if s["text"].startswith(f"Go through every miss from test {k}"))
            self.assertGreater(rev["date"], test["date"])

    def test_shortfall_suggests(self):
        with open(os.path.join(F, "aws-spec.json")) as f:
            spec = json.load(f)
        spec["deadline"] = "2027-01-10"
        with tempfile.TemporaryDirectory() as t:
            p = run("plan.py", "build", write(t, "s.json", spec))
        self.assertFalse(p["summary"]["fits"])
        self.assertGreater(p["summary"]["shortfall_mins"], 0)
        self.assertTrue(any("deadline" in x for x in p["summary"]["suggest"]))


class Track(unittest.TestCase):
    def test_status_and_replan(self):
        plan = run("plan.py", "build", os.path.join(F, "aws-spec.json"))
        for s in plan["sessions"]:
            if s["date"] < "2026-12-14":
                s["done"] = True
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "p.json", plan)
            st = run("plan.py", "status", p, "--today", "2026-12-21")
            self.assertFalse(st["on_track"])
            self.assertGreater(st["behind_mins"], 0)
            self.assertLessEqual(len(st["overdue"]), 3)
            new = run("plan.py", "replan", p, "--today", "2026-12-21")
            chk = run("plan.py", "check", write(t, "n.json", new))
        open_past = [s for s in new["sessions"] if s["date"] < "2026-12-21" and not s.get("done")]
        self.assertEqual(open_past, [])
        self.assertGreater(new["moved"], 0)
        self.assertEqual(len({s["id"] for s in new["sessions"]}), len(new["sessions"]))
        before = sum(s["mins"] for s in plan["sessions"] if s["kind"] in ("learn", "practice", "mock"))
        after = sum(s["mins"] for s in new["sessions"] if s["kind"] in ("learn", "practice", "mock")) + sum(i["mins"] for i in new["unplaced"])
        self.assertLessEqual(abs(before - after), 120)  # mocks may shrink to fit a day; nothing else is lost
        self.assertEqual([w for w in chk["warnings"] if "over" in w], [])



class NewInV11(unittest.TestCase):
    def plan(self):
        return run("plan.py", "build", os.path.join(F, "aws-spec.json"))

    def test_readiness_from_mock_scores(self):
        plan = dict(self.plan(), pass_score=72)
        mocks = [x for x in plan["sessions"] if x["kind"] == "mock"]
        self.assertGreaterEqual(len(mocks), 2)
        with tempfile.TemporaryDirectory() as t:
            r = run("plan.py", "ready", write(t, "p.json", plan), "--today", "2026-12-21")
            self.assertEqual(r["call"], "unknown")
            mocks[0].update(done=True, score=68, doneAt="2027-01-20")
            r = run("plan.py", "ready", write(t, "p.json", plan), "--today", plan["deadline"])
            self.assertEqual(r["call"], "not-yet")
            self.assertIn("consider", r)
            mocks[1].update(done=True, score=81, doneAt="2027-01-27")
            r = run("plan.py", "ready", write(t, "p.json", plan), "--today", "2027-01-28")
            self.assertEqual((r["call"], r["trend"]), ("almost", 13))
            mocks[0]["score"] = 79
            self.assertEqual(run("plan.py", "ready", write(t, "p.json", plan), "--today", "2027-01-28")["call"], "ready")

    def test_week_and_ics(self):
        plan = self.plan()
        first = plan["sessions"][0]["date"]
        for x in plan["sessions"]:
            if x["date"] == first:
                x["done"] = True
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "p.json", plan)
            w = run("plan.py", "week", p, "--today", first)
            self.assertGreater(w["this_week"]["planned_mins"], 0)
            self.assertGreater(w["this_week"]["done_mins"], 0)
            self.assertGreater(w["next_week"]["sessions"], 0)
            out = os.path.join(t, "s.ics")
            run("plan.py", "ics", p, "--out", out)
            with open(out) as f:
                text = f.read()
        self.assertIn("BEGIN:VCALENDAR", text)
        self.assertNotIn(f"DTSTART;VALUE=DATE:{first.replace('-', '')}", text)  # done days are left out
        self.assertIn("SUMMARY:Study ", text)

class Cards(unittest.TestCase):
    def test_add_dedupes(self):
        new = [{"topic": "t1", "q": "What does an IAM role give EC2?", "a": "Temporary credentials"},
               {"topic": "t1", "q": "what does an IAM role give EC2??", "a": "dup"},
               {"topic": "t2", "q": "", "a": "x"}]
        with tempfile.TemporaryDirectory() as t:
            out = run("srs.py", "add", write(t, "n.json", new), "--plan", "aws-saa", "--today", "2026-12-08")
        self.assertEqual([d["id"] for d in out["docs"]], ["aws-saa-t1-1"])
        self.assertEqual(len(out["duplicates"]), 1)
        self.assertEqual(out["docs"][0]["data"]["due"], "2026-12-08")

    def test_grade_schedule(self):
        cards = [{"id": c, "plan": "p", "topic": "t1", "q": c, "a": "a", "box": b, "due": "2026-12-08"}
                 for c, b in (("a", 2), ("b", 2), ("c", 2), ("d", 2))]
        grades = [{"id": "a", "grade": "again"}, {"id": "b", "grade": "hard"}, {"id": "c", "grade": "good"}, {"id": "d", "grade": "easy"}]
        with tempfile.TemporaryDirectory() as t:
            c, g = write(t, "c.json", cards), write(t, "g.json", grades)
            out = run("srs.py", "grade", c, g, "--today", "2026-12-08")
            near = run("srs.py", "grade", c, g, "--today", "2026-12-08", "--deadline", "2026-12-14")
        got = {d["id"]: (d["data"]["box"], d["data"]["due"]) for d in out["docs"]}
        self.assertEqual(got, {"a": (1, "2026-12-09"), "b": (2, "2026-12-09"), "c": (3, "2026-12-15"), "d": (4, "2026-12-22")})
        self.assertEqual(out["score"], "3/4")
        self.assertTrue(all(d["data"]["due"] <= "2026-12-11" for d in near["docs"]), "capped at half the days left")

    def test_due_and_stats(self):
        cards = [{"id": "x", "plan": "p", "topic": "t1", "due": "2026-12-01", "box": 1, "hist": [{"d": "2026-12-07", "g": "again"}, {"d": "2026-12-06", "g": "again"}, {"d": "2026-12-05", "g": "good"}]},
                 {"id": "y", "plan": "p", "topic": "t2", "due": "2026-12-08", "box": 3, "hist": [{"d": "2026-12-07", "g": "good"}]},
                 {"id": "z", "plan": "p", "topic": "t2", "due": "2026-12-20", "box": 4},
                 {"id": "o", "plan": "other", "topic": "t1", "due": "2026-12-01"}]
        with tempfile.TemporaryDirectory() as t:
            c = write(t, "c.json", cards)
            due = run("srs.py", "due", c, "--plan", "p", "--today", "2026-12-08")
            st = run("srs.py", "stats", c, "--plan", "p", "--today", "2026-12-08")
        self.assertEqual([x["id"] for x in due["cards"]], ["x", "y"])
        self.assertEqual(st["weak"], ["t1"])
        self.assertEqual(st["quiz_streak"], 3)
        self.assertEqual(st["mature"], 1)


class Digest(unittest.TestCase):
    PLAN = {"id": "aws", "topics": [{"id": "t1", "title": "IAM and security"}, {"id": "t2", "title": "VPC networking"}],
            "sessions": [{"date": "2026-12-16", "topic": "t2"}, {"date": "2026-12-20", "topic": "t1"}]}

    def test_add_cleans_and_dedupes(self):
        with tempfile.TemporaryDirectory() as t:
            new = [{"url": "https://www.youtube.com/watch?v=abc&utm_source=x&t=40", "title": "VPC deep dive", "mins": 25},
                   "https://arxiv.org/abs/1234.5678?utm_campaign=y#sec2", {"url": "youtu.be/abc", "title": "same video"}]
            existing = [{"id": "old", "url": "https://arxiv.org/abs/1234.5678/"}]
            out = run("digest.py", "add", write(t, "n.json", new), "--existing", write(t, "e.json", existing),
                      "--plan", write(t, "p.json", self.PLAN), "--today", "2026-12-15")
        self.assertEqual(len(out["docs"]), 1)
        v = out["docs"][0]["data"]
        self.assertEqual((v["url"], v["type"], v["topic"], v["status"]), ("https://youtube.com/watch?v=abc", "video", "t2", "saved"))
        self.assertEqual(sorted(x["why"] for x in out["skipped"]), ["already saved", "already saved"])

    def test_digest_next_and_stale(self):
        links = [{"id": "a", "url": "https://a.com", "title": "IAM policies", "topic": "t1", "mins": 10, "added": "2026-12-10", "status": "saved"},
                 {"id": "b", "url": "https://b.com", "title": "VPC peering", "topic": "t2", "mins": 40, "added": "2026-12-12", "status": "saved"},
                 {"id": "c", "url": "https://c.com", "title": "Old blog", "added": "2026-10-01", "status": "saved"},
                 {"id": "d", "url": "https://d.com", "title": "Subnets explained", "topic": "t2", "mins": 15, "status": "read",
                  "readAt": "2026-12-13", "takeaways": ["A subnet lives in one AZ"], "cards": ["x", "y"]},
                 {"id": "e", "url": "https://e.com", "title": "NAT gateways", "status": "read", "readAt": "2026-12-14"}]
        with tempfile.TemporaryDirectory() as t:
            r = run("digest.py", "digest", write(t, "l.json", links), "--plan", write(t, "p.json", self.PLAN), "--today", "2026-12-15")
            md = subprocess.run([sys.executable, os.path.join(S, "digest.py"), "digest", write(t, "l2.json", links), "--today", "2026-12-15", "--md"],
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual([x["id"] for x in r["next"]], ["b", "a", "c"])
        self.assertEqual([x["id"] for x in r["stale"]], ["c"])
        self.assertEqual((len(r["read"]), r["cardsMade"]), (2, 2))
        self.assertEqual([x["id"] for x in r["needsDigest"]], ["e"])
        self.assertIn("A subnet lives in one AZ", md)


class MistakesAndCram(unittest.TestCase):
    LOG = [{"date": "2026-12-14", "topic": "t1", "why": "knowledge", "q": "Default VPC limit?", "a": "5 per region"},
           {"date": "2026-12-14", "topic": "t1", "why": "misread", "q": "x", "a": "y"},
           {"date": "2026-11-25", "topic": "t2", "why": "time"},
           {"date": "2026-08-01", "topic": "t2", "why": "time"}]

    def test_mistakes(self):
        with tempfile.TemporaryDirectory() as t:
            r = run("srs.py", "mistakes", write(t, "m.json", self.LOG), "--today", "2026-12-15")
        self.assertEqual((r["misses"], r["exam_technique_share"]), (3, 67))
        self.assertEqual(r["topics"][0], {"topic": "t1", "misses": 2, "last14": 2, "before": 0})
        self.assertEqual([c["q"] for c in r["cards"]], ["Default VPC limit?"])

    def test_cram_splits_time_by_weakness(self):
        cards = [{"id": "a", "topic": "t1", "q": "q1", "a": "a1", "box": 1, "lapses": 3}, {"id": "b", "topic": "t2", "q": "q2", "a": "a2", "box": 2},
                 {"id": "c", "topic": "t3", "q": "q3", "a": "a3", "box": 5}]
        with tempfile.TemporaryDirectory() as t:
            r = run("srs.py", "cram", write(t, "c.json", cards), "--mins", "45", "--mistakes", write(t, "m.json", self.LOG), "--today", "2026-12-15")
        self.assertEqual([x["topic"] for x in r["topics"]], ["t1", "t2"])
        self.assertGreater(r["topics"][0]["mins"], r["topics"][1]["mins"])
        self.assertLessEqual(sum(x["mins"] for x in r["topics"]), 45)
        self.assertEqual(r["strong"], ["t3"])


class Frontmatter(unittest.TestCase):
    def test_description_can_be_uploaded(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "study-planner", "SKILL.md"), encoding="utf-8") as f:
            desc = next(l for l in f if l.startswith("description: "))[len("description: "):].strip()
        self.assertLessEqual(len(desc), 1024)
        self.assertNotIn(": ", desc)  # an unquoted colon breaks the YAML header
        self.assertNotRegex(desc, "[<>]")


if __name__ == "__main__":
    unittest.main()
