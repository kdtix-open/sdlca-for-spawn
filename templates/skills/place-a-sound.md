# Skill: put an approved mp3 into a world and make it play

Use this when a card says its song or sound was approved (for this card only) and you have the mp3 in /tmp. No approval, no placing.

1. **Upload.** `sdlca-asset <account> <@owner/world> <file> --dry-run` must say sound, mp3 and a size of at most 10 MB; then run it for real. Keep only the printed `/cdn/value.<sha256>.mp3` address.
2. **Check the address.** A GET must answer 200 with `audio/mpeg` (a fresh one may answer 202 once: try again after a few seconds).
3. **Place it at the card's pin.** Use the spot file's top-level `x, y, z` (the aimed point), or `stand` for a stand pin; never `eye`. A looping thing carries `audio: {clip: "<the /cdn/ address>", gain: 0.15, loop: true, spatial: true, maxDistance: 30}`. Gain is 0 to 1 (a bed sits at 0.1 to 0.2); `maxDistance` is the metres where it fades to silence by itself. One id for the thing, named for the card.
4. **Follow the world's guide** for which file, and for any file that lists tracks. Change only your own id and rows, never another row or the live mix state. One commit, named for the card, with nothing else.
5. **Check without ears.** The file parses, the id is in the live room, its clip is your address, the address answers 200 `audio/mpeg`. Read the object the row should move, not only the row.
6. **Push `try`, never done** (a helper reports to its parent instead). Say the address, id and place, and that you could not hear it. Never write a signed Suno link anywhere. Say what you did not check.
