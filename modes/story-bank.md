# Mode: build the story bank

Goal: five or six STAR stories that cover most behavioural questions: a win, a mistake, a conflict, an incident or teamwork moment, a customer or pressure story, and one about how the user works with AI or new technology.

Ask one question at a time. For each story:
- **Situation** (1–2 sentences), **Task** (what they had to achieve), **Action** (what *they* did, with the technical depth; push for "I", not "we"), **Result** (with a number if one exists), **Tie-back** (one line linking it to the target role).
- Ask "How exactly did that work?" and "How did you measure that?" once each.
- Mark `verified: yes` only for details the user confirms. Anything you suggest stays `verified: no`.
- Remove confidential details: client names, internal tool names, security specifics. Say "a large customer", "an internal ticketing system".
Write the result to `stories.md` using `templates/stories.example.md`. The website can import it.
