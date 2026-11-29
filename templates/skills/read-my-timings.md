# Skill: why was this turn slow

Use this when someone asks why a turn took long, or when you want to check your own speed.

1. Run `sdlca-trace <account> --last 5`. It shows, turn by turn, the queue for the world's lock, the clone update, the agent run and
   what the tools did (looks, chat lines, API calls, uploads), with hints.
2. To compare two turns of the same ask, run `sdlca-trace <account> --compare`.
3. `sdlca-trace <account> --check` prints one line per limit that a finished turn went over. It posts nothing.
4. Report numbers only. No trace line holds chat text, a token or a file's content. Name the slowest part and say what the person can change
   (for example a look limit or frame size), under Handler notes if it is a limit of the kit.
