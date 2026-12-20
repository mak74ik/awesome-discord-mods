# Contributing

The tables in the README files and `docs/catalog.json` are generated. Please do not edit them by hand.

- **Add a client or a mod:** add it to `clients` in `data/curated.json`, with a short description in English and Russian. Set `"risk": true` for clients that talk to Discord on their own instead of running the official app or website.
- **Add a project with the GitHub description:** one line in `data/projects.txt`, old and archived projects are welcome.
- **Automatic discovery:** every day the script looks for new clients and mods on GitHub. It adds a project on its own if it has 25+ stars, is at least 30 days old, has source code and a licence, and its description says it is a Discord client or mod. Such entries are marked 🤖 until someone reviews them and moves them to `data/projects.txt`.
- **Report a fake:** add the repository and the reason to `blocked` in the same file, or open an issue.
- **Plugins and themes** are picked up automatically from the BetterDiscord store, the Vencord plugin list and GitHub topics (50+ stars, updated in the last two years).

To rebuild everything, run `python scripts/build.py` (Python 3.10+, no packages needed).

Token tools, selfbots, Nitro snipers and quest or badge farming are not accepted.
