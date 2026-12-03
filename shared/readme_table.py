#!/usr/bin/env python3
"""Write the README's table of skills from each skill's provenance lines (SKILL.md metadata):

    upstream: midasmatterhorn/artcraft-skills@<full sha> <app>/
    app: <App> <version> (<the app's 9-character source commit>)

so the table can't drift from what the skills say they were tested with. The owner, 2026-12-03: "the
readme for *-lite could use a hash tracking system kind of like the upstream one" (upstream's table:
App | What it's for | Skill | Skill based on `0.23.1 @ 45066c4` | GitHub).

    python3 shared/readme_table.py           rewrite the table in README.md (between the markers)
    python3 shared/readme_table.py --check   exit 1 if README.md's table isn't what this writes

tests/test_shared.py runs the check. A new skill needs a line in PURPOSE (the test says so).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
START, END = "<!-- skills table: written by shared/readme_table.py -->", "<!-- end of skills table -->"
APP_REPO = "https://github.com/storytold/{name}"
UPSTREAM = "https://github.com/midasmatterhorn/artcraft-skills/tree/{sha}/{folder}"

# The skill folder, what the app is like, and what the skill is for; the table keeps this order.
PURPOSE = [
    ("photocraft-lite", "Photoshop", "edit pictures: cut-outs, layers, text, memes, retouching"),
    ("filmcraft-lite", "Premiere Pro", "edit video: cuts, effects, titles, subtitles, narration, music"),
    ("lightcraft-lite", "Lightroom", "develop photos: looks, light and colour, crops for social, batches"),
    ("effectcraft-lite", "After Effects", "motion graphics: animated titles, lower thirds, logo reveals, ad bumpers"),
    ("anicraft-lite", "Adobe Animate", "2D animation: tweens, stickers, game sprites and sprite sheets"),
    ("soundcraft-lite", "Audition / Logic Pro", "audio and music: podcasts, beats and melodies, game sounds, loudness"),
    ("texturecraft-lite", "Substance 3D Painter", "texture 3D models for game engines: smart materials, wear, decals"),
    ("materialcraft-lite", "Substance 3D Designer", "tileable PBR materials for games: bricks, tiles, wood, stone..."),
    ("vectorcraft-lite", "Illustrator", "vector art: logos, icon sets, stickers, traced pictures, @2x/@3x exports"),
    ("designcraft-lite", "InDesign", "page layout: flyers, posters, menus, newsletters, business cards, print PDFs"),
    ("figcraft-lite", "Figma", "UI design: app screens, game menus and HUDs, components, design tokens"),
    ("pdfcraft-lite", "Acrobat Pro", "PDFs: merge, split, stamp, number, fill forms, sign, redact, OCR, protect"),
    ("wordcraft-lite", "Word", "documents: letters, CVs, reports with contents, screenplays, mail merge"),
    ("deckcraft-lite", "PowerPoint", "slide decks from an outline: charts, tables, diagrams, notes, transitions"),
    ("gridcraft-lite", "Excel", "spreadsheets: budgets, trackers, checked formulas, charts, pivots, CSV cleanup"),
    ("cadcraft-lite", "AutoCAD", "2D drafting: floor plans, laser-cut DXF parts, dimensioned drawings, level blockouts"),
    ("craft-anything-lite", "", "inspect your own files, builds, game packs and saves; extract your assets; reports"),
]

UP_LINE = re.compile(r"^\s*upstream: midasmatterhorn/artcraft-skills@([0-9a-f]{40}) ([a-z-]+)/\s*$", re.M)
APP_LINE = re.compile(r"^\s*app: ([A-Za-z ]+) (\d+\.\d+\.\d+) \(([0-9a-f]{9})\)\s*$", re.M)


class Problem(Exception):
    pass


def provenance(skill: str) -> tuple[str, str, str, str, str]:
    """(App, version, source commit, upstream sha, upstream folder) from the skill's SKILL.md metadata."""
    text = (ROOT / skill / "SKILL.md").read_text()
    front = text.split("\n---", 1)[0]
    up, app = UP_LINE.search(front), APP_LINE.search(front)
    if not (up and app):
        raise Problem(f"{skill}/SKILL.md: its metadata needs an upstream: and an app: line")
    return app[1], app[2], app[3], up[1], up[2]


def table() -> str:
    """The table, markers included."""
    skills = sorted(p.parent.name for p in ROOT.glob("*-lite/SKILL.md"))
    named = [s for s, _, _ in PURPOSE]
    new = [s for s in skills if s not in named]
    if new:
        raise Problem(f"add {', '.join(new)} to PURPOSE in shared/readme_table.py")
    rows = [START, "| App | What it's for | Skill | Tested with | Based on | GitHub |",
            "|---|---|---|---|---|---|"]
    for skill, like, purpose in PURPOSE:
        if skill not in skills:
            raise Problem(f"PURPOSE in shared/readme_table.py names {skill}, which has no SKILL.md")
        app, version, commit, sha, folder = provenance(skill)
        name = skill.removesuffix("-lite")
        repo = APP_REPO.format(name=name)
        what = f"{purpose[0].upper()}{purpose[1:]}" + (f" (like {like})" if like else "")
        tested = f"[{version}&nbsp;@&nbsp;`{commit[:7]}`]({repo}/tree/{commit})"
        based = f"[artcraft-skills&nbsp;@&nbsp;`{sha[:7]}`]({UPSTREAM.format(sha=sha, folder=folder)})"
        rows.append(f"| **{app}** | {what} | [`{skill}`]({skill}) | {tested} | {based} | [GitHub]({repo}) |")
    return "\n".join(rows + [END])


def written(readme: str) -> str:
    """README text with its table replaced by table()."""
    if readme.count(START) != 1 or readme.count(END) != 1 or readme.index(START) > readme.index(END):
        raise Problem(f"README.md needs the markers {START} and {END}, once each, in that order")
    before, rest = readme.split(START, 1)
    return before + table() + rest.split(END, 1)[1]


def main() -> int:
    readme = README.read_text()
    try:
        new = written(readme)
    except Problem as e:
        print(f"error: {e}")
        return 1
    if "--check" in sys.argv[1:]:
        if new != readme:
            print("README.md's table is out of date: run python3 shared/readme_table.py")
            return 1
        print("ok  README.md's table matches the skills")
        return 0
    if new != readme:
        README.write_text(new)
        print("updated README.md's table")
    else:
        print("ok  README.md's table was already current")
    return 0


if __name__ == "__main__":
    sys.exit(main())
