"""Assembles the website into website/dist from the repository, and checks that nothing private is in it.

    python website\\build.py

The build guide page is made from docs/build-guide.md and the pictures come from the repository. The site hosts
no downloads: it sends people to the latest release on GitHub. Nothing is uploaded: see website/README.md.
"""
import html
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "website" / "src"
DIST = ROOT / "website" / "dist"
REPO_URL = "https://github.com/acharlot-SFS/Chirp"      # links to these two are the only places the account name shows
RELEASE_URL = REPO_URL + "/releases/latest"


def read(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def swap(text, old, new, where):
    """Replace, and stop the build if the text to replace is no longer there."""
    if old not in text:
        sys.exit(f"{where} has changed: {old!r} is not in it any more. Update website/build.py.")
    return text.replace(old, new)


# ------------------------------------------------------------------ making copies fit to publish
def strip_png(data):
    """A PNG without its text and EXIF chunks: FreeCAD writes a local path into the title."""
    out, pos = [data[:8]], 8
    while pos < len(data):
        size = int.from_bytes(data[pos:pos + 4], "big")
        if data[pos + 4:pos + 8] not in (b"tEXt", b"iTXt", b"zTXt", b"eXIf"):
            out.append(data[pos:pos + 12 + size])
        pos += 12 + size
    return b"".join(out)


def public_guide():
    """docs/build-guide.md with its links into the repository turned into links that work on the site."""
    text = read(ROOT / "docs" / "build-guide.md")
    edits = [
        ("[`cad/v7/stl/`](../cad/v7/stl/) |\n| CAD model", "In the [build files](./#downloads) |\n| CAD model"),
        ("[`cad/v7/Chirp_handheld_v7.FCStd`](../cad/v7/Chirp_handheld_v7.FCStd) (FreeCAD)",
         "FreeCAD file in the [build files](./#downloads)"),
        ("`Chirp-Setup-<version>.exe` in the latest release of this repository",
         "`Chirp-Setup-<version>.exe`, from the [latest release](./#downloads)"),
        ("from the latest release, run it", "from the [latest release](./#downloads), run it"),
        ("| File in [`cad/v7/stl/`](../cad/v7/stl/) |", "| File in `cad/v7/stl/` of the build files |"),
        ("[`cad/v7/chirp_handheld_v7.py`](../cad/v7/chirp_handheld_v7.py)", "`cad/v7/chirp_handheld_v7.py`"),
        ("[`cad/reference/`](../cad/reference/)", "`cad/reference/`"),
        ("../cad/v7/renders/v7_04_exploded_labeled.png", "img/exploded.png"),
        ("![Wiring diagram](chirp-wiring-diagram-v7.png)",
         "[![Wiring diagram](img/chirp-wiring-diagram-v7.png)](img/chirp-wiring-diagram-v7.svg)"),
        ("[SVG](chirp-wiring-diagram-v7.svg), [PNG](chirp-wiring-diagram-v7.png)",
         "[SVG](img/chirp-wiring-diagram-v7.svg), [PNG](img/chirp-wiring-diagram-v7.png)"),
    ]
    for old, new in edits:
        text = swap(text, old, new, "docs/build-guide.md")
    return text


# ------------------------------------------------------------------ the guide as a page
def inline(text):
    kept = []

    def keep(fragment):
        kept.append(fragment)
        return f"\x00{len(kept) - 1}\x00"

    text = re.sub(r"`([^`]+)`", lambda m: keep(f"<code>{html.escape(m[1])}</code>"), text)
    text = html.escape(text, quote=False)
    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", lambda m: keep(f'<img src="{m[2]}" alt="{m[1]}">'), text)
    text = re.sub(r"\[((?:[^\[\]]|\x00)+)\]\(([^)]+)\)", lambda m: f'<a href="{m[2]}">{m[1]}</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    while "\x00" in text:
        text = re.sub("\x00(\\d+)\x00", lambda m: kept[int(m[1])], text)
    return text


def slug(heading):
    return re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")


def markdown(text):
    """The parts of Markdown the build guide uses. Returns the page body and its section links."""
    lines, out, toc, i = text.split("\n"), [], [], 0
    item = re.compile(r"^(- |\d+\. )")
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            end = next(j for j in range(i + 1, len(lines)) if lines[j].startswith("```"))
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:end])) + "</code></pre>")
            i = end + 1
        elif line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            title = line[level:].strip()
            out.append(f'<h{level} id="{slug(title)}">{inline(title)}</h{level}>')
            if level == 2:
                toc.append(f'<li><a href="#{slug(title)}">{inline(title)}</a></li>')
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([inline(c.strip()) for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head = "".join(f"<th>{c}</th>" for c in rows[0])
            body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows[2:])
            out.append(f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
        elif item.match(line):
            tag = "ul" if line.startswith("- ") else "ol"
            items = []
            while i < len(lines) and (item.match(lines[i]) or lines[i].startswith("  ")):
                if item.match(lines[i]):
                    items.append(item.sub("", lines[i]))
                else:
                    items[-1] += " " + lines[i].strip()
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline(t)}</li>" for t in items) + f"</{tag}>")
        else:
            block = []
            while i < len(lines) and lines[i].strip() and not lines[i].startswith(("#", "|", "```", "- ")):
                block.append(lines[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(block))}</p>")
    return "\n".join(out), "".join(toc)


# ------------------------------------------------------------------ nothing private
def private_words():
    """This PC's user name and every identity in the git history, so that none of them are written down here."""
    def git(*args):
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()

    people = [git("config", "user.name"), git("config", "user.email")]
    people += git("log", "--all", "--format=%an%n%ae%n%cn%n%ce").splitlines()
    words = {os.environ.get("USERNAME", "")}
    for line in set(people):
        if "noreply" not in line and line != "GitHub" and not line.startswith("Claude"):
            words |= {line, line.partition("@")[0]}
    owner = re.search(r"github\.com[/:]([^/]+)/", git("remote", "get-url", "origin"))
    if owner:
        words |= {owner[1], owner[1].partition("-")[0]}
    words = {w.lower() for w in words if len(w) >= 5}
    paths = {"users\\", "users/"}                                      # anyone's home folder
    return words, paths


def check_private(folder):
    """Every file of the site, as text and as UTF-16. The links to the repository and its latest release are the only
    allowed uses of the account name."""
    words, paths = private_words()
    problems = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        data = path.read_bytes()
        for link in (REPO_URL, RELEASE_URL):                     # allowed only as a link's whole address
            data = data.replace(f'href="{link}"'.encode(), b"")
        data = data.lower()
        for word in sorted(words | paths):
            if word.encode() in data or word.encode("utf-16le") in data:
                problems.append(f"{path.relative_to(folder).as_posix()}: contains {word!r}")
                break
    return problems


def main():
    shutil.rmtree(DIST, ignore_errors=True)
    img = DIST / "img"
    img.mkdir(parents=True)

    for name in ("styles.css", "404.html", "_headers"):
        shutil.copyfile(SRC / name, DIST / name)
    mark = re.sub(r"\s*<!--.*?-->", "", read(ROOT / "app" / "chirp.svg"), flags=re.S)
    (DIST / "favicon.svg").write_text(mark, encoding="utf-8")

    pictures = {"handheld.png": SRC / "img/handheld.png",                    # drawn by render_handheld.py
                "exploded.png": ROOT / "cad/v7/renders/v7_04_exploded_labeled.png",
                "app.png": ROOT / "docs/chirp-app.png",
                "chirp-wiring-diagram-v7.png": ROOT / "docs/chirp-wiring-diagram-v7.png"}
    for name, source in pictures.items():
        (img / name).write_bytes(strip_png(source.read_bytes()))
    shutil.copyfile(ROOT / "docs/chirp-wiring-diagram-v7.svg", img / "chirp-wiring-diagram-v7.svg")

    body, toc = markdown(public_guide())
    page = swap(read(SRC / "build.html"), "{{REPO_URL}}", REPO_URL, "website/src/build.html")
    page = page.replace("{{TOC}}", toc).replace("{{GUIDE}}", body)
    (DIST / "build.html").write_text(page, encoding="utf-8")

    size = (img / "handheld.png").read_bytes()[16:24]                       # width and height from the PNG header
    values = {"REPO_URL": REPO_URL, "RELEASE_URL": RELEASE_URL, "HANDHELD_WIDTH": str(int.from_bytes(size[:4], "big")),
              "HANDHELD_HEIGHT": str(int.from_bytes(size[4:], "big"))}
    page = read(SRC / "index.html")
    for key, value in values.items():
        page = swap(page, "{{" + key + "}}", value, "website/src/index.html")
    (DIST / "index.html").write_text(page, encoding="utf-8")

    # links that stay on the site must lead somewhere
    for page in DIST.glob("*.html"):
        for link in re.findall(r'(?:href|src)="([^"]+)"', read(page)):
            link = link.partition("#")[0]
            if not link or "://" in link:
                continue
            if not (DIST / link.lstrip("/")).exists():
                sys.exit(f"{page.name} links to {link}, which is not there.")

    problems = check_private(DIST)
    if problems:
        shutil.rmtree(DIST)
        sys.exit("NOT BUILT, something private would be published:\n  " + "\n  ".join(problems[:20]))
    count = sum(1 for p in DIST.rglob("*") if p.is_file())
    print(f"Built {DIST} ({count} files). Nothing private found.")


if __name__ == "__main__":
    main()
