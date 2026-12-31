# Changelog

## 1.4.0 (2026-12-31)
- **Days off**: `daysOff` keeps trips and holidays free and plans around them.
- **Real pace**: log how long sessions really take; `status` shows your pace and `replan --pace` resizes the rest.
- **Cards that never stick**: `srs.py leeches` finds cards forgotten three or more times and says how to rewrite each.
- **Exams not scored in percent**: `scale` for IELTS bands, GRE and similar in the readiness call.
- **Fixed**: replanning before the start date put sessions before it; a card missed and then passed in the same sitting counted as known.
- Shorter instructions; 6 back-test cases in `tests/test_backtest.py`, 1 new eval.

## 1.3.0 (2026-12-24)
- **Mistake log**: `srs.py mistakes` shows why practice questions go wrong (didn't know it, mixed up, misread, careless, time, guess), the fix for each, and turns real gaps into cards.
- **Cram plan**: `srs.py cram --mins 60` splits the last days over your weakest topics.
- Description shortened to fit the 1,024-character limit for uploads; shorter instructions.
- New tests, 1 new eval; README version line corrected.

## 1.2.0 (2026-12-15)
- **Learning digest from saved links**: new `scripts/digest.py`. `add` saves links (articles, videos, docs, papers, courses) without duplicates: it strips tracking parameters, normalizes YouTube links, guesses the type and matches each to a plan topic by title. `digest` reports what was read in the last week with its summary and takeaways, what still needs digesting, 3 links to read next for the topic the plan reaches next (shortest first), the unread backlog and links saved over 30 days ago.
- Digesting a link means a short summary, 2-4 takeaways and 2-4 quiz cards from them, so reading turns into spaced-repetition review. The weekly report can include the digest.
- The dashboard has a Reading list panel (unread links for the plan, next topic first, with Mark read).
- New `references/digest.md`; 2 new tests, 1 new eval.

## 1.1.0 (2026-12-10)
- **Exam readiness**: practice tests take a `score`; `plan.py ready` compares the last two with `pass_score` + 5 points and calls ready, almost, not-yet or unknown, with a reschedule hint inside 10 days.
- **Weekly report**: `plan.py week` gives planned vs done minutes for this and last week and next week's load.
- **Calendar file**: `plan.py ics --out study.ics` writes one event per open study day plus the exam day.
- SKILL.md tightened; 2 new tests, 2 new evals.

## 1.0.0 (2026-12-03)
- `/study-planner <goal>`: turns a certification, exam, interview or language goal with a date into a day-by-day schedule sized to 80% of the time you have, with a light day each week, practice tests in the final stretch and a quiz-only day before the deadline.
- Honest fit check: when the goal doesn't fit, it says by how much and offers more time, a later date or a smaller scope.
- Spaced-repetition quiz cards (Leitner boxes 1, 3, 7, 14, 30 days, capped so every card returns before the exam), quizzed one at a time in chat or on the dashboard.
- Private **Study Planner** dashboard artifact: countdown, on-track badge, today's sessions, a flip-card quiz, topic progress with quiz accuracy, the next 14 days and a streak grid.
- Progress and re-planning: on-track check, weak topics under 70%, and a re-plan that keeps done work and moves the rest forward.
- Scripts: `plan.py` (build, check, status, replan), `srs.py` (add, due, grade, stats), `check_update.py`. Tests in `tests/`, evals in `evals/`.
