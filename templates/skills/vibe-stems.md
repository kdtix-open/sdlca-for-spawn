# Skill: split a song into stems for a Vibe, and keep the parts a person picks

Use this on a song card where a person wants Vibe layers, one stem per layer. Nothing is split before `split-stems:`, nothing downloaded before `keep-stems:`.

1. **Split once.** `split-stems: <title> clip <1|2> <two|twelve>` is the approval. Say the cost first: `two` (vocals, instrumental) 10 credits, `twelve` (12 parts) 50. `audio-stems-create` with that clip, the mode and key `<card>-<song-slug>-stems-<attempt>` (it has no near-silent switch). Poll `audio-stems-retrieve` until not `pending`; `partial` is usable, say what failed. Do not download the song.
2. **List every part, both takes.** The note says `Near-silent filter: OFF` (default) or `ON`. OFF: drop nothing. ON: `audio-listen` each part, mark near-silent ones `audible no`. `audible` is only a hint (a listen once called audible parts silent) and never removes a part.
3. **Stop and report.** Push `try`, a line per part: `Part: <title> | <part> | take <1|2> | stem <clip id> | audible <yes|no|unknown>`, and the budget line. Say you did not hear them.
4. **Read the answer.** `keep-stems: <title> take <1|2> <part>, <part>` (any number), `ring <part> <metres>`, `loop <part> <from>-<to> s`. Else push `blocked` and ask.
5. **Keep exactly those.** Each: `audio-download` without `confirm` (`confirm: true` once only on `requires_credit`; the line is the yes), one plain `curl` into /tmp, `sdlca-asset`. Do not place them: the song card has no pin; the person places the vibe. Push `try`: `Kept: <title> | <part> | take <n> | /cdn/value.<sha256>.mp3` per part, each download's answer (`requires_credit` or not), and `account-usage` before and after each.
6. **Budget line** in each `try` note: `Suno budget: spent 50 credits, 0 downloads; left 2420 credits, 19 downloads` (left from `account-usage`).

Never write a signed link anywhere. Say what you did not check.
