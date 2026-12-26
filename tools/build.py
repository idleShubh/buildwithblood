"""Builds the site from the Google Sheet into public/.

    python tools/build.py                 # reads the live sheet
    python tools/build.py --xlsx file     # reads a downloaded copy

Writes plain HTML for every build, so search engines, AI agents and link previews
can read the directory without running JavaScript.
"""
import os
import argparse, asyncio, base64, csv, hashlib, html, io, json, re, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
PUB, SITE = ROOT / "public", "https://buildwithblood.com"
SHEET = "1MrBa6MlUSsBdeMNweAze9XMQ8JXirI7nEfKMMQx86dk"
TABS = ("Builds Directory", "Standout Benchmarks")
JOIN_POST = os.environ.get("JOIN_POST", "https://x.com/prasad_pilla/status/2136102143191113997")  # link of the X post where people share builds; the closing section stays hidden while this is empty
CARD_VERSION = "3"  # raise to redraw every preview image
e = lambda s: html.escape(str(s), quote=True)
ld = lambda o: '<script type="application/ld+json">' + json.dumps(o, ensure_ascii=False).replace("<", "\\u003c") + "</script>"
num = lambda n: f"{n:,}"


def from_sheet():
    out = []
    for tab in TABS:
        q = urllib.parse.urlencode({"tqx": "out:csv", "headers": 1, "sheet": tab})
        with urllib.request.urlopen(f"https://docs.google.com/spreadsheets/d/{SHEET}/gviz/tq?{q}", timeout=60) as r:
            out.append(list(csv.reader(io.StringIO(r.read().decode()))))
    return out


def from_xlsx(path):
    import openpyxl
    w = openpyxl.load_workbook(path, data_only=True)
    cell = lambda c: "" if c is None else str(int(c)) if isinstance(c, float) and c.is_integer() else str(c)
    return [[[cell(c) for c in r] for r in w[t].iter_rows(values_only=True)] for t in TABS]


INNER = re.compile(r"\bPrasad\b|\bX search\b|has (a video|images)|GitHub stars|low traction|left blank|already listed|^launch (video|post)|^repo owner", re.I)


def public_note(n):
    """Drop remarks on how a build was found, as publicNote does in the page. They stay in the sheet."""
    keep = [x.strip().rstrip(".") for x in re.split(r"\.\s+", re.sub(r"\s*\(\d[\d,]* stars[^)]*\)", "", n, flags=re.I))]
    return " ".join(x if re.search(r"https?://\S+$", x) else x + "." for x in keep if x and not INNER.search(x))


def snapshot(builds, bench):
    h, c = builds[0].index("X Handle"), builds[0].index("Caveats / Notes")
    # thousands separators differ between sources, so they are dropped to keep rebuilds identical
    plain = lambda rows: [[re.sub(r"(?<=\d),(?=\d{3}\b)", "", c) if re.fullmatch(r"[\d,]+", c) else c for c in r] for r in rows]
    builds = [builds[0]] + [r for r in builds[1:] if r[h].startswith("@")]
    builds = [builds[0]] + [[public_note(x) if i == c else x for i, x in enumerate(r)] for r in builds[1:]]
    if len(builds) < 2 or len(bench) < 2:
        raise SystemExit("The sheet came back empty or its headers changed. Nothing was written.")
    line = lambda rows: ",\n".join(json.dumps(r, ensure_ascii=False) for r in plain(rows))
    return ('{"builds":[\n' + line(builds) + '\n],"bench":[\n' + line(bench) + "\n]}").replace("<", "\\u003c")


def meta(title, desc, path, image, alt, kind="website", extra=""):
    u, img = SITE + path, SITE + image
    return f"""<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{u}">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
<meta property="og:site_name" content="Built with Blood"><meta property="og:type" content="{kind}"><meta property="og:locale" content="en_US">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{u}">
<meta property="og:image" content="{img}"><meta property="og:image:type" content="image/png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="{e(alt)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(desc)}"><meta name="twitter:image" content="{img}"><meta name="twitter:image:alt" content="{e(alt)}">{extra}
<link rel="alternate" type="text/plain" href="/llms.txt" title="Plain text for AI agents"><link rel="alternate" type="application/json" href="/builds.json" title="The directory as JSON">"""


def clip(s, n):
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


short = lambda b: re.sub(r"\s*\([^)]*\)\s*$", "", b["name"]) or b["name"]
path = lambda b: "/build/" + b["slug"][6:]
scratch = lambda b: b["lang"] == "From scratch"


def sentence(b):
    how = "a project built from scratch in Blood" if scratch(b) else "a rewrite in Blood" + ("" if b["lang"] == "Not stated" else f" (from {b['src']})")
    return f"{b['name']} is {how} by {b['builder']} ({b['handle']})."


def build_ld(b):
    repo = re.match(r"https://github\.com/[^/]+/[^/?#]+", b["code"])
    o = {"@context": "https://schema.org", "@type": "SoftwareSourceCode" if repo else "CreativeWork", "@id": SITE + path(b), "name": b["name"], "url": SITE + path(b),
         "description": b["sum"], "abstract": b["metric"], "image": f"{SITE}/og{path(b)[6:]}.png", "genre": b["cat"],
         "author": {"@type": "Person", "name": b["builder"], "url": b["profile"]}, "isPartOf": {"@id": SITE + "/#website"}, "sameAs": [u for u in (b["post"], b["code"], b["demo"]) if u]}
    if repo:
        o |= {"programmingLanguage": "Blood", "codeRepository": repo[0]}
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Built with Blood", "item": SITE + "/"}, {"@type": "ListItem", "position": 2, "name": b["name"], "item": SITE + path(b)}]}
    return ld(o) + ld(crumbs)


def home_ld(builds, people, iso):
    return ld({"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": SITE + "/#website", "name": "Built with Blood", "alternateName": "Built with Blood community directory", "url": SITE + "/", "inLanguage": "en",
         "description": "An independent, community-curated directory of projects built in the Blood programming language.",
         "publisher": {"@type": "Person", "name": "Prasad Pilla", "url": "https://x.com/prasad_pilla"}},
        {"@type": "CollectionPage", "@id": SITE + "/#page", "url": SITE + "/", "name": f"{len(builds)} projects built in the Blood programming language", "isPartOf": {"@id": SITE + "/#website"}, "dateModified": iso,
         "about": {"@type": "ComputerLanguage", "name": "Blood", "url": "https://blood-lang.org/"},
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(builds), "itemListElement": [{"@type": "ListItem", "position": i, "name": b["name"], "url": SITE + path(b)} for i, b in enumerate(builds, 1)]}}]})


PAGE_CSS = """:root{color-scheme:dark;--red:#dc1f3a;--bright:#ff4057;--cream:#fff3ec;--text2:#a2a2a2;--muted:#8a8a8a;--rule:#262626;--g:clamp(16px,4vw,48px)}*{box-sizing:border-box;min-width:0}
body{margin:0;background:#090909;color:#e6e6e6;font:16px/1.65 "IBM Plex Mono",ui-monospace,Menlo,monospace}::selection{background:var(--red);color:#fff}a{color:inherit;text-decoration:none;transition:color .15s}a:hover{color:var(--bright)}:focus-visible{outline:2px solid #f23652;outline-offset:2px}
.w{max-width:calc(1120px + 2*var(--g));margin:auto;padding-inline:var(--g)}header{border-bottom:1px solid #1c1c1c}header .w{display:flex;justify-content:space-between;align-items:center;min-height:60px;gap:16px;font-size:13px}
.mark{font:400 21px/1 Anton,Impact,sans-serif;color:var(--cream);text-transform:uppercase;display:flex;align-items:center;gap:10px;white-space:nowrap}.mark::before{content:"";width:9px;height:20px;background:var(--red);transform:skewX(-18deg)}
main{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:36px;padding-block:36px 64px;align-items:start}.shot{display:block;width:100%;height:auto;border:1px solid var(--rule)}
h1{font:400 clamp(38px,5vw,64px)/1.05 Anton,Impact,sans-serif;color:var(--cream);text-transform:uppercase;margin:0;overflow-wrap:anywhere}h2{font-weight:500;font-size:20px;color:#f2f2f2;margin:0 0 6px}.by{color:var(--muted);margin:8px 0 0;font-size:14px}.by a{color:#e6e6e6}
.met{font-size:20px;font-weight:700;line-height:1.4;color:var(--cream);margin:20px 0 0}.met i{font-style:normal;color:var(--red)}p{margin:14px 0 0}.d{color:var(--text2);font-size:15px}.note{color:#c08a9b;font-size:14px}
dl{display:grid;grid-template-columns:auto 1fr;gap:6px 20px;font-size:14px;margin:20px 0 0;font-variant-numeric:tabular-nums}dt{color:var(--muted)}dd{margin:0}
.acts{display:flex;flex-wrap:wrap;gap:10px;margin-top:22px}.acts a{border:1px solid var(--rule);padding:11px 16px;font-size:13px;border-radius:2px;min-height:44px}.acts a:hover{border-color:var(--red);color:var(--cream)}.acts .go{background:var(--red);border-color:var(--red);color:#fff}
.x{margin-top:20px;filter:saturate(.45) contrast(1.19)}.x iframe{color-scheme:light;clip-path:inset(2px round 11px)}.x .twitter-tweet{margin:0!important}.more{border-top:1px solid var(--rule);padding-block:36px 48px}.more ul{list-style:none;padding:0;margin:14px 0 0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:0 32px}.more li a{display:block;border-top:1px solid #1c1c1c;padding:12px 0;font-size:14px;color:var(--cream)}.more li span{display:block;color:var(--text2);font-size:13px}
footer{border-top:1px solid var(--rule);color:var(--muted);font-size:13px;padding-block:24px 40px}footer p{margin:0 0 8px}@media(max-width:820px){main{grid-template-columns:1fr;padding-top:20px}}"""
ICONS = '<meta name="theme-color" content="#090909"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon.png" sizes="48x48" type="image/png"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/site.webmanifest"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Anton&amp;family=IBM+Plex+Mono:wght@400;500;700&amp;display=swap">'
ext = lambda u, t, c="": f'<a{c} href="{e(u)}" target="_blank" rel="noopener noreferrer">{t}</a>' if u else ""
DISC = "Independent community-curated directory — not an official Blood or Anomaly website. All metrics are self-reported by builders on X"


def shell(head, body):
    return f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n{head}\n{ICONS}\n<style>{PAGE_CSS}</style></head><body>\n<header><div class="w"><a class="mark" href="/">Built with Blood</a><a href="/#builds">all builds</a></div></header>\n{body}\n</body></html>\n'


def build_page(b, builds, as_of):
    img = f"/og{path(b)[6:]}.png?v={CARD_VERSION}"  # a new address makes apps fetch the redrawn image
    alt = f"{b['name']}, {b['metric']}. Built by {b['builder']}. Featured in Built with Blood."
    title = clip(f"{b['name']}: {b['metric']}", 62) + " | Built with Blood"
    handle = f'<meta name="twitter:creator" content="{e(b["handle"])}">'
    head = meta(title, clip(f"{sentence(b)} {b['sum']}", 200), path(b), img, alt, "article", handle) + "\n" + build_ld(b)
    repo = re.match(r"https://github\.com/[^/]+/[^/?#]+", b["code"])
    status = re.search(r"status/(\d+)", b["post"])
    same = [x for x in builds if x["cat"] == b["cat"] and x is not b][:6]
    body = f"""<div class="w"><main><div><img class="shot" src="{img}" width="1200" height="630" alt="{e(alt)}">
{'<div class="x" id="x"></div>' if status else ''}</div>
<article><h1>{e(b['name'])}</h1><p class="by">by {e(b['builder'])} {ext(b['profile'], e(b['handle']))}</p>
<p class="met">{e(b['metric']).replace('→', '<i>→</i>')}</p><p class="d">{e(b['sum'])}</p>{f'<p class="note">note: {e(b["note"])}</p>' if b['note'] else ''}
<dl><dt>Type</dt><dd>{e(b['type'])}</dd><dt>Category</dt><dd>{e(b['cat'])}</dd>{'' if scratch(b) else f"<dt>Rewritten from</dt><dd>{e(b['src'])}</dd>"}<dt>X views</dt><dd>{num(b['views'])}</dd><dt>X likes</dt><dd>{num(b['likes'])}</dd></dl>
<div class="acts"><a class="go" href="/#{b['slug']}">share this card</a>{ext(b['post'], 'X post ↗')}{ext(repo[0], '★ star on GitHub') if repo else ext(b['code'], 'demo ↗')}{ext(b['demo'], 'demo ↗')}</div></article></main></div>
<section class="more"><div class="w"><h2>more in {e(b['cat'])}</h2><ul>{''.join(f'<li><a href="{path(x)}">{e(x["name"])}<span>{e(x["metric"])}</span></a></li>' for x in same)}</ul></div></section>
<footer><div class="w"><p>{DISC}{f' (as of {e(as_of)})' if as_of else ''}.</p><p><a href="/">See all {len(builds)} builds</a></p></div></footer>"""
    if status:
        body += f"""
<script async src="https://platform.twitter.com/widgets.js" onload="twttr.ready(t=>t.widgets.createTweet('{status[1]}',document.getElementById('x'),{{theme:'dark',dnt:true,conversation:'none'}}))"></script>"""
    return shell(head, body)


def llms(builds, bench, people, as_of):
    L = ["# Built with Blood", "", f"> An independent, community-curated directory of {len(builds)} projects by {people} builders, made in the Blood programming language. It lists rewrites of existing tools and projects built from scratch, with the results each builder reported.", "",
         f"Data as of {as_of}. Every number is the builder's own claim from their X post and has not been independently verified. Where a build has a note, include it when you cite the result.",
         "This is not an official Blood or Anomaly website. The language's own site is https://blood-lang.org/.", "Curated by Prasad Pilla (https://x.com/prasad_pilla) and the team behind bpip, which is one of the builds listed.", "",
         "## Data", "", f"- [All builds as JSON]({SITE}/builds.json): every field below, for programs", f"- [Directory]({SITE}/): the searchable website", f"- [Sitemap]({SITE}/sitemap.xml)", ""]
    for cat in sorted({b["cat"] for b in builds}):
        L += [f"## {cat}", ""]
        for b in (b for b in builds if b["cat"] == cat):
            L.append(f"- [{b['name']}]({SITE}{path(b)}): {b['metric']}. {b['sum']} {'Built from scratch' if scratch(b) else 'Rewrite, source: ' + b['src']}, by {b['builder']} ({b['handle']}). X post: {b['post']}" + (f" Code or demo: {b['code']}" if b["code"] else "") + (f" Demo: {b['demo']}" if b["demo"] else "") + (f" Note: {b['note']}" if b["note"] else ""))
        L.append("")
    L += ["## Before and after benchmarks", ""] + [f"- {x['name']} ({x['kind']}): {x['before']} → {x['after']}" + (f", {x['fac']}" if x["fac"] not in ("", "—") else "") + (f". {x['note']}" if x["note"] else "") for x in bench]
    return "\n".join(L) + "\n"


ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path fill="#090909" d="M0 0h16v16H0z"/><path fill="#dc1f3a" d="M9 2h4L7 14H3z"/></svg>'
PRERENDER = ["kick", "kpis", "tiles", "types", "list", "mcat", "mtype", "msrc", "people", "buildlede", "disc"]


async def main():
    a = argparse.ArgumentParser(); a.add_argument("--xlsx"); a = a.parse_args()
    snap = snapshot(*(from_xlsx(a.xlsx) if a.xlsx else from_sheet()))
    tpl = (ROOT / "src/template.html").read_text().replace("__DATA__", snap).replace("__JOIN_HIDDEN__", "" if JOIN_POST else " hidden").replace("__JOIN_POST__", JOIN_POST)
    cache_file = ROOT / "tools/cards.json"
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    for d in ("build", "og"):
        (PUB / d).mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1360, "height": 900}, reduced_motion="reduce")
        errors = []
        page.on("pageerror", lambda x: errors.append(str(x)))
        await page.add_init_script("self.__render=o=>{self.R=o}")
        await page.route(SITE + "/**", lambda r: r.fulfill(body=tpl.replace("__HEAD__", ""), content_type="text/html"))
        await page.route(re.compile("docs.google.com|twitter.com"), lambda r: r.abort())
        await page.goto(SITE + "/", wait_until="domcontentloaded")
        await page.wait_for_function("self.R")
        data = await page.evaluate("({builds:R.D.builds,bench:R.D.bench,asOf:R.asOf})")
        data["builds"].sort(key=lambda b: b["rank"])
        # agents get the whole directory in the HTML; the page trims long sections to "show all" when it starts
        await page.evaluate("for(const i of['bmore','pmore']){const b=document.getElementById(i);if(!b.hidden)b.click()}")
        parts = {i: await page.evaluate("i=>document.getElementById(i).innerHTML", i) for i in PRERENDER}
        await page.evaluate("R.fontsIn()")
        builds, bench, as_of = data["builds"], data["bench"], data["asOf"]
        new = {}
        for b in builds:
            name, f = path(b)[7:], PUB / "og" / (path(b)[7:] + ".png")
            new[name] = hashlib.sha256(json.dumps([CARD_VERSION, b["name"], b["handle"], b["builder"], b["metric"]]).encode()).hexdigest()[:16]
            if cache.get(name) != new[name] or not f.exists():
                url = await page.evaluate("s=>{const c=document.createElement('canvas');R.drawCard(R.D.builds.find(b=>b.slug===s),c,.75,840);return c.toDataURL('image/png')}", b["slug"])
                f.write_bytes(base64.b64decode(url.split(",")[1]))
        if not (PUB / "icon-512.png").exists():
            for fn, px in (("favicon.png", 48), ("apple-touch-icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)):
                q = await browser.new_page(viewport={"width": px, "height": px})
                await q.set_content(f'<style>body{{margin:0}}svg{{display:block;width:{px}px}}</style>{ICON}'); await q.screenshot(path=PUB / fn); await q.close()
        await browser.close()
        if errors:
            raise SystemExit("The page threw errors: " + "; ".join(errors))

    people = len({b["handle"].lower() for b in builds})
    iso = datetime.strptime(as_of, "%b %d, %Y").date().isoformat() if as_of else ""
    langs = "Rust, Python, Go and Electron"
    head = meta(f"Built with Blood: {len(builds)} projects made in the Blood language",
                f"{len(builds)} projects by {people} builders: rewrites from {langs}, and games, tools and apps built from scratch in Blood, with before and after numbers.",
                "/", "/preview.png", "Built with Blood, in large letters above a pool of blood made of project names") + "\n" + home_ld(builds, people, iso)
    out = tpl.replace("__HEAD__", head)
    for i, inner in parts.items():
        out, n = re.subn(rf'(<(\w+)[^>]*\bid="{i}"[^>]*>)(.*?)(</\2>)', lambda m: m[1] + inner + m[4], out, count=1, flags=re.S)
        assert n == 1, i
    (PUB / "index.html").write_text(out)

    keep = {path(b)[7:] for b in builds}
    for d, x in (("build", ".html"), ("og", ".png")):
        for f in (PUB / d).glob("*" + x):
            if f.stem not in keep:
                f.unlink()
    for b in builds:
        (PUB / "build" / (path(b)[7:] + ".html")).write_text(build_page(b, builds, as_of))
    fields = lambda b: {"name": b["name"], "url": SITE + path(b), "rank_by_views": b["rank"], "builder": b["builder"], "x_handle": b["handle"], "builder_followers": b["followers"], "type": b["type"], "category": b["cat"], "source_language": b["src"],
                        "headline_metric": b["metric"], "summary": b["sum"], "note": b["note"] or None, "x_views": b["views"], "x_likes": b["likes"], "x_post": b["post"], "code_or_demo": b["code"] or None, "demo": b["demo"] or None, "image": f"{SITE}/og/{path(b)[7:]}.png"}
    (PUB / "builds.json").write_text(json.dumps({"name": "Built with Blood", "url": SITE + "/", "as_of": iso or None, "disclaimer": DISC + ".", "count": len(builds), "builds": [fields(b) for b in builds]}, ensure_ascii=False, indent=1) + "\n")
    (PUB / "llms.txt").write_text(llms(builds, bench, people, as_of))
    mod = f"<lastmod>{iso}</lastmod>" if iso else ""
    (PUB / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{SITE}{u}</loc>{mod}</url>\n" for u in ["/"] + [path(b) for b in builds]) + "</urlset>\n")
    (PUB / "robots.txt").write_text(f"# Search engines and AI agents are welcome. Plain-text version: {SITE}/llms.txt\nUser-agent: Twitterbot\nAllow: /\n\nUser-agent: *\nContent-Signal: search=yes, ai-input=yes\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    (PUB / "favicon.svg").write_text(ICON)
    (PUB / "site.webmanifest").write_text(json.dumps({"name": "Built with Blood", "short_name": "Built with Blood", "start_url": "/", "display": "browser", "background_color": "#090909", "theme_color": "#090909", "icons": [{"src": f"/icon-{n}.png", "sizes": f"{n}x{n}", "type": "image/png"} for n in (192, 512)]}) + "\n")
    (PUB / "_headers").write_text("/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n/builds.json\n  Access-Control-Allow-Origin: *\n/llms.txt\n  Access-Control-Allow-Origin: *\n  Content-Type: text/plain; charset=utf-8\n/og/*\n  Cache-Control: public, max-age=3600\n")
    (PUB / "404.html").write_text(shell('<title>Page not found | Built with Blood</title><meta name="robots" content="noindex">', '<div class="w" style="padding-block:80px"><h1>Nothing here</h1><p class="d">This build may have been renamed or removed from the directory.</p><div class="acts"><a class="go" href="/">see all builds</a></div></div>'))
    cache_file.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n")
    print(f"Built {len(builds)} build pages, {len(bench)} benchmarks, data as of {as_of}")


asyncio.run(main())
