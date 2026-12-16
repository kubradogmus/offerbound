# Offerbound agent: applies for you every day, in your own AWS account

Runs once a day on AWS Fargate, so your computer can be off.

1. **Reads open roles** from the public job-board APIs of the companies in `watchlist.default.yaml` (Greenhouse, Lever, Ashby). No scraping, no logins.
2. **Filters** with your rules: role family, level, location (Dublin / Ireland / remote Europe), years asked, languages, stack, companies you never want.
3. **Checks for duplicates** against everything you already applied to (`config/applied_seed.json` plus its own memory in DynamoDB), and against per-company limits.
4. **Asks Claude** whether the role really fits your profile and CV, and which CV to use.
5. **Fills the form** in headless Chromium: uploads the CV, answers each question **only from your profile and CV**. A required question it can't answer truthfully stops that application.
6. **Submits** only if `auto_submit` is `all` in your profile and the profile is still valid (`profile_valid_until`). Otherwise it fills the form and stops before submitting.
7. **Emails you a report** (Amazon SES): what was sent, what needs you, and what was skipped and why. Screenshots of every form are kept in your bucket for 90 days.

It never creates accounts, enters passwords, solves CAPTCHAs, pays, or uses LinkedIn. Those cases end up in the "needs you" list with the link.

## Cost
AWS: a few cents a day (one Fargate task for about 10 minutes, DynamoDB on demand, one secret for USD 0.40 a month). Claude API: roughly 1–3 cents per job checked and 5–10 cents per form filled, billed to your Anthropic account.

## Set up
1. `infra/cloudshell.sh` creates everything (bucket, table, secret, image repository, task, daily schedule, SES identity).
2. Add the GitHub repository variable `AGENT_ECR_REPOSITORY` (printed by the script); the **Agent** workflow then tests the code and pushes the image.
3. Put your private files in a folder outside this repo and run `bash agent/setup.sh <folder>`:
   - `config/profile.json`: your facts, rules and settings (see `profile.example.json`)
   - `config/applied_seed.json`: `[{"company": "...", "role": "...", "date": "YYYY-MM-DD"}]`, every application you already made
   - `config/watchlist.yaml` (optional): your own list of boards
   - `cv/*.pdf`: the CV files named in `cv_files`
   The script uploads them, asks for your Anthropic API key (hidden input, stored only in Secrets Manager) and starts one practice run that fills up to 5 forms without submitting.
4. Click the verification link SES emails you, so reports can be sent.

## Run it yourself
```bash
pip install -r agent/requirements.txt && python -m playwright install chromium
GEMINI_API_KEY=... python -m offerbound_agent.main --local ./my-private-folder --no-submit --limit 3
```
`--local` keeps everything in that folder (no AWS). Tests: `cd agent && python -m pytest tests`.

## Use your own AI CLI instead of the API
`find_jobs` lists the new, matching jobs as JSON (same filters, duplicate check and company limits, skips jobs the agent already looked at, no model call), so Claude Code, Codex or any CLI can judge them and fill the forms:
```bash
python -m offerbound_agent.find_jobs --local ./my-private-folder --max 25 --source ashby
```
`--source` limits it to `greenhouse`, `ashby` and/or `lever`. Greenhouse jobs get the `job-boards.greenhouse.io` embed form as `apply_url`, even when the company's own careers page hosts the posting.

## A/B test: does a short cover letter help?
`python -m offerbound_agent.ab assign <job key>` gives a stable A (no optional cover letter) or B (short tailored cover letter) per job. Only jobs whose form has an optional cover-letter field need a letter, so assign (and count) just those. Record `experiment` and `variant` next to each application in `applied.json` (`[{"company", "role", "experiment", "variant"}]`), then compare reply rates with `python -m offerbound_agent.ab report tracker.csv --applied applied.json`, where `tracker.csv` is the tracker's "Save CSV" (or its Excel sheet saved as CSV). Offers count as interviews; withdrawn applications are left out. It uses an exact Fisher test and says "not enough data" below 30 applications per variant.

## Live tests
`RUN_INTEGRATION=1 python -m pytest tests/test_integration.py` (needs `playwright` with Chromium and `pypdf`; set `CHROMIUM_PATH` if the browser is not where Playwright expects it) reads real boards and uploads a dummy PDF into a real Greenhouse and Ashby form. The tests never click submit, and obvious application requests are blocked as a second guard.

## Change the schedule or pause it
`agent_schedule` and `agent_enabled` in `infra/variables.tf` (or `-var` on `terraform apply`). Default: every day at 08:41 Dublin time.

## Model provider (bring your own key)

Whoever runs this uses their own key. Nothing switches to a paid plan on its own.

| Setting | Meaning |
|---|---|
| `GEMINI_API_KEY` | Gemini via Google AI Studio. Use a key from a project without billing: when the free limit is used up Google refuses and the run stops. Default if set. |
| `OFFERBOUND_PROVIDER=anthropic` + `ANTHROPIC_API_KEY` | Claude API. Bills per token, so it is only used when you ask for it. |
| `OFFERBOUND_GEMINI_MODEL` | Gemini model name (default `gemini-2.5-flash`, check it is current). |
| `OFFERBOUND_MAX_CALLS` | Cap on model calls per run (default 30). |

Keys go in the environment (never in files or the repo). The key is sent in a header, not in the URL.
Free-tier requests may be used by Google to improve its models: send only what the model needs.
