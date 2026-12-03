# Building a study plan

Read this before the first plan in a conversation.

## 1. The goal, made concrete

Every plan has one goal, a **deadline** (the exam, the interview, the trip) and a **done_means** you can check: "80%+ on two full practice tests", "solve 2 medium problems in 45 minutes, out loud", "hold a 10-minute conversation about my day". Pick `kind`:

| kind | Examples | Final stretch |
|---|---|---|
| `cert` | AWS SAA, CompTIA Security+, PMP, CKA | 2 full timed practice tests |
| `exam` | GRE, GMAT, IELTS, a university final | 2 full timed practice tests |
| `interview` | coding interviews, system design, behavioral | 2 mock interviews, out loud |
| `language` | Spanish for a trip, JLPT N5 | 1 speaking and listening test |
| `skill` | learn SQL, learn React | 1 small project or test |

No deadline given? Suggest one from the total hours (section 3) and the time they have, and say it in one line.

## 2. Topics

Break the goal into **5 to 12 topics**, in the order they should be learned (foundations first). Use the official exam outline when one exists: certification bodies publish domains and weightings. Search for it only if you aren't sure of the current version, and give heavier domains more hours.

| Goal | Topics (hours) |
|---|---|
| AWS Solutions Architect Associate, from some AWS experience | IAM and security (5), VPC networking (6), EC2, ELB, Auto Scaling (5), S3 and storage (4), Databases: RDS, DynamoDB (4), Decoupling: SQS, SNS, EventBridge (3), Resilient and cost-optimized design (4) ≈ 31 h |
| Coding interviews in 6 weeks, rusty | Arrays and hashing (4), Two pointers and sliding window (4), Stacks and queues (3), Trees and BFS/DFS (6), Graphs (5), Heaps (3), Binary search (3), Dynamic programming (7), Behavioral stories (3) ≈ 38 h |
| Conversational Spanish for a trip, beginner | Sounds and greetings (3), Present tense, everyday verbs (6), Numbers, time, prices (3), Food and ordering (4), Directions and travel (4), Past tense basics (5), Listening practice (5) ≈ 30 h |

**Hours per topic** include learning and practice (the planner splits it: 75% learn, 25% practice). Rough totals, adjust to their starting level: an associate cloud cert 30 to 50 h; a professional cert 60 to 100 h; interview prep 30 to 60 h; a beginner language for travel 30 to 40 h; GRE 60 to 100 h. Beginners add 30 to 50%; people who use it at work subtract 20 to 30%.

Each topic has an `id` (`t1`, `t2`, ...) and a `title`. Keep titles short: they appear on every session and card.

## 3. Time

Ask once for **hours a day and days off** if the request doesn't say. Default when they don't answer: 1 hour on weekdays, 2 hours on Saturday, Sunday off. Store as minutes per weekday in `capacity`.

The planner fills **80%** of that time; every 7th day from the start is light (half), and the day before the deadline is quiz-only. A practice test may use a whole day's time. Learning sessions are 20 to 60 minutes; at most 3 sessions a day plus the quiz.

## 4. Build and check

```
python3 scripts/plan.py build spec.json > plan.json
python3 scripts/plan.py check plan.json
```

`build` returns the plan with `sessions` and a `summary`. If `summary.fits` is false, **don't hide it**: show the shortfall and the `suggest` options (more minutes a day, a later deadline, or a smaller scope) and let them choose; meanwhile show the plan as it stands, with the unplaced topics named.

Without code, apply the same rules by hand: list the study days, take 80% of each, put a 10 to 15 minute quiz on each study day after the first, place learn then practice per topic in order, and save the last 15 to 20% of the days for practice tests and weak topics.

## 5. Show it

One compact message: goal, deadline and done_means on one line; the topics with hours; then the **first two weeks** day by day; then one line for the rest ("Weeks 3 to 6: EC2 to resilient design; practice tests on Jan 30 and Feb 6"). End with the totals line, e.g. "56 sessions · 44 h planned of 51 h free · learning done by Feb 9." Never dump 60 days of sessions in chat: the dashboard has the full calendar.
