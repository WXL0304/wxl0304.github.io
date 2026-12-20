"""Build the site from content.json: English at /, Chinese at /zh/, carbon notes at /carbon/. Standard library only.

  python build.py            write the pages
  python build.py --check    fail if the pages do not match content.json
  python build.py --hub ../ai-skills-hub/data    first copy the skill and project counts from the AI Skills Hub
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
               background="Background", experience="Professional experience", education="Education", certifications="Certifications", contact="Contact", other="中文",
               code="Code", demo="Try the demo", case="Case study", result="Tested", try_it="Try it", try_demo="Try a demo",
               menu="Menu", main_nav="Main", carbon="Carbon notes", email="Email",
               lab_text="Early experiments. The tests so far record time and effort, not yet quality.",
               kinds=dict(answer="Approved answer", fallback="Polite delay", silent="Stays silent", flaw="Right fact, clumsy wording"),
               stats=("{projects} projects", "{original} original skills, {verified} verified by a real run", "{total} skills, searchable in the Hub"),
               search="Search {total} skills, for example “check a paperback PDF before print”",
               read_note="Read the note", all_notes="All carbon notes", source="Source",
               nav=dict(projects="Projects", carbon="Carbon notes", hub="AI Skills Hub", about="About", contact="Contact")),
    "zh": dict(skip="跳到正文", about="关于我", focus="专注方向", projects="精选项目", lab="实验项目", hub="AI Skills Hub", research="研究与洞察",
               background="背景", experience="工作经历", education="学历", certifications="证书", contact="联系方式", other="English",
               code="代码", demo="试玩演示", case="案例", result="测试结果", try_it="可试玩", try_demo="试玩演示",
               menu="菜单", main_nav="主导航", carbon="碳市场笔记（英文）", email="邮箱",
               lab_text="早期实验：目前的测试记录的是耗时和投入，还不是质量。",
               kinds=dict(answer="已批准的回答", fallback="礼貌延后", silent="保持安静", flaw="事实对，措辞笨拙"),
               stats=("{projects} 个项目", "{original} 个原创技能，其中 {verified} 个经实际运行验证", "{total} 个技能，可在 Hub 搜索"),
               search="搜索 {total} 个技能，例如“付印前检查平装书 PDF”",
               read_note="阅读笔记（英文）", all_notes="全部碳市场笔记", source="来源",
               nav=dict(projects="项目", carbon="碳市场", hub="AI Skills Hub", about="关于", contact="联系")),
}
# The menu, in page order
IN_NAV = ("projects", "carbon", "hub", "about", "contact")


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


def project(p, t, v, up, version):
    """A project card. Cards with a demo say so on the picture, and the demo is the strongest link."""
    name = v(p["name"])
    target = e(p.get("demo") or p["case"])
    badge = f'<span class="badge"><span aria-hidden="true">▶</span> {t["try_it"]}</span>' if p.get("demo") else ""
    links = (f'<a class="button small" href="{e(p["demo"])}">{t["demo"]}<span class="sr">: {name}</span></a>' if p.get("demo") else "")
    links += f'<a href="{e(p["case"])}">{t["case"]}<span class="sr">: {name}</span></a>' if p.get("case") else ""
    links += f'<a class="code" href="{e(p["code"])}">{t["code"]}<span class="sr">: {name}</span></a>' if p.get("code") else ""
    return (f'<article><a class="shot" href="{target}" tabindex="-1" aria-hidden="true"><img src="{up}assets/media/{p["cover"]}?v={version}" alt="" width="1200" height="750" loading="lazy">{badge}</a>'
            f'<div><h3>{name}</h3><p>{v(p["text"])}</p><p class="result"><strong>{t["result"]}:</strong> {v(p["result"])}</p><p class="links">{links}</p></div></article>')


def try_card(c, t, lang):
    """The meeting copilot's recorded answers. Radio buttons and CSS switch them, because this site runs no scripts."""
    k = c["try"]
    picks = "".join(f'<input type="radio" name="q" id="q{i}"{" checked" if i == 1 else ""}><label for="q{i}">{e(x["q"][lang])}</label>'
                    for i, x in enumerate(k["items"], 1))
    answers = "".join(f'<p class="ans a{i} k-{x["kind"]}"><span class="kind">{t["kinds"][x["kind"]]}</span>{e(x["a"][lang])}</p>' for i, x in enumerate(k["items"], 1))
    return (f'<section class="try" id="try" aria-labelledby="try-h"><h2 id="try-h">{e(k["title"][lang])}</h2>'
            f'<fieldset><legend>{e(k["label"][lang])}</legend><div class="picks">{picks}</div></fieldset>'
            f'<div class="answers">{answers}</div><p class="cap">{e(k["caption"][lang])} <a href="{e(k["url"])}">{e(k["more"][lang])}</a></p></section>')


def sec(ident, title, html, cls="sec"):
    return f'<section id="{ident}" class="{cls}"><div class="wrap"><h2>{e(title)}</h2>{html}</div></section>'


def page(c, lang, version):
    t, up = LABELS[lang], "" if lang == "en" else "../"
    here = SITE + ("/" if lang == "en" else "/zh/")
    v = lambda o: e(o[lang])
    a = lambda url, text: f'<a href="{e(url)}">{e(text)}</a>'
    hub, k, s = c["hub"]["url"], c["carbon"], c["stats"]
    total = s["original"] + s["official"]
    contact = [{"name": t["email"] + ": " + c["email"], "url": "mailto:" + c["email"]}] if c.get("email") else []
    contact += c["contact"]
    featured = [p for p in c["projects"] if not p.get("lab")]
    lab = [p for p in c["projects"] if p.get("lab")]
    note = k["notes"][0]
    note_url = f'{SITE}/carbon/{note["slug"]}/'

    # Hero: what this is, the evidence in numbers, and something to try straight away
    one, two, three = (x.format(total=total, **s) for x in t["stats"])
    badges = f'<ul class="badges"><li>{e(one)}</li><li>{e(two)}</li><li><a href="{e(hub)}skills/">{e(three)} →</a></li></ul>'
    status = f"<p>{v(c['status'])}</p>" if c["status"][lang] else ""
    subtitle = f'<p class="sub">{e(c["headline_zh"])}</p>' if lang == "zh" else ""
    hero = (f'<section id="top" class="hero"><div class="wrap"><div class="intro-col"><img class="mark" src="{up}assets/wordmark.svg?v={version}" alt="XLWave Labs" width="528" height="64">'
            f'<h1 lang="en">{v(c["headline"])}</h1>{subtitle}<p>{v(c["tagline"])}</p>{status}{badges}'
            f'<p class="actions"><a class="button" href="#try">{t["try_demo"]}</a><a class="button ghost" href="#projects">{t["projects"]}</a><a class="button ghost" href="#contact">{t["contact"]}</a></p></div>'
            f'{try_card(c, t, lang)}</div></section>')

    # Carbon: the two figures that carry the note, each with its source
    figs = k["figures"] if lang == "en" else [{**f, **z} for f, z in zip(k["figures"], k["figures_zh"])]
    fig_html = "".join(f'<div><strong>{e(f["value"])}</strong><span>{e(f["label"])}</span><a href="{note_url}#{f["source"]}">{t["source"]}: {e(f["by"])} [{f["source"]}]</a></div>' for f in figs)
    carbon = (f'<section id="carbon" class="band"><div class="wrap"><p class="kicker">{e(t["carbon"])}</p><h2><a href="{note_url}">{e(note["title"])}</a></h2>'
              f'<div class="figs">{fig_html}</div><p class="fine">{e(k["figures_note"] if lang == "en" else k["figures_note_zh"])}</p>'
              f'<p class="actions"><a class="button" href="{note_url}">{t["read_note"]}</a><a class="button ghost" href="{SITE}/carbon/">{t["all_notes"]}</a></p></div></section>')

    search = f'<a class="searchbox" href="{e(hub)}skills/"><span aria-hidden="true">⌕</span><span>{e(t["search"].format(total=total))}</span><span aria-hidden="true">→</span></a>'
    focus = f'<h3>{t["focus"]}</h3><ul class="focus">' + "".join(f"<li><strong>{v(f['name'])}</strong><p>{v(f['text'])}</p></li>" for f in c["focus"]) + "</ul>"
    about = "".join(f"<p>{v(p)}</p>" for p in c["about"]) + ("<p class=\"links\">" + " ".join(a(x["url"], x["name"]) for x in c.get("about_links", [])) + "</p>" if c.get("about_links") else "")
    background = "".join(f'<h3>{t[key]}</h3><ul class="list">' + "".join(f"<li><strong>{v(x['name'])}</strong><p>{v(x['text'])}</p></li>" for x in c[key]) + "</ul>"
                         for key in ("experience", "education", "certifications") if c[key])
    parts = [hero,
             sec("projects", t["projects"], '<div class="projects">' + "".join(project(p, t, v, up, version) for p in featured) + "</div>")]
    if lab:
        parts.append(sec("lab", t["lab"], f'<p class="intro">{t["lab_text"]}</p><div class="projects">' + "".join(project(p, t, v, up, version) for p in lab) + "</div>"))
    parts += [carbon,
              sec("research", t["research"], '<ul class="list">' + "".join(f"<li><h3>{a(r['url'], r['name'][lang])}</h3><p>{v(r['text'])}</p></li>" for r in c["research"]) + "</ul>"),
              sec("hub", t["hub"], f"{search}<p>{v(c['hub']['text'])}</p><p>{a(hub, c['hub']['link'][lang])}</p>"),
              sec("about", t["about"], about + focus)]
    if background:
        parts.append(sec("background", t["background"], background, "sec quiet"))
    parts.append(sec("contact", t["contact"], "<p class=\"links\">" + " ".join(a(x["url"], x["name"]) for x in contact) + "</p>"))
    links = [("#" + i, t["nav"][i]) for i in IN_NAV]
    data = json.dumps({"@context": "https://schema.org", "@type": "Organization", "name": "XLWave Labs", "url": SITE + "/", "logo": SITE + "/assets/icon.svg",
                       "description": c["tagline"][lang], "sameAs": ["https://github.com/WXL0304"]}, ensure_ascii=False).replace("<", "\\u003c")
    alternates = (f'<link rel="alternate" hreflang="en" href="{SITE}/">\n<link rel="alternate" hreflang="zh" href="{SITE}/zh/">\n'
                  f'<link rel="alternate" hreflang="x-default" href="{SITE}/">\n')
    lang_link = f'<a class="lang" href="{"zh/" if lang == "en" else "../"}" hreflang="{"zh" if lang == "en" else "en"}">{t["other"]}</a>'
    body = "\n".join(parts)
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
{body}
</main>
<footer><div class="wrap"><p>{v(c['footer'])}</p></div></footer>
</body>
</html>
"""


def refresh_stats(c, folder):
    """Copy the counts from the AI Skills Hub's published data, so both sites show the same numbers."""
    def load(name):
        return json.loads((Path(folder) / name).read_text(encoding="utf-8"))
    skills = [x for x in load("skills.public.json")["assets"] if x["asset_type"] == "Skill"]
    own = [x for x in skills if x["source"] == "Custom"]
    c["stats"] = {"projects": len(load("workflows.public.json")["assets"]), "original": len(own),
                  "verified": sum(x["test_status"] == "Verified" for x in own), "official": len(skills) - len(own),
                  "from": load("skills.public.json")["updated"]}
    (HERE / "content.json").write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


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
    return ""   # no newsletter yet, so nothing is promised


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
    if "--hub" in sys.argv:
        refresh_stats(c, sys.argv[sys.argv.index("--hub") + 1])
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
