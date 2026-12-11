# Skill: write or improve a song's words, without making the song

Use this on a card that says "Song words": write or improve the Style paragraph or the Lyrics of a song. It calls no Suno tool and spends no credits.

1. **Find the draft.** The card names a file under `docs/songs/drafts/<id>.md` (or the song file it points at). It holds the same block shape as a song file: Title, Instrumental, Exclude, optional lines, Style, a dashed line, lyrics with `[Section - how it is sung]` tags. Read what the card asks for: the Style, the Lyrics, or both.
2. **Change only that part.** Keep every other line, tag and title as it is. Never overwrite the builder's own words; write your version as the draft's text, so the builder can take it or drop it.
3. **Keep to the shape that works.** Style: one line, one clause per axis (genre, tempo and key, vocals, texture, instruments, mood, a structure cue), under 1000 characters. Lyrics: under 5000 characters, one vocal idea per `[Section - how it is sung]` tag, a repeated hook in the chorus. Describe a sound in your own words; no artist, band or song names, no copied lyrics.
4. **Count.** Report the character counts of what you wrote (style, lyrics) in your note.
5. **Push the file, then push `try`.** Say what you changed and why, in two or three lines, and that you did not make or hear anything. Never call `audio-create` or any other Suno tool here.
