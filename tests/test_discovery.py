"""The rules that decide whether a project nobody has looked at may enter the list."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build

TODAY = dt.date(2026, 12, 20)
RULES = {"auto": {"min_stars": 25, "min_age_days": 30}}


def accepted(name, text, **other):
    repo = {"name": name, "description": text, "topics": [], "stargazers_count": 100, "fork": False, "language": "Rust",
            "license": {"spdx_id": "MIT"}, "created_at": "2026-01-01T00:00:00Z", **other}
    return bool(build.is_new_client(repo, RULES, {"vencord"}, TODAY))


class Discovery(unittest.TestCase):
    def test_clients_are_accepted(self):
        for name, text in [
            ("serein", "Tiny, Performant & 100% Native client for Discord made in Rust"),
            ("concord", "A feature-rich TUI client for Discord"),
            ("dissent-like", "A native Discord client with voice"),
            ("valenced", "Supercharge your Discord experience. Valenced is a client modification for Discord mobile."),
            ("unicord", "A free, open source Discord Client for Windows 10 and Windows Phone 10"),
        ]:
            self.assertTrue(accepted(name, text), name)

    def test_malware_and_other_projects_are_refused(self):
        for name, text in [
            ("TurkoRat", "Fully undetected grabber (grabs wallets, passwords, cookies, modifies discord client)"),
            ("Token-Grabber", "Advanced Discord token recovery framework for Windows client"),
            ("Innocent-bot", "A Discord client self-bot for destroying, nuking and causing mischief"),
            ("Discord-Crash", "Crash all Discord clients (desktop, mobile, browser, third party clients)"),
            ("AutoIdle-Plugin", "Updates your status when you haven't opened your discord client"),
            ("purgecord", "Bulk-delete your own messages in a Discord client"),
            ("community-plugins", "Central plugin repository. A client modification for Discord mobile."),
            ("mbc", "An Emby/Jellyfin rich presence client for Discord"),
            ("cooking", "Recipes for students"),
        ]:
            self.assertFalse(accepted(name, text), name)

    def test_suspicious_repositories_are_refused(self):
        text = "A native Discord client"
        self.assertTrue(accepted("new", text))
        for other in ({"language": None}, {"license": None}, {"fork": True}, {"stargazers_count": 3},
                      {"created_at": "2026-12-10T00:00:00Z"}, {"name": "Vencord"}):
            self.assertFalse(accepted(**{"name": "new", "text": text, **other}), other)


if __name__ == "__main__":
    unittest.main()
