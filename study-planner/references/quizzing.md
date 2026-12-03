# Quiz cards and spaced repetition

## Writing cards

Make cards right after a topic's learn or practice session (the practice session says "add quiz cards for what you missed"), 5 to 10 per topic to start, more for what they got wrong.

Good cards:
- **One fact or idea per card.** "Which S3 class is cheapest for data read once a quarter?", not "Explain S3 storage classes".
- **Answer in one or two lines.** If the answer is a list of 6 things, make 6 cards or one card per contrast.
- **Ask the way the exam asks.** Scenarios for cert and design questions ("A team needs X with Y. Which service?"), "say it out loud in 60 seconds" prompts for interviews, both directions for vocabulary (es→en and en→es as separate cards).
- **Their own words** for anything they told you they got wrong, with the reason in the answer ("NACLs are stateless: you need the return rule").
- Never copy real exam questions or paid course questions word for word.

Card shape: `{"topic": "t2", "q": "...", "a": "..."}`. With code, `python3 scripts/srs.py add new.json --plan <plan-id> --existing cards.json` gives ids, sets them due today and skips duplicates.

## Running a quiz

1. Get the due cards: `python3 scripts/srs.py due cards.json --plan <id>` (overdue first, then the lowest box). At most 20 per sitting; say how many are left.
2. **Ask one card at a time** in chat. Wait for their answer. Never show the answer with the question.
3. Judge it like a fair examiner, then say the answer in one line and the grade:
   - **again**: wrong or blank.
   - **hard**: right but they hesitated, were partly right, or said so.
   - **good**: right.
   - **easy**: right, instant, and they say it was easy.
   They can overrule your grade; take theirs.
4. Re-ask the "again" cards once at the end of the sitting (that doesn't change the schedule again).
5. Save: `python3 scripts/srs.py grade cards.json grades.json --deadline <deadline>` and write the returned docs. Without code, apply the table below.
6. Close with one line: score, the weakest topic, the next due count ("8/10. VPC is your weakest. 6 cards due tomorrow.").

On the dashboard they can also run the quiz themselves: it flips each card and saves the grade with the same rules.

## The schedule (Leitner boxes)

| Grade | Box | Next review |
|---|---|---|
| again | back to 1 | tomorrow |
| hard | same (at least 1) | half the box's wait |
| good | up 1 | box wait |
| easy | up 2 | box wait |

Box waits: 1 → 1 day, 2 → 3, 3 → 7, 4 → 14, 5 → 30. Before a deadline, no wait is longer than half the days left, so every card is seen again before the exam. A card in box 4 or 5 counts as "known".

## Weak topics

`python3 scripts/srs.py stats cards.json --plan <id>` gives accuracy per topic over 30 days. A topic under 70% with at least 3 grades is **weak**: suggest one extra 20 to 30 minute practice session on it in the next 3 days (add it to the plan within that day's limit), and put its cards first in the final-stretch quizzes.
