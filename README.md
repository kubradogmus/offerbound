<p align="center"><b>English</b> · <a href="README.tr.md">Türkçe</a></p>

# Offerbound

**Practise interviews out loud, for any role or the exact job you applied to.**

Free, open source, in your browser: no sign-up, no API key, nothing to install.

Offerbound is a free, open-source toolkit for the part of the job search that most tools skip: getting ready for the interview. Rehearse your stories out loud with a timer and an interviewer voice, turn any job description into likely questions answered from your own experience, and keep your applications, nudges and follow-ups in one place.

- 🌐 **Website:** works in the browser, nothing to install. Your data stays in your browser.
- 🤖 **AI CLI modes:** optional instructions for Claude Code, Codex and other AI coding CLIs: tailor your CV, run a daily apply routine, mock interviews and more.
- 🔒 **Honest by design:** answers are built only from stories you wrote and confirmed. Nothing is invented.

> Live demo: `https://<your-github-username>.github.io/offerbound/`

## Why

Job seekers say the worst part of searching is silence after applying, and recruiters are flooded with AI-generated applications. More volume isn't the answer. Offerbound helps you send fewer, better applications, follow up on the ones you want, and walk into the interview with five rehearsed stories instead of fifty memorised answers.

It complements job-hunting pipelines such as [career-ops](https://github.com/career-ops-hq/career-ops): they help you find and evaluate roles, Offerbound helps you win the interview.

## Daily agent in the cloud

`agent/` is an optional agent that runs every day in your own AWS account, even with your computer off: it reads the public job boards of the companies you follow, filters and de-duplicates roles, fills (and, if you allow it, submits) applications using only facts from your profile, and emails you a report. See [agent/README.md](agent/README.md). Design: [architecture](docs/ARCHITECTURE.md) · [responsible use](docs/RESPONSIBLE_USE.md) · [demo with fictional data](docs/demo/index.html).

## Features

| | What it does |
|---|---|
| **Mock interview** | Questions one after another, answered out loud, then a review of what you actually said: most-used words (with alternatives), job terms you used and the ones from the job description you missed, STAR coverage, filler words, pace and length. Inside Claude, each answer also gets feedback and the most likely follow-up question, which you can practise in one click. Like Google's [Interview Warmup](https://grow.google/certificates/interview-warmup/), but for any role or a job you prepared. |
| **Practice** | One question at a time, a two-minute timer, the story that fits, a 1–5 self-rating and your trend. |
| **Interviewer voice** | Reads each question aloud. |
| **Answer transcription** | Transcribes your spoken answer and counts words per minute, filler words ("um", "like", "you know") and whether you gave a number. Chrome, Edge, Safari. |
| **Prep for a job** | Paste a job description; get likely questions for each requirement, answered from your story bank, with gaps marked and honest bridge answers. Opening, motivation and behavioural questions included. One click turns them into a practice set. |
| **Story bank** | STAR stories (Situation, Task, Action, Result) with a tie-back line to the role. Ships with six real, anonymised stories and illustrative examples from other roles. |
| **Job queue** | Roles found by your apply routine. Mark *Apply* or *Skip*; the routine applies to the ones you marked. |
| **Applications** | Tracker with duplicate warnings, a funnel, and highlights for applications that still need a nudge. Imports and exports CSV. |
| **Interviews & replies** | Finds job-application emails that need a reply (Gmail), checks your Google Calendar for free times, and drafts a reply that offers or confirms slots. It never sends: you edit the draft, then copy it or save it as a Gmail draft and send it yourself. Also lists upcoming interviews with a one-click link to Prep. |
| **Playbook** | The 8-step method for live exercises with an AI coding tool, answer shapes, a nudge-message builder and a mock-interview prompt built from your stories. |

## Quick start

### Just the website
Open the live demo, or clone the repo and open `index.html` in your browser. That's it.

### With an AI coding CLI
```bash
git clone https://github.com/<your-github-username>/offerbound.git
cd offerbound
cp templates/profile.example.md profile.md
cp templates/stories.example.md stories.md
cp templates/cv.example.json cv.json
claude   # or codex, opencode, …
```
Then ask in plain language: *"Build my story bank"*, *"Tailor my CV to <link>"*, *"What will they ask me for this job?"*, *"Run a mock interview for a Platform Engineer role"*, *"Run my daily apply routine"*.

To render a CV: `pip install playwright && playwright install chromium`, then `python3 scripts/render_cv.py cv.json output/CV.pdf`.

## The apply routine and automatic applications

`modes/apply-routine.md` collects new roles, filters them, runs a **mandatory duplicate check**, prepares applications and keeps your tracker and pending list up to date. Set `auto_submit` in `profile.md`:

| Setting | Behaviour |
|---|---|
| `off` (default) | Prepares everything, submits nothing. |
| `selected` | New matches go to the **Job queue**. You mark the ones you want; the next run applies to them automatically. |
| `all` | Applies automatically to every role that passes your filters and the duplicate check. |

At every level the agent never enters passwords, creates accounts, solves CAPTCHAs, pays, or invents experience. Questions only you can answer stop the application and land in your pending list.

## Modes

| Mode | Use it for |
|---|---|
| `tailor-cv` | A CV and form answers for one posting, without inventing anything |
| `jd-to-questions` | Requirement → likely question → your story or a gap |
| `story-bank` | Building STAR stories, one question at a time |
| `mock-interview` | A realistic interviewer, then coaching |
| `live-exercise` | Practising interviews with an AI coding assistant |
| `apply-routine` | Daily search, duplicate check, (optional) automatic applications |
| `nudge` | Follow-ups that don't feel pushy, and when to let go |
| `outreach` | Short personal emails to founders of newly funded startups |
| `retro` | A three-line debrief after every interview |

## Tests and evals

```bash
npm install
npm test            # 30 unit and end-to-end tests (Playwright), offline
npm run evals       # golden set through the real prompts (needs ANTHROPIC_API_KEY)
npm run evals:replay  # re-grade saved model answers, no API key
```

**Evals.** `evals/golden.json` holds 13 fictional cases for the four AI features: turning a spoken answer into a STAR story, finding job emails that need a reply, drafting a reply with free calendar times, and tailoring a CV. `evals/graders.js` checks every answer with fixed rules: no invented numbers or tools, no made-up results, only free times offered, the same roles in the CV, gaps named openly. The prompts live in one place in `index.html` (`window.OB_PROMPTS`), so the app and the evals always use the same text. Inside Claude, open the page's **Quality checks** link to run the set with your own Claude account.

Latest run (7 Dec 2026, Claude in the app): **13/13 cases, 71/71 checks**. Answers are in `evals/results/`.

## Project structure

```
offerbound/
├── index.html            # the website (GitHub Pages serves it as-is)
├── AGENTS.md             # rules and mode index for AI CLIs (CLAUDE.md, CODEX.md import it)
├── modes/                # one file per workflow
├── templates/            # profile, stories, CV, tracker, queue examples
├── scripts/render_cv.py  # CV JSON → ATS-friendly PDF
└── data/ output/         # your personal files (gitignored)
```

## Principles

1. **Your data is yours.** The website stores everything in your browser. The CLI writes to gitignored files.
2. **No invented experience.** Every answer traces back to a story you confirmed.
3. **Preparation, not cheating.** No hidden help during a live interview.
4. **Quality over volume.** Automatic applying is opt-in, with a duplicate check every time.
5. **Free.** The core needs no AI subscription. AI is an optional layer.

## Contributing

Issues and pull requests are welcome: new question banks for other roles, translations, accessibility fixes, new modes. Please keep sample content fictional or anonymised.

## Licence

MIT. See [LICENSE](LICENSE).

---
Built as an open-source project for job seekers who want a free tool that does interview prep properly.
