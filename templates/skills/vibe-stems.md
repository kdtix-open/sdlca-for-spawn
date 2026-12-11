# Skill: split an approved song into stems for a Vibe, and keep only the parts a person picks

Use this on a card that turns a kept song into Vibe layers, one stem per layer. Nothing is split before an `approved:` line, nothing downloaded before a `keep-stems:` line.

1. **Split once.** Say the cost first: mode `two` (vocals, instrumental) 10 credits, `twelve` (12 parts) 50. `audio-stems-create` with the approved clip's id, the card's mode and key `<card>-stems-<attempt>`. A stem cannot be split again. Poll `audio-stems-retrieve` until it leaves `pending`; `partial` is usable, report what failed.
2. **Find the audible parts.** The split makes two takes. For take 1 ask `audio-listen` (free, five at a time) of each stem whether the part is clearly audible. A missing part comes back near silent: do not offer it.
3. **Stop and report.** Push `try`: each part with its take, stem clip id and audible yes or no, and the credits spent. Say you did not hear them.
4. **Read the answer.** `keep-stems: <song> [take <1|2>] <parts>` (take 1 if none) and `ring <part> <metres>` lines. Anything else: push `blocked` and ask.
5. **Keep only those, at most 6.** Say the count first. Each: `audio-download` without `confirm` (`confirm: true` once only on `requires_credit`; the line is the yes), one plain `curl` into /tmp, `sdlca-asset`, then place it as `place-a-sound` and the world's guide say. Layers of one song share a start time and loop; a ring only changes gain; give them the loop window. Write what each download answered (`requires_credit` or not) and `account-usage` before and after it on the card.
6. One commit for the card; `try`, never done. Never write a signed link anywhere. Say what you did not check.
