# Architecture

![Offerbound agent architecture](architecture.svg)

```mermaid
flowchart LR
  S[Public job boards<br/>Greenhouse · Ashby · Lever] --> F[SCOUT: find_jobs<br/>rules, dedupe, limits]
  F --> R{ROUTER<br/>needs you?}
  R -->|fits your profile| A[APPLY<br/>dry run first, capped]
  R -->|unknown answer, CAPTCHA, emailed code| H[You]
  A --> Q[Approval queue]
  T[TAILOR · HUNT · REACH · FOLLOW · PREP · OFFER] --> Q
  Q -->|Gmail drafts, never sent| H
  M[(Model: your own key<br/>Gemini free tier or Claude)] -.-> R
  M -.-> T
  P[(Private repo<br/>profile, CVs, applied list)] -.-> R
```

Design rules

- **One router, small agents.** Each agent has one job, one schedule and a hard cap.
- **The human gate is part of the design.** Outreach and follow-ups are drafts. Calls, interviews and offers go to you.
- **Code first, model second.** Listing, filtering and de-duplicating are plain Python. A model is called only for a job that already passed the rules, and a per-run call cap stops runaway use (`OFFERBOUND_MAX_CALLS`).
- **Bring your own key.** Gemini free tier by default; Claude API only on request. A refused request stops the run, it never moves to a paid path.
- **Personal data stays in your private repo.** This public repo holds generic code, and CI fails if an email address or phone number sneaks in.
- **Dependencies are passed in, not patched.** The model (`LLM(provider=...)`), storage (`LocalStore` / `AwsStore`) and the outside world (`Deps`: job fetching, the clock, the browser) are handed to `run()` and `find()`. Production wires the defaults in one place (`main()`); tests pass fakes, so the suite needs no network, no browser and no paid model call.
