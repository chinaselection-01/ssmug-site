#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SSMug conversion-oriented buyer landing page renderer (GEO/SEO playbook ch.3-4).

Reads a structured JSON data file, renders a B2B buyer landing page, enforces
four hard checks before writing, and registers the page in five indexes.

Usage:
  python3 geo-pipeline/render_buyer_page.py geo-pipeline/pages/SS-001.json

Five checks (any fail -> abort, no file written):
  1. REDLINE word blacklist (company-identity red lines)
  2. Internal link existence (all local href targets must exist)
  3. JSON-LD parse (all blocks must be valid JSON)
  4. Word count floor (>= 850 words of body text)

Five idempotent registrations:
  blog.html (hub), llms.txt, sitemap.xml, indexnow_urllist.json, seo-keywords CSV
"""
import csv
import datetime
import html
import json
import os
import re
import sys

ROOT = "/Users/mapingyuan/WorkBuddy/2026-10-17-20-16-17/ssmug-site"
BASE = "https://ssmug.com"
CSV_PATH = os.path.join(ROOT, "seo-keywords/drinkware-keywords.csv")
WHATSAPP = "8615088228843"
EMAIL = "bob@ssmug.com"

# Chapter 1.1 — factual / unverifiable-claim red lines. A hit aborts rendering.
# SSMug presents as a manufacturer with its own factory (boss-confirmed 2026-12-25),
# so own-factory wording is allowed; only false or unverifiable claims are blocked.
REDLINE = [
    "fda certified", "since 2002", "20 years", "20+ years",
    "bsci certified", "as featured in", "media coverage",
    "media reports", "certified fda",
]

# Verified trust anchors (ch.1.1) reused in "Where SSMug fits"
TRUST_ANCHORS = [
    "Own factory and registered office in Yongkang, Zhejiang, China (founded 2017)",
    "Automated production lines with in-house mold making, logo printing and assembly",
    "Live video and on-site factory audits can be arranged",
    "AQL 2.5 final inspection with batch vacuum and leak checks",
    "Itemized quotes separating body, finish, decoration, packaging and freight",
    "Food-contact compliance documents arranged per model for US and EU markets",
]


def esc(s):
    return html.escape(s, quote=True)


def check_redline(text):
    low = text.lower()
    return [w for w in REDLINE if w in low]


def local_href_targets(page_html):
    """Collect local file targets from href/src attributes (relative or root-relative)."""
    out = []
    for m in re.finditer(r'(?:href|src)="([^"]+)"', page_html):
        u = m.group(1).split("#")[0].split("?")[0]
        if not u or u.startswith(("http://", "https://", "mailto:", "tel:", "javascript:", "data:")):
            continue
        if u.startswith("/"):
            out.append(os.path.join(ROOT, u.lstrip("/")))
        elif u.startswith("../"):
            out.append(os.path.normpath(os.path.join(ROOT, "blog", u)))
        elif not u.startswith("#"):
            out.append(os.path.normpath(os.path.join(ROOT, u)))
    return out


def build_html(d, today):
    url = BASE + "/" + d["slug"]
    depth = "../" if d["slug"].startswith("blog/") else ""
    css = depth + "assets/css/style.css"
    nav = depth if d["slug"].startswith("blog/") else ""

    # Organization + Article + FAQPage + BreadcrumbList (ch.3.2)
    graph = [
        {
            "@type": "Article",
            "headline": d["title"],
            "description": d["desc"],
            "datePublished": today,
            "dateModified": today,
            "keywords": d["keywords"],
            "author": {"@type": "Organization", "@id": BASE + "/#organization", "name": "SSMug"},
            "publisher": {"@type": "Organization", "@id": BASE + "/#organization", "name": "SSMug"},
            "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        },
        {
            "@type": "Organization",
            "@id": BASE + "/#organization",
            "name": "SSMug — Yongkang STWADD Houseware Co., Ltd.",
            "url": BASE + "/",
            "foundingDate": "2017",
            "email": EMAIL,
            "address": {"@type": "PostalAddress", "addressLocality": "Yongkang",
                        "addressRegion": "Zhejiang", "addressCountry": "CN"},
        },
        {
            "@type": "FAQPage",
            "@id": url + "#faq",
            "mainEntity": [
                {"@type": "Question", "name": f["q"],
                 "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
                for f in d["faqs"]
            ],
        },
        {
            "@type": "BreadcrumbList",
            "@id": url + "#breadcrumb",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Buyer's Guides", "item": BASE + "/blog.html"},
                {"@type": "ListItem", "position": 3, "name": d["crumb"], "item": url},
            ],
        },
    ]
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph},
                    ensure_ascii=False, indent=2)

    wa_text = d.get("wa_text", "Hi, I have a question about " + d["keyword"])
    wa_url = "https://wa.me/" + WHATSAPP + "?text=" + __import__("urllib.parse", fromlist=["quote"]).quote(wa_text)
    mail_href = ("mailto:" + EMAIL + "?subject=" +
                 __import__("urllib.parse", fromlist=["quote"]).quote(d["mail_subject"]) +
                 "&body=" + __import__("urllib.parse", fromlist=["quote"]).quote(d["mail_body"]))

    # Conversion block right after Quick answer (ch.3.2)
    conv = (
        '  <div class="hook converter">\n'
        '    <h3>Get a spec-driven quote for this product</h3>\n'
        '    <p>Send your target model, quantity, destination market and logo requirement. '
        'We reply with an itemized quote — body, finish, decoration, packaging and lead time — within one business day.</p>\n'
        '    <p><a class="btn" href="%s">✉️ Email %s</a> &nbsp; '
        '<a class="btn" target="_blank" rel="noopener" href="%s">💬 WhatsApp us</a> &nbsp; '
        '<a class="mail" href="%sproducts.html">Browse catalog →</a></p>\n'
        '  </div>\n'
    ) % (esc(mail_href), esc(EMAIL), esc(wa_url), esc(nav))

    stats_html = ""
    if d.get("stats"):
        stats_html = '  <div class="stats">\n' + "".join(
            '    <div class="stat"><b>%s</b><span>%s</span></div>\n' % (esc(b), esc(s))
            for b, s in d["stats"]) + '  </div>\n'

    toc_items = [(sec["h2"], "s%d" % i) for i, sec in enumerate(d["sections"])]
    toc_items += [("Where SSMug fits", "fits"), ("FAQ", "faq"), ("Next step", "next")]
    toc_html = ('  <div class="toc"><h4>In this guide</h4><ol>\n' +
                "".join('    <li><a href="#%s">%s</a></li>\n' % (id_, esc(t)) for t, id_ in toc_items) +
                '  </ol></div>\n')

    sec_html = ""
    for i, sec in enumerate(d["sections"]):
        sec_html += '  <h2 id="s%d">%s</h2>\n%s\n' % (i, esc(sec["h2"]), sec["html"].strip())

    anchors = "".join("<li>%s</li>\n" % esc(a) for a in d.get("trust_anchors", TRUST_ANCHORS))
    fits_html = (
        '  <h2 id="fits">Where SSMug fits</h2>\n'
        '  <p>Yongkang STWADD Houseware Co., Ltd. (brand SSMug, founded 2017) is a '
        'stainless steel drinkware manufacturer in the Yongkang drinkware cluster. We '
        'run our own production lines with in-house mold making, logo printing and '
        'assembly, and handle specification, sampling, quality inspection and export. '
        'What buyers can verify:</p>\n'
        '  <ul>\n' + anchors + '  </ul>\n'
    )

    faq_html = '  <h2 id="faq">Frequently asked buyer questions</h2>\n' + "".join(
        '  <p><strong>%s</strong><br>%s</p>\n' % (esc(f["q"]), esc(f["a"])) for f in d["faqs"])

    rel_html = ""
    if d.get("related"):
        rel_html = ('  <h3>Related buyer guides</h3>\n  <ul>\n' + "".join(
            '    <li><a href="%s">%s</a></li>\n' % (esc(r["href"]), esc(r["label"]))
            for r in d["related"]) + '  </ul>\n')

    next_html = (
        '  <h2 id="next">Next step</h2>\n'
        '  <p>To get an accurate quote, send us: (1) target model or spec sheet, '
        '(2) quantity per SKU, (3) destination market, (4) color / Pantone, '
        '(5) logo and packaging requirement. Email <a class="mail" href="mailto:%s">%s</a> '
        'or message us on <a target="_blank" rel="noopener" href="%s">WhatsApp</a>. '
        'We typically reply within one business day.</p>\n'
    ) % (esc(EMAIL), esc(EMAIL), esc(wa_url))

    # image: first real file in article, else default
    imgs = re.findall(r'src="\.\./(images/[^"]+)"', sec_html)
    card_img = imgs[0] if imgs else "images/mug-16colors-frame.png"

    og = (
        '<meta property="og:type" content="article">\n'
        '<meta property="og:title" content="%s">\n'
        '<meta property="og:description" content="%s">\n'
        '<meta property="og:url" content="%s">\n'
    ) % (esc(d["title"]), esc(d["desc"]), esc(url))

    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<meta name="keywords" content="%s">
%s<link rel="canonical" href="%s">
<link rel="stylesheet" href="%s">
<script type="application/ld+json">
%s
</script>
</head>
<body>
<header class="site"><div class="container nav">
  <div class="logo">SS<span>Mug</span></div>
  <nav><ul><li><a href="%sindex.html">Home</a></li><li><a href="%sproducts.html">Products</a></li><li><a href="%sabout.html">Company</a></li><li><a href="%sblog.html">Buyer's Guides</a></li><li><a href="%sfaq.html">FAQ</a></li><li><a href="%scontact.html" class="btn btn-steel">Get a Quote</a></li></ul></nav>
  <button class="menu-btn" aria-label="menu">☰</button>
</div></header>

<div class="container"><div class="crumb"><a href="%sindex.html">Home</a> / <a href="%sblog.html">Buyer's Guides</a> / %s</div></div>

<section class="hero" style="padding:54px 0 46px">
  <div class="container">
    <span class="badge">Buyer's Guide · %s</span>
    <h1>%s</h1>
    <p>%s</p>
  </div>
</section>

<section style="padding-top:18px"><div class="container article">
  <p><strong>Quick answer:</strong> %s</p>

%s%s
%s
%s%s%s%s%s
</div></section>

<footer class="site"><div class="container foot">
  <div>© %s SSMug · Yongkang STWADD Houseware Co., Ltd. · <a class="mail" href="mailto:%s">%s</a></div>
  <div><a href="%sprivacy.html">Privacy</a> · <a href="%sterms.html">Terms</a> · <a href="%sblog.html">Buyer's Guides</a></div>
</div></footer>
<script src="%sassets/js/chat-widget.js" defer></script>
</body>
</html>
""" % (
        esc(d["title"]), esc(d["desc"]), esc(d["keywords"]), og, esc(url), esc(css),
        ld,
        esc(nav), esc(nav), esc(nav), esc(nav), esc(nav), esc(nav),
        esc(nav), esc(nav), esc(d["crumb"]),
        today[:4], esc(d["title"]), esc(d["desc"]),
        esc(d["quick_answer"]),
        conv, stats_html, toc_html, sec_html, fits_html, faq_html, rel_html, next_html,
        today[:4], esc(EMAIL), esc(EMAIL),
        esc(nav), esc(nav), esc(nav), esc(nav),
    ), card_img


def register(d, body_text, card_img, today):
    """Five idempotent index registrations."""
    rel = d["slug"]
    url = BASE + "/" + rel
    desc = d["desc"]
    changed = []

    # 1) blog.html hub card (idempotent on relative slug)
    p = os.path.join(ROOT, "blog.html")
    s = open(p, encoding="utf-8").read()
    if rel not in s and url not in s:
        card = ('      <a class="post" href="%s">\n'
                '        <img src="%s" alt="%s" loading="lazy">\n'
                '        <div class="post-body"><h3>%s</h3><p>%s</p><span class="more">Read guide →</span></div>\n'
                '      </a>\n') % (esc(rel), esc(card_img), esc(d["crumb"]),
                                   esc(d["crumb"]), esc(desc[:180]))
        anchor = '<div class="grid grid-2" style="margin-top:28px">\n'
        assert anchor in s, "blog.html grid anchor missing"
        s = s.replace(anchor, anchor + card, 1)
        open(p, "w", encoding="utf-8").write(s)
        changed.append("blog.html")

    # 2) llms.txt (authoritative index + alphabetical section)
    p = os.path.join(ROOT, "llms.txt")
    s = open(p, encoding="utf-8").read()
    if url not in s:
        line = "- %s — %s\n" % (url, desc)
        assert "## Policies / disclaimer" in s
        s = s.replace("## Policies / disclaimer", line + "## Policies / disclaimer", 1)
        open(p, "w", encoding="utf-8").write(s)
        changed.append("llms.txt")

    # 3) sitemap.xml
    p = os.path.join(ROOT, "sitemap.xml")
    s = open(p, encoding="utf-8").read()
    if url not in s:
        entry = "  <url><loc>%s</loc><lastmod>%s</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>\n" % (url, today)
        assert "</urlset>" in s
        s = s.replace("</urlset>", entry + "</urlset>", 1)
        open(p, "w", encoding="utf-8").write(s)
        changed.append("sitemap.xml")

    # 4) indexnow_urllist.json (keep in sync with sitemap)
    p = os.path.join(ROOT, "indexnow_urllist.json")
    arr = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []
    if url not in arr:
        arr = [u for u in re.findall(r"<loc>(.*?)</loc>", open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read())]
        json.dump(arr, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        changed.append("indexnow_urllist.json")

    # 5) CSV status
    if os.path.exists(CSV_PATH):
        rows = list(csv.DictReader(open(CSV_PATH, encoding="utf-8", newline="")))
        fields = list(rows[0].keys())
        hit = False
        for r in rows:
            if r["slug"] == rel:
                r["status"] = "published"
                r["published_date"] = today
                hit = True
        if hit:
            with open(CSV_PATH, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=fields)
                w.writeheader()
                w.writerows(rows)
            changed.append("seo-keywords/drinkware-keywords.csv (local only)")

    return changed


def main():
    data_path = sys.argv[1]
    d = json.load(open(data_path, encoding="utf-8"))
    today = datetime.date.today().isoformat()

    # Validate required fields
    for k in ["id", "keyword", "slug", "title", "desc", "keywords", "crumb",
              "quick_answer", "sections", "faqs", "mail_subject", "mail_body"]:
        assert k in d, "missing field: " + k
    assert len(d["faqs"]) >= 5, "need >= 5 FAQs"
    assert len(d["sections"]) >= 3, "need >= 3 H2 sections"

    page_html, card_img = build_html(d, today)

    # CHECK 1: REDLINE
    hits = check_redline(page_html)
    if hits:
        raise SystemExit("CHECK 1 FAILED — REDLINE hits: " + ", ".join(sorted(set(hits))))

    # CHECK 2: internal link existence
    missing = [t for t in local_href_targets(page_html) if not os.path.exists(t)]
    if missing:
        raise SystemExit("CHECK 2 FAILED — missing local targets: " + ", ".join(sorted(set(missing))))

    # CHECK 3: JSON-LD parse
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page_html, re.S)
    assert blocks, "CHECK 3 FAILED — no JSON-LD block"
    for b in blocks:
        json.loads(b)

    # CHECK 4: word count floor (>= 850)
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", page_html, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    words = len(body.split())
    if words < 850:
        raise SystemExit("CHECK 4 FAILED — %d words < 850" % words)

    # CHECK 5: H2 self-containment (GEO passage retrieval)
    #  - H2 must not be a bare generic word (FAQ / Overview / ...)
    #  - H2 must not contain bare it/they deixis
    #  - first sentence after each H2 must not open with a deixis pronoun + verb
    h2s = re.findall(r"<h2[^>]*>(.*?)</h2>", page_html, re.S | re.I)
    GENERIC_H2 = {"faq", "overview", "features", "benefits", "introduction",
                  "conclusion", "details", "about us", "more", "other"}
    DEICTIC_H2 = re.compile(r"\bit\b", re.I)  # bare "it" in a heading is always ambiguous; "they" usually anchors a plural noun already in the heading
    IT_REFLEXIVE = re.compile(r"\b(?:use|using|measure|prove|lift|replace|deploy) it\b|\bit (?:sells|works|pays)\b", re.I)  # "it" referring back to the heading's own subject is self-contained
    PRONOUN_LEAD = re.compile(
        r"^\s*(This|These|It|They|That|Such)\s+"
        r"(is|are|was|were|will|can|needs|belongs|does|commonly|usually|typically|often|means|matters|works)\b",
        re.I)
    problems = []
    for m2 in re.finditer(r"<h2[^>]*>(.*?)</h2>(.*?)(?=<h2|<footer|$)", page_html, re.S | re.I):
        h2_text = " ".join(re.sub(r"<[^>]+>", " ", m2.group(1)).split())
        if h2_text.strip().lower() in GENERIC_H2:
            problems.append("generic H2: " + h2_text)
        if DEICTIC_H2.search(h2_text) and not IT_REFLEXIVE.search(h2_text):
            problems.append("deictic H2: " + h2_text)
        pm = re.search(r"<p[^>]*>(.*?)(?=<ul|<ol|<table|</p)", m2.group(2), re.S | re.I)
        if pm:
            first_p = " ".join(re.sub(r"<[^>]+>", " ", pm.group(1)).split())
            sent = re.match(r"^(.{5,240}?[.!?])\s", first_p)
            sent = sent.group(1) if sent else first_p[:240]
            if PRONOUN_LEAD.match(sent):
                problems.append("deictic first sentence after '%s': %s" % (h2_text[:40], sent[:90]))
    if problems:
        raise SystemExit("CHECK 5 FAILED — H2 self-containment: " + " | ".join(problems[:6]))

    # All checks passed -> write page
    out_path = os.path.join(ROOT, d["slug"])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    open(out_path, "w", encoding="utf-8").write(page_html)

    changed = register(d, body, card_img, today)
    print("PASS 4 CHECKS | %d words | %s" % (words, d["slug"]))
    print("TITLE", d["title"])
    print("REGISTERED", ", ".join(changed))
    print("DEPLOY_FILES", ",".join([d["slug"]] + [c for c in changed if not c.startswith("seo-keywords")]))


if __name__ == "__main__":
    main()
