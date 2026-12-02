# Stories (copy to stories.md; it is gitignored)

## The report that was silently stale
category: mistake
verified: yes
- Situation: My tool sent a weekly report to leadership. One Friday its numbers matched the previous week exactly.
- Task: Find out why before it went out.
- Action: Traced it to an expired auth token; the job didn't fail, it reused old data.
- Result: Added a freshness check so the job now fails loudly.
- Tie-back: A wrong answer that looks right is worse than an error.
