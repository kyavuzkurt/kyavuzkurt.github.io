#!/usr/bin/env python3
"""
Build script: converts Markdown posts in _posts/ to HTML pages in blog/.

Usage:
    pip install markdown
    python build.py

Post format (_posts/YYYY-MM-DD-slug.md):
---
title: My Post Title
date: 2025-06-01
excerpt: Optional short description shown on the blog listing.
---

Your content here...
"""

import os
import re
import sys
from pathlib import Path
from datetime import datetime

try:
    import markdown
except ImportError:
    sys.exit("Missing dependency: run  pip install markdown")

POSTS_DIR = Path("_posts")
BLOG_DIR  = Path("blog")
BLOG_HTML = Path("blog.html")

NAV = """\
      <a href="../index.html">Home</a>
      <a href="../portfolio.html">Portfolio</a>
      <a href="../blog.html" class="active">Blog</a>
      <a href="../publications.html">Publications</a>
      <a href="../cv.html">CV</a>"""

SIDEBAR = """\
    <img class="profile-photo" src="../images/profile.png" alt="Kadir Yavuz Kurt">
    <div class="profile-name">Kadir Yavuz Kurt</div>
    <div class="profile-bio">Undergraduate Student/Researcher in Istanbul Technical University</div>
    <div class="profile-meta">
      <span>Istanbul, Turkey</span>
      <span>Istanbul Technical University</span>
    </div>
    <div class="profile-links">
      <a href="mailto:k.yavuzkurt1@gmail.com">k.yavuzkurt1@gmail.com</a>
      <a href="https://github.com/kyavuzkurt" target="_blank" rel="noopener">GitHub</a>
      <a href="https://linkedin.com/in/kyavuzkurt1" target="_blank" rel="noopener">LinkedIn</a>
    </div>"""


def parse_frontmatter(text):
    """Return (meta dict, body string). meta keys: title, date, excerpt."""
    meta = {}
    body = text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                meta[k.strip()] = v.strip()
        body = text[m.end():]
    return meta, body


def slug_from_filename(name):
    """2025-06-01-my-post-title.md -> my-post-title"""
    name = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", name)
    return name.replace(".md", "")


def format_date(date_str):
    """'2025-06-01' -> 'June 1, 2025'"""
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").strftime("%B %-d, %Y")
    except Exception:
        return date_str


def render_post(title, date_str, body_html, slug):
    date_display = format_date(date_str)
    escaped_title = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escaped_title} &mdash; Kadir Yavuz Kurt</title>
  <link rel="stylesheet" href="../style.css">
</head>
<body>

<header>
  <div class="header-inner">
    <a class="site-title" href="../index.html">Kadir Yavuz Kurt</a>
    <nav>
{NAV}
    </nav>
  </div>
</header>

<div class="page">
  <aside class="sidebar">
{SIDEBAR}
  </aside>

  <main class="content">
    <h1>{escaped_title}</h1>
    <div class="post-meta">{date_display}</div>

{body_html}
  </main>
</div>

<footer>
  &copy; 2025 Kadir Yavuz Kurt &mdash;
  <a href="https://github.com/kyavuzkurt" target="_blank" rel="noopener">GitHub</a>
</footer>

</body>
</html>
"""


def rebuild_blog_index(posts):
    """Rewrite blog.html with entries for all posts (newest first)."""
    posts_sorted = sorted(posts, key=lambda p: p["date"], reverse=True)

    items = []
    for p in posts_sorted:
        excerpt = f'\n        <div class="post-excerpt">{p["excerpt"]}</div>' if p.get("excerpt") else ""
        items.append(f"""\
      <li>
        <div class="post-date">{format_date(p["date"])}</div>
        <div class="post-title">
          <a href="blog/{p["slug"]}.html">{p["title"]}</a>
        </div>{excerpt}
      </li>""")

    listing = "\n\n".join(items)

    nav_blog = """\
      <a href="index.html">Home</a>
      <a href="portfolio.html">Portfolio</a>
      <a href="blog.html" class="active">Blog</a>
      <a href="publications.html">Publications</a>
      <a href="cv.html">CV</a>"""

    sidebar_root = """\
    <img class="profile-photo" src="images/profile.png" alt="Kadir Yavuz Kurt">
    <div class="profile-name">Kadir Yavuz Kurt</div>
    <div class="profile-bio">Undergraduate Student/Researcher in Istanbul Technical University</div>
    <div class="profile-meta">
      <span>Istanbul, Turkey</span>
      <span>Istanbul Technical University</span>
    </div>
    <div class="profile-links">
      <a href="mailto:k.yavuzkurt1@gmail.com">k.yavuzkurt1@gmail.com</a>
      <a href="https://github.com/kyavuzkurt" target="_blank" rel="noopener">GitHub</a>
      <a href="https://linkedin.com/in/kyavuzkurt1" target="_blank" rel="noopener">LinkedIn</a>
    </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Blog &mdash; Kadir Yavuz Kurt</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>

<header>
  <div class="header-inner">
    <a class="site-title" href="index.html">Kadir Yavuz Kurt</a>
    <nav>
{nav_blog}
    </nav>
  </div>
</header>

<div class="page">
  <aside class="sidebar">
{sidebar_root}
  </aside>

  <main class="content">
    <h1>Blog</h1>

    <ul class="post-list">
{listing}
    </ul>
  </main>
</div>

<footer>
  &copy; 2025 Kadir Yavuz Kurt &mdash;
  <a href="https://github.com/kyavuzkurt" target="_blank" rel="noopener">GitHub</a>
</footer>

</body>
</html>
"""


def main():
    if not POSTS_DIR.exists():
        print(f"No {POSTS_DIR}/ directory found — nothing to build.")
        return

    md = markdown.Markdown(extensions=["fenced_code", "tables"])

    posts = []
    for path in sorted(POSTS_DIR.glob("*.md")):
        meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))

        title    = meta.get("title", path.stem)
        date_str = meta.get("date", "")
        excerpt  = meta.get("excerpt", "")
        slug     = slug_from_filename(path.name)

        md.reset()
        body_html = md.convert(body)

        out_path = BLOG_DIR / f"{slug}.html"
        out_path.write_text(render_post(title, date_str, body_html, slug), encoding="utf-8")
        print(f"  built  blog/{slug}.html")

        posts.append({"title": title, "date": date_str, "excerpt": excerpt, "slug": slug})

    if posts:
        BLOG_HTML.write_text(rebuild_blog_index(posts), encoding="utf-8")
        print(f"  updated blog.html  ({len(posts)} posts)")
    else:
        print("No .md files found in _posts/")


if __name__ == "__main__":
    main()
