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
ANTHROPIC_API_KEY=... python -m offerbound_agent.main --local ./my-private-folder --no-submit --limit 3
```
`--local` keeps everything in that folder (no AWS). Tests: `cd agent && python -m pytest tests`.

## Change the schedule or pause it
`agent_schedule` and `agent_enabled` in `infra/variables.tf` (or `-var` on `terraform apply`). Default: every day at 08:41 Dublin time.
