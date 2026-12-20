"""Builds docs/catalog.json and the README lists. Standard library only.

Usage: python scripts/build.py            fetch everything and rebuild
       GITHUB_TOKEN is optional and only raises the API rate limit.
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BD_API = "https://api.betterdiscord.app/v3/store/addons"
VC_API = "https://raw.githubusercontent.com/Vencord/builds/main/plugins.json"

# Function filters: id -> (source tags, words looked up in name + description)
FUNCTIONS = {
    "chat": ({"chat", "text", "edit", "reactions", "commands"},
             r"messages?|chat|typing|quot|repl(y|ies)|markdown|translat|spell|embed"),
    "voice": ({"voice"}, r"voice|calls?|microphone|mic|soundboard|stream|screen ?share|volume|mute|deafen"),
    "appearance": ({"appearance", "customisation", "customizable", "layout"},
                   r"themes?|colou?rs?|fonts?|avatars?|icons?|layout|css|background|animat"),
    "media": ({"media"}, r"images?|videos?|gifs?|audio|pictures?|media|attachments?|files?|player"),
    "notifications": ({"notifications"}, r"notif|unread|badge count|pings?|mentions?|toasts?"),
    "servers": ({"servers", "channels", "roles"}, r"servers?|guilds?|channels?|folders?|roles?|permissions?"),
    "privacy": ({"privacy", "security"}, r"privacy|encrypt|track(ing|ers?)|telemetry|streamer mode|hide your|anonymi[sz]e|password"),
    "activity": ({"activity", "status", "game"}, r"status|presence|activity|activities|spotify|last\.?fm|games?|playing"),
    "friends": ({"friends", "members"}, r"friends?|members?|profiles?|dms?|users?"),
    "emotes": ({"emotes"}, r"emotes?|emojis?|stickers?"),
    "shortcuts": ({"shortcut", "shortcuts", "search", "organization", "organisation", "accessibility"},
                  r"shortcuts?|hotkeys?|keybinds?|quick|search|double.?click|context menu"),
    "fun": ({"fun"}, r"fun|joke|meme|silly|cute|uwu"),
    "developers": ({"developers", "console", "library"}, r"developers?|debug|console|library|api|devtools|code"),
}
FUNCTION_RE = {k: re.compile(r"\b(?:" + v[1] + r")\b", re.I) for k, v in FUNCTIONS.items()}
STYLES = {"dark", "light", "black", "transparent", "flat", "high-contrast", "animated", "anime",
          "blue", "purple", "red", "green"}
# Things Discord staff or other members are most likely to object to.
RISK_RE = re.compile(r"hidden ?channels?|message ?logger|deleted messages|(silent|invisible) ?typing|"
                     r"fake|spoof|\bbypass|\bexperiments\b|\bquests?\b|free ?emojis|without nitro|have nitro", re.I)


def fetch(url, tries=4):
    headers = {"User-Agent": "discord-mod-hub"}
    if url.startswith("https://api.github.com/"):
        headers["Accept"] = "application/vnd.github+json"
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=40) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError) as e:
            limited = isinstance(e, urllib.error.HTTPError) and e.code in (403, 429)
            if attempt == tries - 1:
                raise
            time.sleep(62 if limited else 5)


def search(query):
    q = urllib.parse.urlencode({"q": query, "sort": "stars", "order": "desc", "per_page": 100})
    return fetch("https://api.github.com/search/repositories?" + q)["items"]


def functions_for(tags, text, kind):
    if kind == "theme":
        return ["appearance"]
    tags = {t.lower() for t in tags}
    found = [k for k, (names, _) in FUNCTIONS.items() if tags & names]
    if not found:  # only vague tags such as "utility": read the description instead
        found = [k for k in FUNCTIONS if FUNCTION_RE[k].search(text)]
    return found or ["other"]


def is_risky(name, desc):
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
    return bool(RISK_RE.search(f"{name} {spaced} {desc}"))


def from_betterdiscord(rows):
    for a in rows:
        kind, desc = a["type"], " ".join((a["description"] or "").split())
        yield {
            "id": f"bd-{a['id']}", "name": a["name"], "kind": kind, "source": "betterdiscord",
            "desc": desc, "author": a["author"]["display_name"],
            # Vencord loads BetterDiscord themes, but not its plugins.
            "works": ["betterdiscord", "vencord"] if kind == "theme" else ["betterdiscord"],
            "fn": functions_for(a["tags"], f"{a['name']} {desc}", kind),
            "style": sorted({t.lower() for t in a["tags"]} & STYLES) if kind == "theme" else [],
            "downloads": a["downloads"], "updated": a["latest_release_date"][:10],
            "url": f"https://betterdiscord.app/{kind}?id={a['id']}",
            "image": "https://betterdiscord.app" + a["thumbnail_url"] if a.get("thumbnail_url") else None,
            "risk": is_risky(a["name"], desc),
        }


def from_vencord(rows):
    for p in rows:
        if p.get("required") or p["name"].startswith("_") or p["filePath"].startswith(("_core", "_api")):
            continue
        yield {
            "id": "vc-" + p["name"], "name": p["name"], "kind": "plugin", "source": "vencord",
            "desc": p["description"], "author": ", ".join(a["name"] for a in p["authors"][:2]),
            "works": ["vencord"], "fn": functions_for(p["tags"], f"{p['name']} {p['description']}", "plugin"),
            "style": [], "builtin": True, "url": "https://vencord.dev/plugins/" + urllib.parse.quote(p["name"]),
            "risk": is_risky(p["name"], p["description"]),
        }


def from_github(curated, today):
    listed = {c["repo"].lower(): c for c in curated["clients"]}
    repos = {}
    for i in range(0, len(curated["clients"]), 8):
        chunk = curated["clients"][i:i + 8]
        for r in search("fork:true " + " ".join("repo:" + c["repo"] for c in chunk)):
            repos[r["full_name"].lower()] = r
    missing = set(listed) - set(repos)
    for name in sorted(missing):
        print("warning: curated repository not found:", name, file=sys.stderr)
    for topic in curated["topics"]:
        for r in search("topic:" + topic):
            repos.setdefault(r["full_name"].lower(), r)

    blocked = {b.lower() for b in [*curated["blocked"], *curated["skipped"]]}
    kinds = {k.lower(): v for k, v in curated["kinds"].items()}
    bad_words = re.compile(r"\b(?:" + "|".join(curated["blocked_words"]) + r")\b")
    cutoff = (today - dt.timedelta(days=curated["max_age_days"])).isoformat()
    for key, r in repos.items():
        desc, topics = " ".join((r["description"] or "").split()), r["topics"]
        c = listed.get(key)
        if key in blocked or r["archived"]:
            continue
        if not c:
            words = f"{r['name']} {desc} {' '.join(topics)}".lower()
            if (r["stargazers_count"] < curated["min_stars"] or r["pushed_at"][:10] < cutoff
                    or bad_words.search(words)):
                continue
            theme = any(t.endswith("theme") or t.endswith("themes") for t in topics)
            plugin = any(t.endswith("plugin") or t.endswith("plugins") for t in topics)
            if key in kinds:
                kind = kinds[key]
            elif theme and r["language"] in ("CSS", "SCSS", "Less"):
                kind = "theme"
            elif plugin and any("betterdiscord" in t or "vencord" in t or "equicord" in t for t in topics):
                kind = "plugin"
            else:
                continue
        works = [m for m in ("betterdiscord", "vencord") if any(m in t for t in topics)]
        yield {
            "id": "gh-" + r["full_name"], "name": c["name"] if c else r["full_name"],
            "kind": c["group"] if c else kind, "source": "github", "desc": desc,
            "author": r["owner"]["login"],
            "works": [] if c else (["betterdiscord", "vencord"] if kind == "theme" else works),
            "about": {"en": c["en"], "ru": c["ru"]} if c else None,
            "fn": [] if c else functions_for([], f"{r['name']} {desc}", kind),
            "style": [], "platforms": c["platforms"] if c else [], "stars": r["stargazers_count"],
            "updated": r["pushed_at"][:10], "repo": r["html_url"],
            "url": c.get("url", r["html_url"]) if c else r["html_url"],
            "risk": c.get("risk", False) if c else is_risky(r["name"], desc),
        }


def md(text, limit=110):
    text = re.sub(r"[|<>\[\]]", " ", text or "")
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def count(n):
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.0f}k" if n >= 1e4 else str(n)


def readme_lists(items, ru):
    t = (lambda en, r: r) if ru else (lambda en, r: en)
    titles = {
        "chat": t("Chat and messages", "Чат и сообщения"), "voice": t("Voice and streaming", "Голос и стримы"),
        "appearance": t("Interface", "Интерфейс"), "media": t("Images and media", "Картинки и медиа"),
        "notifications": t("Notifications", "Уведомления"), "servers": t("Servers and channels", "Серверы и каналы"),
        "privacy": t("Privacy", "Приватность"), "activity": t("Status and activity", "Статус и активность"),
        "friends": t("Friends and members", "Друзья и участники"), "emotes": t("Emoji and stickers", "Эмодзи и стикеры"),
        "shortcuts": t("Shortcuts and search", "Быстрые действия и поиск"),
        "developers": t("For developers", "Для разработчиков"),
    }
    out = []
    for group, title in (("mod", t("Client mods", "Моды клиента")), ("client", t("Alternative clients", "Альтернативные клиенты"))):
        out += [f"### {title}", "", t("| Name | Stars | Platforms | About |", "| Название | Звёзды | Платформы | Описание |"), "|---|--:|---|---|"]
        for i in sorted((i for i in items if i["kind"] == group), key=lambda i: -i["stars"]):
            out.append(f"| [{i['name']}]({i['repo']}) | {i['stars']} | {', '.join(i['platforms'])} | {i['about']['ru' if ru else 'en']}{' ⚠️' if i['risk'] else ''} |")
        out.append("")
    head = [t("| Name | For | Downloads | About |", "| Название | Для | Загрузки | Описание |"), "|---|---|--:|---|"]
    row = lambda i: f"| [{md(i['name'])}]({i['url']}) | {'Vencord' if i['source'] == 'vencord' else 'BetterDiscord' if i['kind'] == 'plugin' else 'BetterDiscord, Vencord'} | {count(i['downloads']) if 'downloads' in i else t('built in', 'встроен')} | {md(i['desc'])} |"
    themes = sorted((i for i in items if i["kind"] == "theme" and "downloads" in i), key=lambda i: -i["downloads"])
    out += [f"### {t('Themes', 'Темы')}", ""] + head + [row(i) for i in themes[:15]] + [""]
    for fn, title in titles.items():
        plugins = [i for i in items if i["kind"] == "plugin" and fn in i["fn"] and not i["risk"]]
        bd = sorted((i for i in plugins if i["source"] == "betterdiscord"), key=lambda i: -i["downloads"])[:6]
        vc = [i for i in plugins if i["source"] == "vencord"][:6]
        out += [f"### {title}", ""] + head + [row(i) for i in bd + vc] + [""]
    return "\n".join(out)


def main():
    curated = json.loads((ROOT / "data/curated.json").read_text(encoding="utf-8"))
    today = dt.datetime.now(dt.timezone.utc).date()
    # Any failed source raises before a file is touched, so a bad run never publishes a half-empty list.
    items = [*from_github(curated, today), *from_betterdiscord(fetch(BD_API)), *from_vencord(fetch(VC_API))]
    for source, least in (("betterdiscord", 100), ("vencord", 80), ("github", 20)):
        n = sum(i["source"] == source for i in items)
        print(f"{source}: {n}")
        if n < least:
            sys.exit(f"{source} returned only {n} entries, nothing was written")
    catalog = {"updated": today.isoformat(), "items": items}
    (ROOT / "docs/catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for name, ru in (("README.md", False), ("README.ru.md", True)):
        path = ROOT / name
        if path.exists():
            text = path.read_text(encoding="utf-8")
            block = f"<!-- list:start -->\n{readme_lists(items, ru)}\n<!-- list:end -->"
            text = re.sub(r"<!-- list:start -->.*<!-- list:end -->", lambda _: block, text, flags=re.S)
            if "/" in os.environ.get("GITHUB_REPOSITORY", ""):
                owner, repo = os.environ["GITHUB_REPOSITORY"].split("/")
                text = text.replace("https://OWNER.github.io/REPO", f"https://{owner.lower()}.github.io/{repo}")
            path.write_text(text, encoding="utf-8", newline="\n")
    print("total:", len(items))


if __name__ == "__main__":
    main()
