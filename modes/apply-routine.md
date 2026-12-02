# Mode: daily apply routine

Finds new roles, filters them against the user's rules, removes duplicates, prepares (and optionally submits) applications, and keeps the tracker honest. Designed to run as a scheduled task in an AI CLI that has browser and email access.

## Settings (from `profile.md`)
- `targets`: role families in priority order (e.g. "DevOps / SRE / Platform, mid-level" then "Technical support")
- `skip`: rules for roles to ignore (seniority, stack, location, language)
- `sources`: job-alert emails, job boards, LinkedIn searches
- `cv_by_role`: which CV file to use for which role family
- `auto_submit`: how far the routine goes, chosen by the user:
  - `off` (default): prepare everything and stop before the submit button.
  - `selected`: new matches go to `data/queue.csv` with `apply` empty. The user marks the ones they want with `yes` (in the file or on the website's Job queue). On the next run, every `yes` row is applied to automatically and moved to the tracker; `no` rows are archived.
  - `all`: apply automatically to every role that passes the filters and the duplicate check.
- `form_answers`: fixed answers (work authorisation, notice period, salary rule)

## Steps
1. **Collect.** Read today's job-alert emails and run the saved searches. Also collect updates since the last run (rejections, interview invites, recruiter replies) that are not yet in the tracker.
2. **Filter** with `targets` and `skip`. Open each posting and confirm it is still open; drop ghost-looking posts (no company info, no salary, reposted for months) and say why.
3. **Duplicate check (mandatory).** Normalise company names (drop Ltd, Inc, "(agency)"). Skip if any of these match a tracker row: same company and same or near-identical title; same job reference; the same role re-posted by another agency (same salary, stack and description); the site shows "Applied". Respect company limits noted in the tracker. When unsure, skip and list it.
4. **Prepare.** Pick the CV with `cv_by_role` (or tailor one with `modes/tailor-cv.md` for roles marked "want"). Answer form questions only from the profile. Salary questions follow the user's rule.
5. **Submit or stop.** First apply to every `yes` row in `data/queue.csv` (when `auto_submit` is `selected` or `all`). Then for today's new matches: `off` leaves the form ready and lists it; `selected` adds them to the queue for the user to choose; `all` submits them. After submitting, confirm the success page. Never: passwords, account creation, CAPTCHAs, payments, ID numbers, invented experience. Questions only the user can answer (e.g. reason for leaving) always stop the application.
6. **Track.** Add each application to `data/applications.csv` with date, channel, CV used and `want` flag.
7. **Pending list.** Rewrite `data/pending.md`: remove finished items, add every application that stopped (login, CAPTCHA, a question for the user, upload failed), one line each with the link and exactly what to do.
8. **Report.** A short summary in the user's language: submitted today, new updates not already tracked, pending items first, duplicates and skips with reasons.

## Why the default is "prepare, don't submit"
Recruiters now receive several times more applications per hire than a few years ago, much of it auto-generated. Fewer, better applications plus a follow-up nudge usually beat volume.
