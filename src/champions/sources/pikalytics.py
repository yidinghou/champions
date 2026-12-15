"""Pikalytics Champions VGC (doubles) usage from pikalytics.com.

Run:  champions sources pikalytics [--limit N] [--refresh] [name ...]

Moves, items, abilities and teammates are from tournament (Limitless) teams, Regulation M-D, "updated daily".
Each row also shows the in-game ladder's share, which we don't read. Natures and Stat Point spreads are from the
game's own Ranked Battle Data. Rank comes from the index page, which lists the top 48 only.
No crawl-delay in robots.txt; we use 2 s between requests.
"""
import json
import re
import sys
from html import unescape
from pathlib import Path

from . import common

FORMAT = "gen9championsvgc2026regmd"
INDEX = "https://www.pikalytics.com/champions"
URL = f"https://www.pikalytics.com/pokedex/{FORMAT}/{{name}}"
DELAY = 2.0
WRAPPERS = [("moves", "moves_wrapper"), ("teammates", "teammate_wrapper"),
            ("items", "items_wrapper"), ("abilities", "abilities_wrapper"), ("natures", "dex_natures_wrapper")]
# A row's first share is the tournament one; teammates show a single number.
ENTRY = re.compile(r'(?:data-name="([^"]+)"|pokedex-inline-text(?:-offset)?">([^<]+)<)'
                   r'.*?(?:pokedex-source-share"[^>]*>|pokedex-inline-right">)([\d.]+)%', re.S)
STATS = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"]
CHAMPIONS = Path(__file__).parent.parent / "data" / "champions.json"


def roster(html):
    return list(dict.fromkeys(unescape(n) for n in re.findall(rf'href="/pokedex/{FORMAT}/([^"?/]+)"', html)))


def index_ranks(html):
    """{name: rank} from the index's cards, which are in usage order."""
    cards = re.findall(rf'href="/pokedex/{FORMAT}/([^"?/]+)" data-usage=', html)
    return {unescape(n): i for i, n in enumerate(cards, 1)}


def newcomers():
    """The regulation's new species, which MunchStats' roster may not have yet."""
    forms = json.loads(CHAMPIONS.read_text())["pokemon"]
    return [f["species"].title() for f in forms if f["new_in_md"] and not f["is_mega"]]


def candidates(home):
    """Pikalytics has no full roster page. Use the links on its index, MunchStats' in-game roster
    (same Showdown-style names, run `champions sources munchstats` first) and the new species; misses are just 404s."""
    names = roster(home)
    ms = common.load("munchstats", "doubles")
    if ms:
        names += [e["name"] for e in ms["pokemon"].values()]
    return list(dict.fromkeys(names + newcomers()))


def section(html, start):
    """The HTML from `id="<start>"` to the next section we parse (or the base stats, after the last one)."""
    i = html.find(f'id="{start}"')
    if i < 0:
        return ""
    ends = [html.find(f'id="{w}"', i + 10) for _, w in WRAPPERS if w != start]
    ends.append(html.find("pokedex-base-stats-section", i))
    ends = [j for j in ends if j > i]
    return html[i:min(ends) if ends else i + 20000]


def spreads(html):
    """{"hp/atk/def/spa/spd/spe": percent}; a stat the row leaves out is 0."""
    out = {}
    for row in section(html, "dex_spreads_wrapper").split("pokedex-sp-row")[1:]:
        points = {stat: n for n, stat in re.findall(r"<b>(\d+)</b> (\w+)", row)}
        share = re.search(r'pokedex-inline-right">([\d.]+)%', row)
        if points and share:
            out["/".join(points.get(s, "0") for s in STATS)] = float(share.group(1))
    return out


def parse(html):
    e = {}
    for field, wrapper in WRAPPERS:
        body = section(html, wrapper)
        # entries are split on the entry class so a missing % can't swallow the next row
        rows = {}
        for chunk in body.split("pokedex-move-entry-new")[1:]:
            if m := ENTRY.search(chunk):
                rows.setdefault(unescape(m.group(1) or m.group(2)).strip(), float(m.group(3)))
        e[field] = rows
    e["spreads"] = spreads(html)
    m = re.search(r'is on ([\d.]+)% of', html)           # the page's FAQ; a rarely used Pokémon has none
    e["usage"] = float(m.group(1)) if m else None
    m = re.search(r'has a ([\d.]+)% winrate', html)
    e["winrate"] = float(m.group(1)) if m else None
    return e


def main(argv=None):
    names, limit, refresh, _ = common.parse_args(sys.argv[1:] if argv is None else argv)
    home = common.get(INDEX, "pikalytics", "_index", DELAY, refresh)
    ranks = index_ranks(home)
    todo = names or candidates(home)
    todo = todo[:limit] if limit else todo
    out = {}
    for i, name in enumerate(todo, 1):
        html = common.get(URL.format(name=name), "pikalytics", name, DELAY, refresh)
        print(f"[{i}/{len(todo)}] {name}{'' if html else ' (404)'}", file=sys.stderr)
        if html:
            e = parse(html)
            e["rank"] = ranks.get(name)
            e["name"] = name
            out[common.key(name)] = e
    path = common.save("pikalytics", "doubles", URL, out,
                       notes="tournament/Limitless teams, Reg M-D; natures and spreads from in-game data")
    print(f"{len(out)} Pokémon -> {path}")


if __name__ == "__main__":
    main()
