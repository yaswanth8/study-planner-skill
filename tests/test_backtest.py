"""Back-test: everyday cases the 1.3.0 release got wrong, plus the commands added in 1.4.0."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(os.environ.get("SKILL_ROOT") or Path(__file__).resolve().parent.parent)
SCRIPTS = ROOT / "study-planner" / "scripts"


def run(script, *args, stdin=None, **files):
    """Run a script in a fresh folder holding `files` (name__ext=content); return its text."""
    with tempfile.TemporaryDirectory() as d:
        for name, content in files.items():
            text = content if isinstance(content, str) else json.dumps(content)
            (Path(d) / name.replace("__", ".")).write_text(text)
        r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], cwd=d, input=stdin,
                           capture_output=True, text=True)
        out = r.stdout + "".join(p.read_text() for p in Path(d).glob("*.ics"))
        return out if r.returncode in (0, 1) and out else out + r.stderr


def data(*args, **kw):
    return json.loads(run(*args, **kw))


SPEC = {"goal": "Pass AWS SAA", "kind": "cert", "deadline": "2027-02-14", "start": "2027-01-04",
        "daysOff": ["2027-01-06", {"from": "2027-01-16", "to": "2027-01-18"}],
        "topics": [{"title": "IAM", "hours": 5}, {"title": "VPC", "hours": 6}, {"title": "S3", "hours": 4}]}


class Plans(unittest.TestCase):
    def setUp(self):
        self.plan = data("plan.py", "build", "spec.json", "--today", "2026-12-31", spec__json=SPEC)

    def test_nothing_is_planned_on_a_day_off(self):
        off = {"2027-01-06", "2027-01-16", "2027-01-17", "2027-01-18"}
        self.assertFalse(off & {s["date"] for s in self.plan["sessions"]})

    def test_replan_before_the_start_keeps_the_start(self):
        r = data("plan.py", "replan", "p.json", "--today", "2026-12-31", p__json=self.plan)
        self.assertGreaterEqual(min(s["date"] for s in r["sessions"]), "2027-01-04")

    def test_ielts_band_scores(self):
        self.plan.update(pass_score=7, scale=[0, 9])
        for s, score in zip([s for s in self.plan["sessions"] if s["kind"] == "mock"], (7.5, 8)):
            s.update(done=True, score=score, doneAt=s["date"])
        self.assertEqual(data("plan.py", "ready", "p.json", "--today", "2027-02-13", p__json=self.plan)["call"], "ready")

    def test_pace_from_real_minutes(self):
        for s in [s for s in self.plan["sessions"] if s["kind"] == "learn"][:4]:
            s.update(done=True, actual=round(s["mins"] * 1.5))
        r = data("plan.py", "status", "p.json", "--today", "2027-01-12", p__json=self.plan)
        self.assertGreater(r["pace"]["ratio"], 1.4)


class Cards(unittest.TestCase):
    CARD = [{"id": "a", "q": "q", "a": "one, two, three, four", "box": 2, "lapses": 3, "plan": "p"}]

    def test_a_card_missed_then_passed_in_one_sitting_was_missed(self):
        r = data("srs.py", "grade", "c.json", "g.json", "--today", "2027-01-04", c__json=self.CARD,
                 g__json=[{"id": "a", "grade": "again"}, {"id": "a", "grade": "good"}])
        self.assertEqual(r["score"], "0/1")

    def test_leeches(self):
        self.assertIn("split it", run("srs.py", "leeches", "c.json", c__json=self.CARD))


if __name__ == "__main__":
    unittest.main()
