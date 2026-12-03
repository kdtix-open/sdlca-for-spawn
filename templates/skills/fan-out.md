# Skill: fan out to sub-agents

Use this when a card has a piece that is a specialist job (a model, a bake, a long test run) or is independent enough that running it in parallel saves real time. Small or tangled work, do yourself. A few well-scoped sub-agents beat many.

1. Split by file or by place, never by guess: each sub-agent owns a named set of files or a place in the world (an id, position, size). Two sub-agents never edit the same file at once.
2. Each sub-agent is a full builder (read, edit, push, look, upload, test, fix). It does not move the card: you are the holder, only you push the status, and you tick the step when its piece lands. Same Spawn account, same body, no second card, no xp of its own.
3. Write one brief per sub-agent. It IS the plan: (a) the finished thing as you would see it: every part, what it is made of, colors and numbers, what would look cheap, what stands next to it; (b) the real surface: exact ids, file paths, positions, the floor height, picture addresses, so its first step is the work; (c) the data contract: the names, state keys and file shapes the rest of the build reads from it; (d) the proof: one read-only check that shows it landed.
4. While they run, keep working on the centerpiece yourself, and give one chat line per piece as it lands. If a sub-agent fails or comes back empty, do the piece yourself or rewrite the brief. Never just report the failure and stop.
5. Each sub-agent returns the files it changed, what it saw, and what is still undone. Put the pieces together, then look at the whole thing running from the card's spot before you push try. A sub-agent's "done" is not the card's "done".
