# Contributing

The tables in the README files and `docs/catalog.json` are generated. Please do not edit them by hand.

- **Add a client or a mod:** add it to `clients` in `data/curated.json`, with a short description in English and Russian.
- **Report a fake:** add the repository and the reason to `blocked` in the same file, or open an issue.
- **Plugins and themes** are picked up automatically from the BetterDiscord store, the Vencord plugin list and GitHub topics (50+ stars, updated in the last two years).

To rebuild everything, run `python scripts/build.py` (Python 3.10+, no packages needed).

Token tools, selfbots, Nitro snipers and quest or badge farming are not accepted.
