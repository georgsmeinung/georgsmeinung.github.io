"""Build resume.html and jorge-nicolau-resume.pdf from jorge-nicolau-resume.md.

The Markdown is the single source of the resume content. This script:
  * rewrites the <main> element of resume.html with that content;
  * renders the PDF in the same visual language (see resume.css next to this
    script) with Microsoft Edge or Google Chrome in headless mode;
  * stamps the Markdown footer with the build date (vYYYY.MMDD), which the PDF
    footer also shows.

Usage (from the repository root):
    python tools/resume-pdf/build.py
    python tools/resume-pdf/build.py --html-only   # write the intermediate PDF HTML only
"""

import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = ROOT / "jorge-nicolau-resume.md"
OUTPUT = ROOT / "jorge-nicolau-resume.pdf"
PAGE = ROOT / "resume.html"

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "google-chrome",
    "chromium",
    "microsoft-edge",
]

# --- Markdown parsing ------------------------------------------------------

def unescape(text):
    """Remove Markdown backslash escapes and trailing hard-break spaces."""
    return re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", text).rstrip()


LINK = re.compile(r"\[`?(.+?)`?\]\((.+?)\)")


def plain(text):
    """Drop Markdown link targets, keeping their labels."""
    return LINK.sub(r"\1", text)


def strip_bold(text):
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text)


def inline(text):
    """Escape for HTML, then render **bold** and [label](url) links."""
    out = html.escape(unescape(text), quote=False)
    out = re.sub(r"\[`?(.+?)`?\]\((.+?)\)", r'<a href="\2">\1</a>', out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    return out


def split_sections(lines):
    """Return (preamble_lines, {SECTION: lines}) using level-2 headings in bold."""
    sections, current, preamble = {}, None, []
    for line in lines:
        m = re.match(r"^## \*\*(.+?)\*\*\s*$", line)
        if m:
            current = m.group(1).strip().upper()
            sections[current] = []
        elif current is None:
            preamble.append(line)
        else:
            sections[current].append(line)
    return preamble, sections


def paragraphs(lines):
    """Group non-empty lines into blocks separated by blank lines."""
    blocks, block = [], []
    for line in lines:
        if line.strip():
            block.append(line.rstrip())
        elif block:
            blocks.append(block)
            block = []
    if block:
        blocks.append(block)
    return blocks


def parse(md):
    lines = md.splitlines()
    footer = ""
    if "---" in [l.strip() for l in lines]:
        cut = max(i for i, l in enumerate(lines) if l.strip() == "---")
        footer = " ".join(l for l in lines[cut + 1:] if l.strip())
        lines = lines[:cut]

    preamble, sections = split_sections(lines)
    pre = paragraphs(preamble)

    name = re.sub(r"^#\s+", "", pre[0][0]).strip()
    role = unescape(re.sub(r"^##\s+", "", pre[1][0]).strip())
    contact = re.findall(r"\[`?(.+?)`?\]\((.+?)\)", " ".join(pre[2]))
    profile = " ".join(unescape(l) for block in pre[3:] for l in block)

    def entries(section_lines):
        out, current = [], None
        for block in paragraphs(section_lines):
            first = block[0]
            if first.startswith("### "):
                heading = unescape(first[4:].strip())
                m = re.match(r"^\*\*(.+?)\*\*\s*(.*)$", heading)
                title, note = (m.group(1), m.group(2)) if m else (heading, "")
                current = {"title": strip_bold(title).strip(), "note": note.strip(),
                           "meta": "", "text": [], "focus": ""}
                out.append(current)
                rest = block[1:]
                if rest:
                    current["meta"] = unescape(rest[0])
                    rest = rest[1:]
                current["text"].extend(rest)
            elif current is not None and first.startswith("**Focus**:"):
                current["focus"] = unescape(" ".join(block)[len("**Focus**:"):].strip())
            elif current is not None and not current["meta"]:
                current["meta"] = unescape(" ".join(block))
            elif current is not None:
                current["text"].extend(block)
        for e in out:
            e["text"] = " ".join(unescape(re.sub(r"^\*\s+", "", l)) for l in e["text"])
        return out

    def key_values(section_lines):
        items = []
        for block in paragraphs(section_lines):
            for line in block:
                m = re.match(r"^\*\*(.+?)\*\*:\s*(.*)$", line.strip())
                if m:
                    items.append((unescape(m.group(1)), unescape(m.group(2))))
        return items

    return {
        "name": name,
        "role": role,
        "contact": contact,
        "profile": profile,
        "experience": entries(sections.get("EXPERIENCE", [])),
        "education": entries(sections.get("EDUCATION", [])),
        "languages": key_values(sections.get("LANGUAGES", [])),
        "skills": key_values(sections.get("SKILLS", [])),
    }


# --- HTML rendering --------------------------------------------------------

def esc(text):
    return html.escape(text, quote=False)


def split_meta(meta):
    """'Capgemini, October 2025 - Current' -> ('Capgemini', 'October 2025 – Current')."""
    m = re.match(r"^(.*?),\s*((?:January|February|March|April|May|June|July|August|"
                 r"September|October|November|December)\s+\d{4}\s*-\s*.+)$", meta)
    if m:
        return m.group(1), m.group(2).replace(" - ", " – ")
    m = re.match(r"^(.*?)\s*\((\d{4}\s*-\s*[^)]+)\)\.?\s*(.*)$", meta)
    if m:
        place = m.group(1) + (", " + m.group(3).rstrip(".") if m.group(3) else "")
        return place, m.group(2).replace(" - ", " – ")
    return meta, ""


def entry_note(e):
    note = e["note"].strip().strip(".").strip()
    if note.startswith("(") and note.endswith(")"):
        note = note[1:-1]
    return note


def render_entries(items):
    parts = []
    for e in items:
        org, date = split_meta(e["meta"])
        org = plain(org)
        note = entry_note(e)
        focus = (f'\n          <p class="entry-focus"><span class="label">Focus</span>{esc(e["focus"])}</p>'
                 if e["focus"] else "")
        parts.append(f"""
        <article class="entry">
          <div class="entry-head">
            <h3>{esc(e["title"])}{f'<span class="entry-note">{esc(note)}</span>' if note else ''}</h3>
            <span class="entry-date">{esc(date)}</span>
          </div>
          <p class="entry-org">{esc(org)}</p>
          <p class="entry-text">{esc(e["text"])}</p>{focus}
        </article>""")
    return "".join(parts)


def render(data):
    contact = "".join(
        f'<a href="{esc(url)}">{esc(label)}</a>' for label, url in data["contact"])
    languages = "".join(
        f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in data["languages"])
    skills = "".join(
        f"<div><h3>{esc(k)}</h3><p>{esc(v)}</p></div>" for k, v in data["skills"])
    footer = ["jorgenicolau.ar", "linkedin.com/in/jorgenicolau/", build_version()]
    css = (HERE / "resume.css").read_text(encoding="utf-8").replace(
        "__FOOTER__", "  \\00B7  ".join(footer))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{esc(data["name"])} — Resume</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=block" rel="stylesheet">
  <style>{css}</style>
</head>
<body>
  <header class="head">
    <h1>{esc(data["name"])}</h1>
    <p class="role">{esc(data["role"])}</p>
    <p class="contact">{contact}</p>
  </header>

  <section class="spec">
    <h2>Profile</h2>
    <div class="spec-body"><p>{esc(data["profile"])}</p></div>
  </section>

  <section class="spec">
    <h2>Experience</h2>
    <div class="spec-body">{render_entries(data["experience"])}
    </div>
  </section>

  <section class="spec">
    <h2>Education</h2>
    <div class="spec-body">{render_entries(data["education"])}
    </div>
  </section>

  <section class="spec">
    <h2>Languages</h2>
    <div class="spec-body"><dl class="languages">{languages}</dl></div>
  </section>

  <section class="spec">
    <h2>Skills</h2>
    <div class="spec-body"><div class="skills">{skills}</div></div>
  </section>
</body>
</html>
"""


# --- Web page (resume.html) ------------------------------------------------

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def short_date(text):
    """'October 2025 – Current' -> 'Oct 2025 – Present'."""
    for month in MONTHS:
        text = text.replace(month, month[:3])
    return text.replace("Current", "Present")


def web_links(text):
    """Escape for HTML and turn Markdown links into external links."""
    return LINK.sub(r'<a href="\2" target="_blank" rel="noopener">\1</a>', esc(text))


def split_items(text):
    """Split a skills line on commas and sentence ends outside parentheses."""
    items, current, depth = [], "", 0
    for i, ch in enumerate(text):
        depth += (ch == "(") - (ch == ")")
        end_of_sentence = ch == "." and (i + 1 == len(text) or text[i + 1] == " ")
        if depth == 0 and (ch == "," or end_of_sentence):
            items.append(current.strip())
            current = ""
        else:
            current += ch
    items.append(current.strip())
    return [item for item in items if item]


def indent(block, spaces):
    pad = " " * spaces
    return "\n".join(pad + line if line else line for line in block.splitlines())


def web_entries(items):
    parts = []
    for e in items:
        org, date = split_meta(e["meta"])
        note = entry_note(e)
        title = esc(e["title"])
        if note:
            title += f'\n    <span class="entry-note">{esc(note)}</span>'
        focus = (f'\n    <p class="entry-focus"><span class="label">Focus</span>{esc(e["focus"])}</p>'
                 if e["focus"] else "")
        parts.append(f"""<article class="entry">
    <div class="entry-head">
        <h3>{title}</h3>
        <span class="entry-date">{esc(short_date(date))}</span>
    </div>
    <p class="entry-org">{web_links(org)}</p>
    <p class="entry-text">{esc(e["text"])}</p>{focus}
</article>""")
    return "\n\n".join(parts)


def web_section(key, title, body):
    return f"""<section class="spec" id="{key}">
    <h2>{title}</h2>
    <div class="spec-body">
{indent(body, 8)}
    </div>
</section>"""


def render_page_main(data):
    role, _, place = data["role"].partition(", ")
    lead = esc(role) + (f" &middot; {esc(place)}" if place else "")
    languages = "\n".join(
        f"<div>\n    <dt>{esc(k)}</dt>\n    <dd>{esc(v)}</dd>\n</div>" for k, v in data["languages"])
    skills = "\n".join(
        f'<div>\n    <h3>{esc(k)}</h3>\n    <ul class="dots">\n        '
        + "".join(f"<li>{esc(item)}</li>" for item in split_items(v))
        + "\n    </ul>\n</div>" for k, v in data["skills"])
    sections = "\n\n".join([
        web_section("profile", "Profile", f"<p>{esc(data['profile'])}</p>"),
        web_section("experience", "Experience", web_entries(data["experience"])),
        web_section("education", "Education", web_entries(data["education"])),
        web_section("languages", "Languages",
                    f'<dl class="languages">\n{indent(languages, 4)}\n</dl>'),
        web_section("skills", "Skills", f'<div class="skills">\n{indent(skills, 4)}\n</div>'),
    ])
    return f"""<main>
        <!-- Generated from jorge-nicolau-resume.md by tools/resume-pdf/build.py: edit the Markdown, not this element. -->
        <section class="hero hero-compact">
            <div class="wrap">
                <h1>Resume</h1>
                <p class="lead">{lead}</p>
                <div class="actions no-print">
                    <a class="more" href="jorge-nicolau-resume.pdf" download>Download PDF</a>
                    <a class="out" href="https://www.linkedin.com/in/jorgenicolau/" target="_blank" rel="noopener">LinkedIn</a>
                    <a class="out" href="https://github.com/georgsmeinung" target="_blank" rel="noopener">GitHub</a>
                </div>
            </div>
        </section>

        <div class="wrap page-end">
{indent(sections, 12)}
        </div>
    </main>"""


def update_page(data):
    """Replace the <main> element of resume.html, keeping the rest of the page."""
    page = PAGE.read_bytes().decode("utf-8")
    updated, count = re.subn(r"<main>.*?</main>", lambda _: render_page_main(data),
                             page, count=1, flags=re.S)
    if count != 1:
        sys.exit(f"No <main> element found in {PAGE}")
    if updated != page:
        PAGE.write_bytes(updated.encode("utf-8"))


# --- PDF -------------------------------------------------------------------

def find_browser():
    for candidate in BROWSERS:
        path = shutil.which(candidate) or (candidate if os.path.isfile(candidate) else None)
        if path:
            return path
    sys.exit("No Edge or Chrome found; use --html-only and print the HTML manually.")


def print_pdf(html_path, pdf_path):
    browser = find_browser()
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([
            browser, "--headless=new", "--disable-gpu", "--no-first-run",
            f"--user-data-dir={profile}",
            "--no-pdf-header-footer", "--virtual-time-budget=8000",
            f"--print-to-pdf={pdf_path}", html_path.as_uri(),
        ], check=True, timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def build_version():
    """The build date as vYYYY.MMDD, so each PDF shows when it was generated."""
    return date.today().strftime("v%Y.%m%d")


def stamp_source():
    """Write the build version into the Markdown footer so both files match."""
    text = SOURCE.read_bytes().decode("utf-8")
    stamped = re.sub(r"`v[\d.]+`", f"`{build_version()}`", text)
    if stamped != text:
        SOURCE.write_bytes(stamped.encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--html-only", action="store_true")
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()

    data = parse(SOURCE.read_text(encoding="utf-8"))
    page = render(data)

    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "resume.html"
        if args.html_only:
            html_path = args.out.with_suffix(".html")
        html_path.write_text(page, encoding="utf-8")
        if args.html_only:
            print(f"Wrote {html_path}")
            return
        print_pdf(html_path, args.out.resolve())
    update_page(data)
    stamp_source()
    print(f"Wrote {args.out} and {PAGE.name}; stamped {SOURCE.name} with {build_version()}")


if __name__ == "__main__":
    main()
