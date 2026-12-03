#!/usr/bin/env python3
"""Generate news, publication pages, and homepage updates from Markdown."""

from pathlib import Path
from html import escape
from datetime import date
import re


ROOT = Path(__file__).resolve().parents[1]


def parse(path):
    raw = path.read_text(encoding="utf-8")

    match = re.match(
        r"^---\s*\n(.*?)\n---\s*\n(.*)$",
        raw,
        re.S
    )

    if not match:
        raise ValueError(
            f"{path}: expected YAML-like --- metadata header"
        )

    meta = {}

    for line in match.group(1).splitlines():
        if ":" not in line:
            raise ValueError(
                f"{path}: invalid metadata line: {line}"
            )

        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"')

    for key in ("title", "date", "summary"):
        if not meta.get(key):
            raise ValueError(f"{path}: missing {key}")

    date.fromisoformat(meta["date"])

    return meta, match.group(2)


def inline(text):
    text = escape(text)

    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        lambda m: f'<a href="{m[2]}">{m[1]}</a>',
        text
    )

    text = re.sub(
        r"\*\*(.*?)\*\*",
        r"<strong>\1</strong>",
        text
    )

    text = re.sub(
        r"(?<!\*)\*([^*]+)\*",
        r"<em>\1</em>",
        text
    )

    return text


def render_md(source):
    # HTML blocks are supported for migrated articles.
    # Markdown is used for new entries.

    blocks = re.split(r"\n\s*\n", source.strip())
    out = []

    for block in blocks:
        block = block.strip()

        if not block:
            continue

        if block.startswith("<"):
            out.append(block)

        elif block.startswith("### "):
            out.append(
                "<h3>" + inline(block[4:]) + "</h3>"
            )

        elif block.startswith("## "):
            out.append(
                "<h2>" + inline(block[3:]) + "</h2>"
            )

        elif block.startswith("# "):
            out.append(
                "<h2>" + inline(block[2:]) + "</h2>"
            )

        elif all(
            line.startswith("- ")
            for line in block.splitlines()
        ):
            out.append(
                "<ul>"
                + "".join(
                    "<li>" + inline(line[2:]) + "</li>"
                    for line in block.splitlines()
                )
                + "</ul>"
            )

        else:
            out.append(
                "<p>"
                + inline(" ".join(block.splitlines()))
                + "</p>"
            )

    return "\n".join(out)


def frame(section, title, body, subpage=False):
    prefix = "../" if subpage else ""

    navigation = [
        ("about", "About"),
        ("research", "Research"),
        ("work-packages", "Work packages"),
        ("people", "People"),
        ("publications", "Publications"),
        ("news", "News"),
        ("funding", "Funding"),
    ]

    nav = "".join(
        f'<a href="{prefix}{slug}.html"'
        + (' aria-current="page"' if slug == section else "")
        + f">{label}</a>"
        for slug, label in navigation
    )

    return f"""<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width,initial-scale=1">
    <meta name="description" content="">
    <title>{escape(title)} | MindShift</title>
    <link rel="stylesheet" href="{prefix}styles.css">
</head>

<body>

<a class="skip" href="#main">Skip to content</a>

<header class="header">
    <div class="wrap navwrap">

        <a class="logo"
           href="{prefix}index.html"
           aria-label="MindShift home">
            Mind<span>Shift</span>
        </a>

        <button class="menu"
                aria-controls="navigation"
                aria-expanded="false">
            Menu ☰
        </button>

        <nav id="navigation"
             aria-label="Main navigation">
            {nav}
        </nav>

    </div>
</header>

<main id="main">

    <section class="pagehead">
        <div class="wrap">
            <div class="eyebrow">
                {escape(section.upper())}
            </div>
            <h1>{escape(title)}</h1>
        </div>
    </section>

    {body}

</main>

<footer>
    <div class="wrap foot">

        <div>
            <a class="logo" href="{prefix}index.html">
                Mind<span>Shift</span>
            </a>

            <p>
                Meaning Change in Mental Health Terminology
                and Its Impact on Human–AI Interaction
            </p>
        </div>

        <div>
            <strong>Project</strong>

            <p>
                2027–2029 · RJ P26-0179<br>
                University of Gothenburg
            </p>

            <a href="mailto:pierluigi.cassotti[at]gu.se">
                Contact the principal investigator ↗
            </a>
        </div>

    </div>
</footer>

<script src="{prefix}script.js"></script>

</body>
</html>
"""


def update_homepage(items):
    """
    Update the Latest update card in index.html.

    The newest news article is selected automatically.
    The rest of the homepage remains unchanged.
    """

    homepage = ROOT / "index.html"

    if not homepage.exists():
        raise FileNotFoundError(
            "Cannot update homepage: index.html not found"
        )

    html = homepage.read_text(encoding="utf-8")

    if items:
        meta, slug, category = items[0]

        feature = (
            f'<a class="feature" '
            f'href="news/{escape(slug)}.html">'
            f'<span>{escape(meta["date"])} · '
            f'{escape(category.title())}</span>'
            f'<strong>{escape(meta["title"])}</strong>'
            f'<span>Read announcement →</span>'
            f'</a>'
        )

    else:
        feature = (
            '<a class="feature" href="news.html">'
            '<span>Project news</span>'
            '<strong>No news has been published yet.</strong>'
            '<span>View news →</span>'
            '</a>'
        )

    # Replace only the homepage's featured news card.
    pattern = r'<a class="feature"[^>]*>.*?</a>'

    updated_html, count = re.subn(
        pattern,
        lambda _: feature,
        html,
        count=1,
        flags=re.S
    )

    if count != 1:
        raise ValueError(
            'Cannot update homepage: '
            'the class="feature" news card was not found'
        )

    # Avoid rewriting the file if nothing has changed.
    if updated_html != html:
        homepage.write_text(
            updated_html,
            encoding="utf-8"
        )

        if items:
            print(
                f'Homepage updated: {items[0][0]["title"]}'
            )
        else:
            print("Homepage updated: no news available")

    else:
        print("Homepage: already up to date")


def build(section):
    directory = ROOT / section

    # Ensure the directory exists even when empty.
    directory.mkdir(parents=True, exist_ok=True)

    items = []

    for path in sorted(directory.glob("*.md")):

        if path.name.startswith("_"):
            continue

        meta, source = parse(path)
        slug = path.stem

        default_category = (
            "related"
            if section == "publications"
            else "update"
        )

        category = meta.get(
            "category",
            default_category
        ).lower()

        article_meta = escape(meta["date"])

        if meta.get("authors"):
            article_meta += (
                f' · {escape(meta["authors"])}'
            )

        body = (
            '<section class="section">'
            '<div class="wrap article">'
            f'<p class="meta">{article_meta}</p>'
            f'{render_md(source)}'
            f'<p><a href="../{section}.html">'
            f'← All {section}</a></p>'
            '</div>'
            '</section>'
        )

        article_path = directory / f"{slug}.html"

        article_path.write_text(
            frame(
                section,
                meta["title"],
                body,
                subpage=True
            ),
            encoding="utf-8"
        )

        items.append((meta, slug, category))

    # Remove obsolete generated article pages.
    valid = {slug for _, slug, _ in items}

    for old_page in directory.glob("*.html"):

        if old_page.stem not in valid:
            old_page.unlink()
            print(f"Removed obsolete page: {old_page.name}")

    # Sort newest articles first.
    items.sort(
        key=lambda x: (x[0]["date"], x[1]),
        reverse=True
    )

    def cards(rows):

        if not rows:
            return (
                "<p>No items have been published "
                "in this category yet.</p>"
            )

        entries = "".join(
            f'<a class="entry" '
            f'href="{section}/{escape(slug)}.html">'
            f'<span>{escape(meta["date"])} · '
            f'{escape(category.title())}</span>'
            f'<strong>{escape(meta["title"])}</strong>'
            f'<small>'
            f'{escape(meta.get("authors") or meta["summary"])}'
            f'</small>'
            f'<b>Read more →</b>'
            f'</a>'
            for meta, slug, category in rows
        )

        return f'<div class="entries">{entries}</div>'

    if section == "publications":

        project = [
            item for item in items
            if item[2] in (
                "mindshift",
                "project",
                "output"
            )
        ]

        content = (
            '<section class="section">'
            '<div class="wrap">'
            f'{cards(project)}'
            '</div>'
            '</section>'
        )

        title = "Publications and research outputs"

    else:

        content = (
            '<section class="section">'
            '<div class="wrap">'
            f'{cards(items)}'
            '</div>'
            '</section>'
        )

        title = "Project news"

    # Generate the section's index page.
    index_path = ROOT / f"{section}.html"

    index_path.write_text(
        frame(section, title, content),
        encoding="utf-8"
    )

    print(f"{section}: {len(items)} entries generated")

    # Automatically update the homepage.
    if section == "news":
        update_homepage(items)


if __name__ == "__main__":
    build("news")
    build("publications")
    print("Website build completed successfully.")