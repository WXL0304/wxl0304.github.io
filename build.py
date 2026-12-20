"""Build the site from content.json: English at /, Chinese at /zh/, carbon notes at /carbon/. Standard library only.

  python build.py            write the pages
  python build.py --check    fail if the pages do not match content.json
"""
import csv
import hashlib
import json
import re
import sys
from datetime import date
from html import escape as e
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = "https://wxl0304.github.io"
LABELS = {
    "en": dict(skip="Skip to content", about="About", focus="Focus areas", projects="Featured projects", lab="Lab experiments", hub="AI Skills Hub", research="Research and insights",
               experience="Professional experience", education="Education", certifications="Certifications", contact="Contact", other="中文", code="Code", demo="Demo", case="Case study", result="Tested",
               menu="Menu", main_nav="Main", carbon="Carbon notes", email="Email",
               lab_text="Early experiments. The tests so far record time and effort, not yet quality.",
               nav=dict(projects="Projects", research="Research", experience="Background", contact="Contact")),
    "zh": dict(skip="跳到正文", about="关于我", focus="专注方向", projects="精选项目", lab="实验项目", hub="AI Skills Hub", research="研究与洞察",
               experience="工作经历", education="学历", certifications="证书", contact="联系方式", other="English", code="代码", demo="演示", case="案例", result="测试结果",
               menu="菜单", main_nav="主导航", carbon="碳市场笔记（英文）", email="邮箱",
               lab_text="早期实验：目前的测试记录的是耗时和投入，还不是质量。",
               nav=dict(projects="项目", research="研究", experience="经历", contact="联系")),
}
# Sections that get a link in the menu. Education and certificates sit under Background.
IN_NAV = ("about", "projects", "hub", "research", "experience", "contact")


def head(title, desc, url, up, version, extra=""):
    """The <head> shared by every page. Scripts are not allowed (see the Content-Security-Policy)."""
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'">
<link rel="canonical" href="{url}">
{extra}<meta property="og:type" content="website">
<meta property="og:site_name" content="XLWave Labs">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/assets/og.png">
<meta property="og:image:alt" content="XLWave Labs. Turning Ideas Into Intelligent Systems.">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{up}assets/icon.svg?v={version}" type="image/svg+xml">
<link rel="preload" href="{up}assets/fonts/space-grotesk.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}assets/tokens.css?v={version}">
<link rel="stylesheet" href="{up}assets/site.css?v={version}">"""


def header(t, brand_href, up, links, lang_link):
    """One list of links, shown in a row on wide screens and behind a Menu button on narrow ones (no script needed)."""
    items = "".join(f'<a href="{e(h)}">{e(n)}</a>' for h, n in links)
    return (f'<header><div class="wrap"><a class="brand" href="{brand_href}"><img src="{up}assets/icon.svg" alt="" width="28" height="28">XLWave Labs</a>'
            f'<nav class="wide" aria-label="{t["main_nav"]}">{items}</nav>'
            f'<details class="menu"><summary>{t["menu"]}</summary><nav aria-label="{t["main_nav"]}">{items}</nav></details>{lang_link}</div></header>')


def project(p, t, v, a, up, version):
    name = v(p["name"])
    links = " ".join(f'<a href="{e(p[k])}">{t[k]}<span class="sr">: {name}</span></a>' for k in ("demo", "code", "case") if p.get(k))
    return (f'<article><img src="{up}assets/media/{p["cover"]}?v={version}" alt="{v(p["alt"])}" width="1200" height="750" loading="lazy"><div><h3>{name}</h3><p>{v(p["text"])}</p>'
            f'<p class="result"><strong>{t["result"]}:</strong> {v(p["result"])}</p><p class="links">{links}</p></div></article>')


def page(c, lang, version):
    t, up = LABELS[lang], "" if lang == "en" else "../"
    here = SITE + ("/" if lang == "en" else "/zh/")
    v = lambda o: e(o[lang])
    a = lambda url, text: f'<a href="{e(url)}">{e(text)}</a>'
    contact = [{"name": t["email"] + ": " + c["email"], "url": "mailto:" + c["email"]}] if c.get("email") else []
    contact += c["contact"]
    featured = [p for p in c["projects"] if not p.get("lab")]
    lab = [p for p in c["projects"] if p.get("lab")]
    summary = c["carbon"]["lede"].split(". ")[0] + "." if lang == "en" else "依据一手来源撰写的碳市场短笔记，含新笔记和订阅信息。"
    carbon = f'<li><h3><a href="{SITE}/carbon/">{e(t["carbon"])}</a></h3><p>{e(summary)}</p></li>'
    sections = [("about", t["about"], "".join(f"<p>{v(p)}</p>" for p in c["about"]) + ("<p class=\"links\">" + " ".join(a(x["url"], x["name"]) for x in c.get("about_links", [])) + "</p>" if c.get("about_links") else "")),
                ("focus", t["focus"], '<ul class="focus">' + "".join(f"<li><h3>{v(f['name'])}</h3><p>{v(f['text'])}</p></li>" for f in c["focus"]) + "</ul>"),
                ("projects", t["projects"], '<div class="projects">' + "".join(project(p, t, v, a, up, version) for p in featured) + "</div>")]
    if lab:
        sections.append(("lab", t["lab"], f'<p class="intro">{t["lab_text"]}</p><div class="projects">' + "".join(project(p, t, v, a, up, version) for p in lab) + "</div>"))
    sections += [("hub", t["hub"], f"<p>{v(c['hub']['text'])}</p><p>{a(c['hub']['url'], c['hub']['link'][lang])}</p>"),
                 ("research", t["research"], '<ul class="list">' + "".join(f"<li><h3>{a(r['url'], r['name'][lang])}</h3><p>{v(r['text'])}</p></li>" for r in c["research"]) + carbon + "</ul>")]
    # These appear only when the owner has confirmed entries in content.json.
    for key in ("experience", "education", "certifications"):
        if c[key]:
            sections.append((key, t[key], '<ul class="list">' + "".join(f"<li><h3>{v(x['name'])}</h3><p>{v(x['text'])}</p></li>" for x in c[key]) + "</ul>"))
    sections.append(("contact", t["contact"], "<p class=\"links\">" + " ".join(a(x["url"], x["name"]) for x in contact) + "</p>"))
    links = [("#" + i, t["nav"].get(i, name)) for i, name, _ in sections if i in IN_NAV]
    body = "".join(f'<section id="{i}"><h2>{e(name)}</h2>{html}</section>' for i, name, html in sections)
    data = json.dumps({"@context": "https://schema.org", "@type": "Organization", "name": "XLWave Labs", "url": SITE + "/", "logo": SITE + "/assets/icon.svg",
                       "description": c["tagline"][lang], "sameAs": ["https://github.com/WXL0304"]}, ensure_ascii=False).replace("<", "\\u003c")
    alternates = (f'<link rel="alternate" hreflang="en" href="{SITE}/">\n<link rel="alternate" hreflang="zh" href="{SITE}/zh/">\n'
                  f'<link rel="alternate" hreflang="x-default" href="{SITE}/">\n')
    status = f"<p>{v(c['status'])}</p>" if c["status"][lang] else ""
    subtitle = f'<p class="sub">{e(c["headline_zh"])}</p>' if lang == "zh" else ""
    lang_link = f'<a class="lang" href="{"zh/" if lang == "en" else "../"}" hreflang="{"zh" if lang == "en" else "en"}">{t["other"]}</a>'
    return f"""<!DOCTYPE html>
<html lang="{'en' if lang == 'en' else 'zh-CN'}">
<head>
{head(c['title'][lang], c['tagline'][lang], here, up, version, alternates)}
<script type="application/ld+json">{data}</script>
</head>
<body>
<a class="skip" href="#main">{t['skip']}</a>
{header(t, "#top", up, links, lang_link)}
<main id="main">
<section id="top" class="hero"><div class="wrap"><p class="who">XLWave Labs</p><h1 lang="en">{v(c['headline'])}</h1>{subtitle}<p>{v(c['tagline'])}</p>{status}<p class="actions"><a class="button" href="#projects">{t['projects']}</a><a class="button ghost" href="{e(c['hub']['url'])}">{t['hub']}</a><a class="button ghost" href="#contact">{t['contact']}</a></p></div></section>
<div class="wrap">
{body}
</div>
</main>
<footer><div class="wrap"><p>{v(c['footer'])}</p></div></footer>
</body>
</html>
"""


# Carbon notes: English only, written in Markdown in content/carbon/<slug>/README.md with a sources table beside it.

def long_date(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def inline(text, sources):
    """Escape a line of Markdown, then add bold, links and [E1]-style source links."""
    out = e(text, quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"\[([^\]]+)\]\((https://[^)\s]+)\)", r'<a href="\2">\1</a>', out)
    return re.sub(r"\[(E\d+)\]", lambda m: f'<a class="cite" href="#{m[1]}">[{m[1]}]</a>' if m[1] in sources else m[0], out)


def markdown(text, sources):
    """Enough Markdown for a research note: ## headings, paragraphs and - lists. The first # heading and the dateline are dropped (the page writes them)."""
    html, para, items = [], [], []

    def flush():
        if para:
            html.append(f"<p>{inline(' '.join(para), sources)}</p>")
            para.clear()
        if items:
            html.append("<ul>" + "".join(f"<li>{inline(i, sources)}</li>" for i in items) + "</ul>")
            items.clear()
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("## "))
    for line in lines[start:]:
        if line.startswith("## "):
            flush()
            html.append(f"<h2>{inline(line[3:], sources)}</h2>")
        elif line.startswith("- "):
            if para:
                flush()
            items.append(line[2:])
        elif not line.strip():
            flush()
        else:
            para.append(line.strip())
    flush()
    return "".join(html)


def carbon_shell(c, title, desc, url, depth, body, version):
    up = "../" * depth
    t = LABELS["en"]
    links = [(SITE + "/#about", "About"), (SITE + "/#projects", "Projects"), (SITE + "/carbon/", "Carbon notes"), (SITE + "/#contact", "Contact")]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
{head(title, desc, url, up, version)}
</head>
<body>
<a class="skip" href="#main">{t['skip']}</a>
{header(t, SITE + "/", up, links, "")}
<main id="main" class="wrap doc">
{body}
</main>
<footer><div class="wrap"><p>{e(c['footer']['en'])}</p></div></footer>
</body>
</html>
"""


def newsletter(k):
    n = k["newsletter"]
    if n.get("url"):
        return f'<section class="box" id="newsletter"><h2>{e(n["name"] or "Newsletter")}</h2><p>New notes by email.</p><p><a class="button" href="{e(n["url"])}">Subscribe</a></p></section>'
    return f'<section class="box" id="newsletter"><h2>Newsletter</h2><p>{e(n["pending"])}</p></section>'


def carbon_index(c, version):
    k = c["carbon"]
    notes = "".join(f'<li><h3><a href="{n["slug"]}/">{e(n["title"])}</a></h3><p>{e(n["summary"])}</p>'
                    f'<p class="meta">Published <time datetime="{n["published"]}">{long_date(n["published"])}</time></p></li>' for n in k["notes"])
    courses = "".join(f"<li>{e(x)}</li>" for x in k["courses"])
    body = (f'<h1>{e(k["name"])}</h1><p class="lede">{e(k["lede"])}</p>{newsletter(k)}'
            f'<section><h2>Notes</h2><ul class="list">{notes}</ul></section>'
            f'<section><h2>About the author</h2><p>{e(k["author"])} <a href="{SITE}/#about">More about XLWave Labs</a>.</p>'
            f'<p>Carbon and sustainability courses completed:</p><ul class="plain">{courses}</ul></section>'
            f'<section><h2>Disclaimer</h2><p>{e(k["disclaimer"])}</p></section>')
    return carbon_shell(c, f'{k["name"]} | XLWave Labs', k["lede"].split(". ")[0] + ".", SITE + "/carbon/", 1, body, version)


def carbon_note(c, n, version):
    k, folder = c["carbon"], HERE / "content" / "carbon" / n["slug"]
    with open(folder / "evidence.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    sources = {r["id"] for r in rows}
    table = "".join(f'<tr id="{e(r["id"])}"><th scope="row">{e(r["id"])}</th><td>{e(r["claim"])}</td><td>{e(r["as_of"])}</td>'
                    f'<td><a href="{e(r["url"])}">{e(r["source"])}</a></td><td>{e(r["confidence"])}</td></tr>' for r in rows if r["url"].startswith("https://"))
    body = (f'<p class="crumb"><a href="../">{e(k["name"])}</a></p><article class="note"><h1>{e(n["title"])}</h1>'
            f'<p class="meta">Research note. Published <time datetime="{n["published"]}">{long_date(n["published"])}</time>. Sources checked {long_date(n["checked"])}.</p>'
            f'<p class="disclaimer">{e(k["disclaimer"])}</p>'
            f'{markdown((folder / "README.md").read_text(encoding="utf-8"), sources)}'
            f'<h2 id="sources">Sources</h2><div class="fit"><table><thead><tr><th scope="col">ID</th><th scope="col">Claim</th><th scope="col">As of</th><th scope="col">Source</th><th scope="col">Confidence</th></tr></thead>'
            f'<tbody>{table}</tbody></table></div>'
            f'<p>Source files: <a href="{e(n["source"])}">the note and its sources table on GitHub</a>.</p></article>'
            f'{newsletter(k)}<p><a href="../">All carbon notes</a> · <a href="{SITE}/#contact">Contact</a></p>')
    return carbon_shell(c, f'{n["title"]} | XLWave Labs', n["summary"], f'{SITE}/carbon/{n["slug"]}/', 2, body, version)


def sitemap(c):
    paths = ["/", "/zh/", "/carbon/"] + [f'/carbon/{n["slug"]}/' for n in c["carbon"]["notes"]] + ["/demos/explainer.html"]
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{SITE}{p}</loc></url>\n" for p in paths) + "</urlset>\n"


def main():
    c = json.loads((HERE / "content.json").read_text(encoding="utf-8"))
    version = hashlib.sha256(b"".join(f.read_bytes() for f in sorted(f for f in (HERE / "assets").rglob("*") if f.is_file()))).hexdigest()[:8]
    pages = [(HERE / "index.html", page(c, "en", version)), (HERE / "zh" / "index.html", page(c, "zh", version)),
             (HERE / "carbon" / "index.html", carbon_index(c, version)), (HERE / "sitemap.xml", sitemap(c))]
    pages += [(HERE / "carbon" / n["slug"] / "index.html", carbon_note(c, n, version)) for n in c["carbon"]["notes"]]
    for path, html in pages:
        if "--check" in sys.argv:
            if not path.exists() or path.read_text(encoding="utf-8") != html:
                sys.exit(f"{path.relative_to(HERE)} is out of date; run python build.py")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(html, encoding="utf-8", newline="\n")
    print("Pages are up to date.")


if __name__ == "__main__":
    main()
