# Changelog

## 1.0.0 (2026-12-03)
- `/study-planner <goal>`: turns a certification, exam, interview or language goal with a date into a day-by-day schedule sized to 80% of the time you have, with a light day each week, practice tests in the final stretch and a quiz-only day before the deadline.
- Honest fit check: when the goal doesn't fit, it says by how much and offers more time, a later date or a smaller scope.
- Spaced-repetition quiz cards (Leitner boxes 1, 3, 7, 14, 30 days, capped so every card returns before the exam), quizzed one at a time in chat or on the dashboard.
- Private **Study Planner** dashboard artifact: countdown, on-track badge, today's sessions, a flip-card quiz, topic progress with quiz accuracy, the next 14 days and a streak grid.
- Progress and re-planning: on-track check, weak topics under 70%, and a re-plan that keeps done work and moves the rest forward.
- Scripts: `plan.py` (build, check, status, replan), `srs.py` (add, due, grade, stats), `check_update.py`. Tests in `tests/`, evals in `evals/`.
