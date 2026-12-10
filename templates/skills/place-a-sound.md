# Skill: put an approved mp3 into a world and make it play

Use this when a card says a song or sound was approved (`approved:` on the card, for this card only) and you have the file in /tmp. With no such approval, stop: a sound with no approved card is not yours to place.

1. **Check the file.** It is an mp3 under /tmp, from `audio-download` and one plain `curl` into /tmp. Run `sdlca-asset <account> <@owner/world> <file> --dry-run`: it must say sound, mp3 and its size (at most 10 MB). Then run it for real. It prints the address `/cdn/value.<sha256>.mp3`; keep only that.
2. **Check the address.** A GET of that `/cdn/` address must answer 200 with `audio/mpeg`. A fresh one can answer 202 for a moment: try again, once, after a few seconds.
3. **Place it where the card's pin says.** Use the card's spot file: the top-level `x, y, z` (the aimed point), or `stand` if the pin is a stand pin. Never `eye`. A thing that plays a loop carries `audio: {clip: "<the /cdn/ address>", gain: 0.15, loop: true, spatial: true, maxDistance: 30}`. Gain runs 0 to 1 (a bed sits at 0.1 to 0.2); `maxDistance` is the metres where it fades to silence by itself; keep `spatial` true. Use one id for the thing, named for the card.
4. **Follow the world's guide** for the rest: which file the thing goes in, and any file that lists tracks. Change only your own id and rows; never reorder or edit another row, and leave the world's live sound-mix state alone. One commit, named for the card, with nothing else in it.
5. **Check what you can without ears.** The file parses; the row's id is in the live room; its clip is the address you uploaded; the address answers 200 `audio/mpeg`. Read the object the row should move, not only the row.
6. **Push `try`, never done** (a helper reports to its parent instead and does not move the card). Say the address, the id, where it stands, and that you could not hear it. A person listens (in a world with a sound menu, from anywhere) and proves the card.

Never write a signed Suno link anywhere. Say what you did not check.
