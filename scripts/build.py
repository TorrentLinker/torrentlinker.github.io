"""Build the Pages site from the app checkout using markdown-it-py."""

import argparse
import html
import re
import shutil
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit

from markdown_it import MarkdownIt

REPOSITORY = "https://github.com/TorrentLinker/TorrentLinker"
OUT = Path(__file__).resolve().parents[1] / "docs"
STYLE = """
body {
  max-width:76ch;
  margin:auto;
  padding:1.5rem;
  font:1rem/1.65 Inter,system-ui,sans-serif;
  color:#182328;
}
nav {
  display:flex;
  flex-wrap:wrap;
  gap:1.4rem;
  padding-bottom:1rem;
  border-bottom:1px solid #bac7ca;
}
a {
  color:#075e74;
}
img {
  max-width:100%;
  height:auto;
}
pre {
  padding:1rem;
  background:#f1f5f6;
  overflow:auto;
}
table {
  display:block;
  overflow:auto;
  border-collapse:collapse;
}
th,td {
  padding:.35rem .7rem;
  border:1px solid #ccd5d7;
  text-align:left;
}
h1,h2,h3 {
  line-height:1.2;
}
"""


def write(path, title, body, lang="en"):
    path.parent.mkdir(parents=True, exist_ok=True)
    downloads = "Téléchargements" if lang == "fr" else "Downloads"
    nav = (
        "<nav>"
        '<a href="/">TorrentLinker</a>'
        '<a href="/guide/">Guides</a>'
        f'<a href="/downloads/">{downloads}</a>'
        "</nav>"
    )
    path.write_text(
        (
            "<!doctype html>"
            f'<html lang="{lang}">'
            "<head>"
            '<meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)} · TorrentLinker</title>"
            '<link rel="stylesheet" href="/site.css">'
            "</head>"
            f"<body>{nav}<main>{body}</main>"
            "</body>"
            "</html>\n"
        ),
        encoding="utf-8",
    )


def build(checkout):
    docs = checkout / "docs"
    guides = docs / "guide"
    sources = sorted(p for language in ("en", "fr") for p in (guides / language).glob("*.md"))
    if not sources or not (guides / "fr/demarrage.md").is_file():
        raise ValueError("Expected the bilingual app guides")
    index = {"en": [], "fr": []}
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    for src in sources:
        tokens = md.parse(src.read_text(encoding="utf-8"))
        counts = {}
        for i, t in enumerate(tokens):
            if t.type == "heading_open":
                slug = re.sub(r"[^\w\- ]", "", tokens[i + 1].content.lower()).replace(" ", "-")
                count = counts.get(slug, 0)
                t.attrSet("id", f"{slug}-{count}" if count else slug)
                counts[slug] = count + 1
            for child in t.children or []:
                attr = {"link_open": "href", "image": "src"}.get(child.type)
                if not attr:
                    continue
                url = urlsplit(child.attrGet(attr))
                if url.scheme or url.netloc or not url.path:
                    continue
                target = (src.parent / unquote(url.path)).resolve()
                if target in sources:
                    path = "/" + target.relative_to(docs).with_suffix(".html").as_posix()
                elif target.is_relative_to(guides / "images") and target.is_file():
                    rel = target.relative_to(docs)
                    dest = OUT / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(target, dest)
                    path = "/" + rel.as_posix()
                elif target == docs / "README.md":
                    path = "/guide/"
                elif target == checkout / "README.md" or target == checkout / "README.en.md":
                    path = "/"
                elif target.is_relative_to(checkout) and target.is_dir():
                    path = REPOSITORY + "/tree/main/" + target.relative_to(checkout).as_posix()
                elif target.is_relative_to(checkout) and target.is_file():
                    path = REPOSITORY + "/blob/main/" + target.relative_to(checkout).as_posix()
                else:
                    raise ValueError(f"Unresolved link in {src.name}: {url.path}")
                child.attrSet(
                    attr, urlunsplit(("", "", quote(path, safe=":/"), url.query, url.fragment))
                )
        title = next(
            tokens[i + 1].content
            for i, t in enumerate(tokens)
            if t.type == "heading_open" and t.tag == "h1"
        )
        rel = src.relative_to(docs).with_suffix(".html")
        lang = src.parent.name
        write(OUT / rel, title, md.renderer.render(tokens, md.options, {}), lang)
        index[lang].append((title, rel))
    body = "<h1>Guides</h1>"
    for lang, label in [("fr", "Français"), ("en", "English")]:
        body += (
            f'<section lang="{lang}"><h2>{label}</h2><ul>'
            + "".join(
                f'<li><a href="/{r.as_posix()}">{html.escape(t)}</a></li>'
                for t, r in sorted(index[lang])
            )
            + "</ul></section>"
        )
    write(OUT / "guide/index.html", "Guides", body)
    write(
        OUT / "index.html",
        "TorrentLinker",
        (
            "<h1>TorrentLinker</h1>"
            '<p lang="fr">Gérez vos torrents sur votre ordinateur ou votre serveur.</p>'
            "<p>Manage torrents on your desktop or server.</p>"
            "<p>"
            '<a href="/downloads/">Téléchargements / Downloads</a> · '
            '<a href="/guide/">Guides</a> · '
            '<a href="https://torrentlinker.fr">Communauté / Community</a>'
            "</p>"
        ),
    )
    write(
        OUT / "downloads/index.html",
        "Downloads",
        (
            "<h1>Téléchargements / Downloads</h1>"
            "<p>"
            f'<a href="{REPOSITORY}/releases">GitHub Releases · Windows / Linux / macOS / Companion</a>'
            "</p>"
            "<p>"
            '<a lang="fr" href="/guide/fr/web-docker.html">Installer avec Docker</a> · '
            '<a href="/guide/en/web-docker.html">Install with Docker</a>'
            "</p>"
        ),
    )
    (OUT / "site.css").write_text(STYLE + "\n")
    (OUT / ".nojekyll").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    build(parser.parse_args().checkout.resolve())
