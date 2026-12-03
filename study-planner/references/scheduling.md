# Daily reminders (optional)

Offer once, in one line, after the first saved plan: "Want a short reminder each study morning with today's sessions and quiz?" Set up only on a yes, and only if the session has a scheduler. Look for the tools with ToolSearch before deciding none exists.

## The prompt

Each study day, at the time they pick (default 7:30 AM local):
```
Study planner check-in: use the study-planner skill to show today's sessions and how many
quiz cards are due for my plan "<goal>" on my Study Planner dashboard (<dashboard URL>).
If I'm behind, offer to re-plan. Keep it to a few lines.
```

The dashboard URL must be in the prompt: each scheduled run starts fresh.

A weekly line is optional too (Sunday evening): "Use the study-planner skill: how did my study week go on <dashboard URL>? Numbers, weakest topic, and the plan for next week."

## Pick a scheduler

| Environment | Tool | Notes |
|---|---|---|
| Claude Code on the web / cloud sessions | `create_trigger` (claude-code-remote) | Cron routine; each run is a new session. |
| Claude Code CLI or desktop | `CronCreate`, or the app's scheduled tasks | Runs while the app or machine is on. |
| Claude.ai / Cowork with scheduled tasks | the scheduled-task tool or Schedule button | Same prompt. |
| None | Tell the user | "Say 'what's on today' or 'quiz me' any time." |

Cron (local time): weekdays at 7:27 `27 7 * * 1-5`, or only their study days. Use an odd minute so runs don't all start on the hour. Say the times in the user's time zone; if unknown and the scheduler needs one, use UTC and say so.

Before creating, list existing jobs (`list_triggers`, `CronList`) and reuse one that already runs the study planner. After the deadline, offer to delete it.
