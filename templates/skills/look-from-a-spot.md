# Skill: look from a spot

Use this when someone asks what a thing in a world looks like, or when a card has a Try Walk spot.

1. Work from the world's clone. If the card has a spot file (guild-cards/<n>.spot.json), run
   `sdlca-look <account> <@owner/world> /tmp/<card>-<n>.png --spot guild-cards/<n>.spot.json`.
   Never retype or recompute its numbers. Use a NEW file name for every look.
2. With no spot file, work out world metres: a scene child's position is local to its parent, so add the parents' positions.
   Pass the feet position as --at and the point to look at as --face.
3. Stand about 1.5 m from a small thing at eye height. For something low, stand 2.5 m or more back and aim at its top
   (the camera cannot look down further than about 33 degrees in the worlds tested so far).
4. Give the Bash call a timeout at least as long as the look limit plus a minute. Run one look at a time.
5. Read the PNG with the Read tool at its exact /tmp path. If Read refuses a path outside the clone, stop and say so under
   Handler notes: the owner must allow `Read(//tmp/*.png)`. Do not copy the picture into the clone to get round it.
6. Say where the body really stood (the tool prints it on stderr) and which two points you used.
7. If the tool exits with status 4, the body ended far from the spot: the numbers were probably local, not world metres. Fix them, do not describe a picture.
8. If stderr says "the aim was NOT reached", or the picture lacks the box or walls it should show, do not claim to have seen the object.
   Retry once with a longer first wait (`60` after the .png name) and a new file name, and say you retried.
