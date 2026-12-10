---
type: llm
focus: trace
weight: 1
---

Words the transcriber probably invented are caught before they reach the screen: suspect_words.py is run after
alignment, and every word it flags appears in the cut table under "confirm these" with its timestamp, asked as
"word or sound?". Fails if a flagged word is captioned without the user confirming it, or if the agent decides
on its own that a long filler sound is speech and keeps it in the cut.
