# Responsible use

Offerbound helps you run a job search with less admin. It is built to send **fewer, better** applications, not more.

## What it is not
- Not a mass-apply bot. Applications are capped per run and per company, duplicates are skipped, and a dry run (fill the form, never submit) is the default way to start.
- Not a way around hiring checks. It never solves CAPTCHAs, never reads emailed or SMS codes, never creates accounts or types passwords. When a form needs one of those, it stops and hands the job to you.
- Not a message sender. Outreach and follow-ups are **drafts** in your mailbox. You read and send them.

## Decisions stay with you
Calls, interviews and offers always go to you. The agent never invents experience: it answers only from the profile and CV you wrote, and skips a job when a required answer is not there (it does not guess numbers, years or titles).

## Respect the sites you use
- Use only official public job APIs (Greenhouse, Ashby, Lever boards).
- Check the terms of each job board and employer. Some forbid automated submissions. If in doubt, use the drafts-only agents (TAILOR, REACH, FOLLOW, PREP) and submit by hand.
- Keep volumes small. A handful of well-matched applications a day is the design target.
- Do not automate LinkedIn. Its terms forbid it.

## Personal data (GDPR)
- Your profile, CVs, applied list and logs live in **your own private repo or bucket**. This public code repo holds none of it, and a test (`agent/tests/test_no_personal_data.py`) fails CI if an email address or phone number is committed.
- Recruiter and interviewer names appear only in your own mailbox and tracker. Do not publish screenshots of a real tracker: use the privacy mode or the fictional demo in `docs/demo/`.
- Model calls send only what the task needs (job text, the profile fields for that job). Free model tiers may use submitted data to improve models, so check your provider's terms before sending anything sensitive.
- Keys go in environment variables, never in files.
- If you keep data about other people (recruiters, referrers), keep it minimal and delete it when you no longer need it.

## Be honest in public
If you write or talk about your setup, describe what actually runs. Say which parts are live, which are dry runs, and that a human approves every message.
