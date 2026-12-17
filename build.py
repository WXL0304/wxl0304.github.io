"""Build the site from content.json: English at /, Chinese at /zh/. Standard library only.

  python build.py            write the pages
  python build.py --check    fail if the pages do not match content.json
"""
import hashlib
import json
import sys
from html import escape as e
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = "https://wxl0304.github.io"
LABELS = {
    "en": dict(skip="Skip to content", about="About", focus="Focus areas", projects="Featured projects", hub="AI Skills Hub", research="Research and insights",
               experience="Professional experience", education="Education", certifications="Certifications", contact="Contact", other="中文", code="Code", demo="Demo", case="Case study", result="Tested",
               nav=dict(projects="Projects", research="Research", experience="Experience", certifications="Certificates")),
    "zh": dict(skip="跳到正文", about="关于我", focus="专注方向", projects="精选项目", hub="AI Skills Hub", research="研究与洞察",
               experience="工作经历", education="学历", certifications="证书", contact="联系方式", other="English", code="代码", demo="演示", case="案例", result="测试结果",
               nav=dict(projects="项目", research="研究", experience="经历")),
}


def page(c, lang, version):
    t, up = LABELS[lang], "" if lang == "en" else "../"
    here = SITE + ("/" if lang == "en" else "/zh/")
    v = lambda o: e(o[lang])
    a = lambda url, text: f'<a href="{e(url)}">{e(text)}</a>'
    sections = [("about", t["about"], "".join(f"<p>{v(p)}</p>" for p in c["about"]) + ("<p class=\"links\">" + " ".join(a(x["url"], x["name"]) for x in c.get("about_links", [])) + "</p>" if c.get("about_links") else "")),
                ("focus", t["focus"], '<ul class="focus">' + "".join(f"<li><h3>{v(f['name'])}</h3><p>{v(f['text'])}</p></li>" for f in c["focus"]) + "</ul>"),
                ("projects", t["projects"], '<div class="projects">' + "".join(
                    f'<article><img src="{up}assets/media/{p["cover"]}?v={version}" alt="{v(p["alt"])}" width="1200" height="750" loading="lazy"><div><h3>{v(p["name"])}</h3><p>{v(p["text"])}</p>'
                    f'<p class="result"><strong>{t["result"]}:</strong> {v(p["result"])}</p>'
                    f'<p class="links">{" ".join(a(p[k], t[k]) for k in ("demo", "code", "case") if p.get(k))}</p></div></article>' for p in c["projects"]) + "</div>"),
                ("hub", t["hub"], f"<p>{v(c['hub']['text'])}</p><p>{a(c['hub']['url'], c['hub']['link'][lang])}</p>"),
                ("research", t["research"], '<ul class="list">' + "".join(f"<li><h3>{a(r['url'], r['name'][lang])}</h3><p>{v(r['text'])}</p></li>" for r in c["research"]) + "</ul>")]
    # These appear only when the owner has confirmed entries in content.json.
    for key in ("experience", "education", "certifications"):
        if c[key]:
            sections.append((key, t[key], '<ul class="list">' + "".join(f"<li><h3>{v(x['name'])}</h3><p>{v(x['text'])}</p></li>" for x in c[key]) + "</ul>"))
    sections.append(("contact", t["contact"], "<p class=\"links\">" + " ".join(a(x["url"], x["name"]) for x in c["contact"]) + "</p>"))
    nav = "".join(f'<a href="#{i}">{e(t["nav"].get(i, name))}</a>' for i, name, _ in sections if i != "focus")
    body = "".join(f'<section id="{i}"><h2>{e(name)}</h2>{html}</section>' for i, name, html in sections)
    data = json.dumps({"@context": "https://schema.org", "@type": "Organization", "name": "XLWave Labs", "url": SITE + "/", "logo": SITE + "/assets/icon.svg",
                       "description": c["tagline"][lang], "sameAs": ["https://github.com/WXL0304"]}, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!DOCTYPE html>
<html lang="{'en' if lang == 'en' else 'zh-CN'}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{v(c['title'])}</title>
<meta name="description" content="{v(c['tagline'])}">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'">
<link rel="canonical" href="{here}">
<link rel="alternate" hreflang="en" href="https://wxl0304.github.io/">
<link rel="alternate" hreflang="zh" href="https://wxl0304.github.io/zh/">
<link rel="alternate" hreflang="x-default" href="https://wxl0304.github.io/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="XLWave Labs">
<meta property="og:title" content="{v(c['title'])}">
<meta property="og:description" content="{v(c['tagline'])}">
<meta property="og:url" content="{here}">
<meta property="og:image" content="{SITE}/assets/og.png">
<meta property="og:image:alt" content="XLWave Labs. Turning Ideas Into Intelligent Systems.">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{up}assets/icon.svg?v={version}" type="image/svg+xml">
<link rel="preload" href="{up}assets/fonts/space-grotesk.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}assets/tokens.css?v={version}">
<link rel="stylesheet" href="{up}assets/site.css?v={version}">
<script type="application/ld+json">{data}</script>
</head>
<body>
<a class="skip" href="#main">{t['skip']}</a>
<header><div class="wrap"><a class="brand" href="#top"><img src="{up}assets/icon.svg?v={version}" alt="" width="28" height="28">XLWave Labs</a><nav>{nav}</nav><a class="lang" href="{'zh/' if lang == 'en' else '../'}" hreflang="{'zh' if lang == 'en' else 'en'}">{t['other']}</a></div></header>
<main id="main">
<section id="top" class="hero"><div class="wrap"><p class="who">XLWave Labs</p><h1 lang="en">{v(c['headline'])}</h1><p>{v(c['tagline'])}</p><p class="actions"><a class="button" href="#projects">{t['projects']}</a><a class="button ghost" href="{e(c['hub']['url'])}">{t['hub']}</a></p></div></section>
<div class="wrap">
{body}
</div>
</main>
<footer><div class="wrap"><p>{v(c['footer'])}</p></div></footer>
</body>
</html>
"""


def main():
    c = json.loads((HERE / "content.json").read_text(encoding="utf-8"))
    version = hashlib.sha256(b"".join(f.read_bytes() for f in sorted(f for f in (HERE / "assets").rglob("*") if f.is_file()))).hexdigest()[:8]
    for lang, path in (("en", HERE / "index.html"), ("zh", HERE / "zh" / "index.html")):
        html = page(c, lang, version)
        if "--check" in sys.argv:
            if not path.exists() or path.read_text(encoding="utf-8") != html:
                sys.exit(f"{path.name} ({lang}) is out of date; run python build.py")
        else:
            path.write_text(html, encoding="utf-8", newline="\n")
    print("Pages are up to date.")


if __name__ == "__main__":
    main()
