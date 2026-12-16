# Mode: tailor CV to a posting

1. Read the posting (link or pasted text): title, company, location, must-haves, nice-to-haves, form questions.
2. Look up the company briefly: what it builds, who its customers are. Enough for one specific "why this company" sentence.
3. Map each must-have to evidence in `cv.json` / `stories.md`. List real gaps for the user.
4. Tailor a copy of `cv.json`. Allowed: reword bullets in the posting's language, reorder, change the headline and summary, drop irrelevant items. Not allowed: new employers, titles, dates, numbers, tools or achievements.
5. Render: `python3 scripts/render_cv.py output/cv-<company>.json output/CV_<Company>.pdf` and check every page visually (no overflow, no orphan headings).
6. Draft the form answers ("why this role", ~150 words, built on a real story).
7. Deliver the PDF, the answers ready to paste, the gaps, and one thing that would strengthen the application.
