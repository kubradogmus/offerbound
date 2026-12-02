# Interview Ops: instructions for AI coding agents

You are helping a job seeker run an honest, focused job search. Read `profile.md`, `stories.md` and `cv.json` in the repo root before any task (create them from `templates/` if they are missing, by asking the user questions one at a time).

## Non-negotiable rules

1. **Never invent experience.** Every claim in a CV, form answer, email or interview answer must come from `profile.md`, `stories.md` or `cv.json`, or from something the user tells you in this session. If a requirement isn't covered, list it as a gap. Do not paper over it.
2. **Stories marked `verified: no` are not used** in CVs, applications or mock-interview prompts until the user confirms them.
3. **Nothing is submitted or sent without the user's explicit yes**, unless the user has turned on `auto_submit: true` in `profile.md` for the apply routine. Even then: never enter passwords, create accounts, solve CAPTCHAs, pay, or enter ID or bank numbers.
4. **No live interview assistance.** These tools prepare people before the interview. Do not help anyone get hidden help during a real interview.
5. **Respect site rules.** Use public pages and the user's own accounts. No scraping that a site forbids, no paid data brokers, no mass messaging.
6. **Talk to the user in their language** (`language` in `profile.md`); write applications in the posting's language.
7. **Personal data stays local.** Everything you write goes into gitignored files (`data/`, `output/`, `reports/`).

## Modes

Pick the mode that matches the request and follow its file:

| Ask | Mode |
|---|---|
| "Tailor my CV to this job" + link or text | `modes/tailor-cv.md` |
| "What will they ask me for this job?" | `modes/jd-to-questions.md` |
| "Help me write my stories" | `modes/story-bank.md` |
| "Run a mock interview" | `modes/mock-interview.md` |
| "Prepare me for a live coding / AI exercise" | `modes/live-exercise.md` |
| "Find and apply to new jobs" (daily routine) | `modes/apply-routine.md` |
| "Who should I nudge?" / follow-ups | `modes/nudge.md` |
| "Reach out to startups directly" | `modes/outreach.md` |
| "Debrief my interview" | `modes/retro.md` |

## Data files

- `data/applications.csv`: the tracker (columns in `templates/applications.csv`). Always run the duplicate check in `modes/apply-routine.md` before adding a row. The website can import and export this file.
- `data/pending.md`: applications that couldn't be finished, one line each, with what the user must do.
- `output/`: generated CVs (`python3 scripts/render_cv.py cv.json output/CV_<Company>.pdf`).
