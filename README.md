# Study planner: a Claude skill

Version 1.4.0 · [Changelog](CHANGELOG.md)

Tell Claude what you're preparing for and by when. It builds a day-by-day study schedule that fits the time you actually have, quizzes you with spaced-repetition flashcards so it sticks, and keeps a private **Study Planner** dashboard that shows whether you're on track.

```
/study-planner AWS Solutions Architect by Feb 14, about an hour on weeknights
/study-planner coding interviews in 6 weeks, 90 minutes a day
/study-planner Spanish for my trip in March, 30 minutes a day
/study-planner what should I study today?
/study-planner quiz me on VPC networking
/study-planner I lost a week, re-plan
```

You don't need to type the skill name: "make me a study plan for the GRE" or "quiz me" works too.

## What you get

```
Goal: Pass AWS SAA (cert) by Sat Feb 14 · done means 80%+ on two timed practice tests
Topics: IAM 5 h · VPC 7 h · EC2/ELB 4 h · S3 4 h · Databases 4 h · Decoupling 3 h · Resilient design 4 h

Mon Dec 7   - [ ] Learn IAM and security (part 1 of 5) 45m
Tue Dec 8   - [ ] Learn IAM and security (part 2 of 5) 35m  - [ ] Quiz: due cards 12m
...
Weeks 3–9: VPC to resilient design · practice tests Sat Jan 30 and Sat Feb 6 · Feb 13 quiz only

58 sessions · 44 h planned of your 51 h free · learning done by Feb 9.
```

- **Works around your life.** Give it your trip dates and it plans around them.
- **Learns your pace.** If 30-minute sessions take you 45, it re-plans with the truth.
- **Why you miss questions.** Logs wrong answers by reason, so you know whether to study more or slow down and read the question.
- **Last-days cram plan.** Splits the time you have over your weakest topics, nothing new.
- **Realistic by default.** It plans to 80% of the time you give it, keeps one light day a week and leaves the day before the exam for a quiz. If the goal doesn't fit, it says by how much and offers more time, a later date or a smaller scope.
- **Built for exams, interviews and languages.** Topics follow the official outline when there is one, weighted to where you're weakest. Timed practice tests or mock interviews land on your roomiest days in the final stretch, each followed by a review of the misses.
- **Spaced-repetition quizzes.** Short daily quizzes with flashcards made from your notes and your mistakes. Cards come back after 1, 3, 7, 14 and 30 days, and never later than halfway to your exam. Quiz in chat, one question at a time, or on the dashboard.
- **A private dashboard.** On plans with artifacts, one **Study Planner** page shows the countdown, whether you're on track, today's sessions to tick off, a flip-card quiz, progress and quiz accuracy per topic, the next 14 days and a streak grid. Nobody else can see it unless you share it.
- **Honest progress and easy re-planning.** "Am I on track?" gets the numbers and your weakest topic. Missed a week? It keeps what you've done and moves the rest forward without piling it onto today.
- **Am I ready?** Log your practice-test scores and it gives an honest call against the pass mark with a safety margin: ready, almost or not yet, and what to do next.
- **Learning digest from saved links.** Drop in articles, videos and docs you want to learn from. They're cleaned, de-duplicated and filed under the right topic; once you've read one you get a short summary, the key takeaways and quiz cards from them, plus a digest of what you read this week and what to read next.
- **Weekly report.** Minutes done against plan, quiz streak and accuracy, and next week's load in three lines.
- **Study sessions in your calendar.** A `.ics` file with every study day and the exam day.
- **Asks little.** At most the date and how much time you have, only when you didn't say.

Works on any Claude plan that has skills, including Free. Without a dashboard, the plan in chat is your copy and a one-line `STUDY | …` record lets you pick up later.

## Install

- **Claude.ai, any plan including Free**:
  1. Download [`dist/study-planner.zip`](dist/study-planner.zip).
  2. In Settings → Capabilities, turn on **Code execution and file creation** (called **Create and edit files** in newer layouts).
  3. Upload the zip in **Customize → Skills**.
- **Claude Code**: copy the `study-planner/` folder into `~/.claude/skills/`.

## Inside

```
study-planner/
├── SKILL.md                    the workflow: plan, today, quiz, progress, re-plan
├── assets/study-planner.html   the Study Planner dashboard (an artifact with a small private database)
├── scripts/plan.py             build, check, status and replan the day-by-day schedule
├── scripts/srs.py              quiz cards: add, due, grade (Leitner boxes), stats and weak topics
├── scripts/check_update.py     tells you when a newer version is on GitHub
├── VERSION                     the installed version
└── references/
    ├── planning.md             topics, hours and sizing rules (loaded when needed)
    ├── quizzing.md             writing good cards and running a quiz (loaded when needed)
    └── scheduling.md           daily study reminders (loaded when needed)
```

## Updates

Once per chat the skill reads this repo's `study-planner/VERSION` file (a few bytes). If a newer version is out, it adds one line to its reply with the download link; re-upload the new zip to update. Your plans and cards are never sent anywhere.

## Development

```
python3 -m unittest discover tests   # script tests
python3 tools/build.py               # rebuild dist/ after any change in study-planner/
python3 tools/build.py --check       # CI: VERSION, SKILL.md, CHANGELOG and dist agree
```

`evals/evals.json` holds test prompts and checks for comparing the skill against plain Claude.

To release: bump `study-planner/VERSION` and the `Version:` line in `SKILL.md`, add a CHANGELOG entry, run `tools/build.py`, and push.

Not affiliated with any exam or certification body. Quiz cards are written from your own notes and topics, never copied from real exams.
