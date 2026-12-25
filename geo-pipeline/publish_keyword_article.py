#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Register a keyword-driven GEO article across ssmug.com indexes and mark the
keyword row as published. Reusable by the daily automation.

Usage:
  python3 geo-pipeline/publish_keyword_article.py <slug-filename> "<short description>"
Example:
  python3 geo-pipeline/publish_keyword_article.py blog/insulated-camp-mug-with-lid-wholesale.html "Buyer's guide..."
"""
import csv
import os
import re
import sys

ROOT = "/Users/mapingyuan/WorkBuddy/2026-10-17-20-16-17/ssmug-site"
CSV_PATH = os.path.join(ROOT, "seo-keywords/drinkware-keywords.csv")


def main():
    rel = sys.argv[1].lstrip("/")
    desc = sys.argv[2] if len(sys.argv) > 2 else ""
    base = os.path.basename(rel)
    url = "https://ssmug.com/" + rel
    article = open(os.path.join(ROOT, rel), encoding="utf-8").read()

    title = re.search(r"<title>(.*?)</title>", article, re.S).group(1).strip()
    # image: first ../images/... in article
    m = re.search(r'<img src="\.\./(images/[^"]+)"', article)
    img = m.group(1) if m else "images/mug-16colors-frame.png"
    # crumb label from JSON-LD last BreadcrumbList item
    m = re.search(r'"position":3,"name":"([^"]+)"', article)
    crumb = m.group(1) if m else title[:60]

    changed = []

    # 1) blog.html card
    p = os.path.join(ROOT, "blog.html")
    s = open(p, encoding="utf-8").read()
    if url not in s:
        card = ('      <a class="post" href="%s">\n'
                '        <img src="%s" alt="%s" loading="lazy">\n'
                '        <div class="post-body"><h3>%s</h3><p>%s</p><span class="more">Read report →</span></div>\n'
                '      </a>\n') % (rel, img, crumb.replace('"', "&quot;"),
                                   crumb.replace('"', "&quot;"), desc.replace('"', "&quot;"))
        anchor = '<div class="grid grid-2" style="margin-top:28px">\n'
        assert anchor in s, "blog.html grid anchor not found"
        s = s.replace(anchor, anchor + card, 1)
        open(p, "w", encoding="utf-8").write(s)
        changed.append("blog.html")

    # 2) sitemap.xml
    p = os.path.join(ROOT, "sitemap.xml")
    s = open(p, encoding="utf-8").read()
    if url not in s:
        entry = "  <url><loc>%s</loc><changefreq>monthly</changefreq><priority>0.7</priority></url>\n" % url
        assert "</urlset>" in s
        s = s.replace("</urlset>", entry + "</urlset>", 1)
        open(p, "w", encoding="utf-8").write(s)
        changed.append("sitemap.xml")

    # 3) llms.txt
    p = os.path.join(ROOT, "llms.txt")
    s = open(p, encoding="utf-8").read()
    if url not in s:
        line = "- %s — %s\n" % (url, desc)
        assert "## Policies / disclaimer" in s
        s = s.replace("## Policies / disclaimer", line + "## Policies / disclaimer", 1)
        open(p, "w", encoding="utf-8").write(s)
        changed.append("llms.txt")

    # 4) CSV status
    if os.path.exists(CSV_PATH):
        rows = list(csv.DictReader(open(CSV_PATH, encoding="utf-8", newline="")))
        fields = list(rows[0].keys())
        for r in rows:
            if r["slug"] == rel:
                r["status"] = "published"
                r["published_date"] = __import__("datetime").date.today().isoformat()
        with open(CSV_PATH, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        changed.append("seo-keywords/drinkware-keywords.csv")

    print("REGISTERED", rel)
    print("TITLE", title)
    print("CHANGED", ", ".join(changed))
    print("DEPLOY_FILES", ",".join([rel] + changed))


if __name__ == "__main__":
    main()
