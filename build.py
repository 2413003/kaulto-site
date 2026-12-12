#!/usr/bin/env python3
"""Build the Kaulto website.

    python3 build.py

Reads content/news/*.md (stories), content/pages/*.html (page bodies) and
content/diary.json (week ahead), and writes the finished site into this folder:
index.html, news/*.html, the product pages, feed.xml and sitemap.xml.
Standard library only. Runtime settings (Stripe link, email, Firebase) live in
assets/config.js and need no rebuild.
"""
import datetime as dt
import email.utils
import hashlib
import html
import json
import math
import pathlib
import re
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent
SITE_URL = "https://kaulto.com"
TAGLINE = "Market and company news, analysis and investing."
SECTIONS = {"markets": "Markets", "companies": "Companies", "economy": "Economy"}
NAV = [("news/markets.html", "Markets"), ("news/companies.html", "Companies"),
       ("news/economy.html", "Economy"), None, ("newsletter.html", "Newsletter"),
       ("signals.html", "Signals"), ("private.html", "Private"), ("fund.html", "Fund")]
SOCIAL = [("LinkedIn", "https://www.linkedin.com/company/kaulto/"),
          ("YouTube", "https://www.youtube.com/@kaulto-1"),
          ("Facebook", "https://www.facebook.com/kaultomedia/")]
LICENCES = {"CC BY 2.0": "https://creativecommons.org/licenses/by/2.0/",
            "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
            "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
            "Public domain": "https://creativecommons.org/publicdomain/mark/1.0/"}
RISK = ("Capital at risk. Everything on this site, and in Kaulto’s emails and texts, is for information "
        "only and is not personal financial advice: it does not take your circumstances into account. "
        "Share prices can fall as well as rise and you may get back less than you invest. Past performance "
        "is not a reliable indicator of future results. Kaulto may hold positions in companies it writes about.")

esc = html.escape
NOW = dt.datetime.now(dt.timezone.utc)
ASSET_V = hashlib.md5(b"".join((ROOT / "assets" / n).read_bytes()
                               for n in ("site.css", "site.js", "config.js"))).hexdigest()[:8]


# ---------- helpers ----------
def long_date(d):
    return f"{d.day} {d:%B %Y}"


def short_date(d):
    return f"{d:%a} {d.day} {d:%b}"


def front_matter(text, name):
    m = re.match(r"\A---\n(.*?)\n---\n?(.*)\Z", text, re.S)
    if not m:
        raise SystemExit(f"{name}: missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    return meta, m.group(2)


def inline(s):
    s = esc(s, quote=False)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{esc(m.group(2))}">{m.group(1)}</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])", r"<em>\1</em>", s)
    return s


def block(kind, rows):
    rows = [r.strip() for r in rows if r.strip()]
    if kind == "figures":
        cells = "".join(f"<div><b>{inline(v.strip())}</b><span>{inline(t.strip())}</span></div>"
                        for v, _, t in (r.partition("|") for r in rows))
        return f'<div class="figs">{cells}</div>'
    if kind == "sources":
        items = "".join(f"<li>{inline(r[2:] if r.startswith('- ') else r)}</li>" for r in rows)
        return f'<aside class="srcs"><h2>Sources</h2><ul>{items}</ul></aside>'
    raise SystemExit(f"Unknown block ::: {kind}")


def markdown(src):
    out, para, items = [], [], []

    def flush():
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            items.clear()

    lines = src.strip("\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if line.startswith(":::"):
            flush()
            kind, rows = line[3:].strip(), []
            i += 1
            while i < len(lines) and lines[i].strip() != ":::":
                rows.append(lines[i])
                i += 1
            out.append(block(kind, rows))
        elif not line.strip():
            flush()
        elif line.startswith("## "):
            flush()
            out.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("> "):
            flush()
            out.append(f"<blockquote>{inline(line[2:])}</blockquote>")
        elif line.startswith("- "):
            if para:
                flush()
            items.append(line[2:])
        else:
            if items:
                flush()
            para.append(line.strip())
        i += 1
    flush()
    return "\n".join(out)


def commons(name, width):
    name = name.replace(" ", "_")
    h = hashlib.md5(name.encode("utf-8")).hexdigest()
    q = urllib.parse.quote(name)
    return f"https://upload.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{q}/{width}px-{q}"


def photo(a, cls="wide", sizes="100vw", eager=False, full=True):
    """A story photo with its credit. Wikimedia Commons licences require the credit wherever it shows."""
    if not a.get("image"):
        return ""
    w, h = (int(x) for x in a["image_size"].split("x"))
    srcset = ", ".join(f"{commons(a['image'], n)} {n}w" for n in (500, 960, 1280) if n <= w)
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    img = (f'<img src="{commons(a["image"], 960 if w >= 960 else 500)}" srcset="{srcset}" sizes="{sizes}" '
           f'width="1280" height="{round(1280 * h / w)}" alt="{esc(a.get("image_alt", ""))}" {load} decoding="async">')
    page = "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(a["image"].replace(" ", "_"))
    lic = a.get("license", "")
    lic_html = f'<a href="{LICENCES[lic]}" rel="license noopener">{esc(lic)}</a>' if lic in LICENCES else esc(lic)
    credit = f'Photo: <a href="{page}" rel="noopener">{esc(a.get("credit", ""))}</a> / Wikimedia Commons, {lic_html}'
    cap = f'{esc(a["caption"])}. {credit}' if full and a.get("caption") else credit
    return f'<figure class="fig"><div class="ph {cls}">{img}</div><figcaption>{cap}</figcaption></figure>'


# ---------- content ----------
def load_articles():
    arts = []
    for f in sorted((ROOT / "content" / "news").glob("*.md")):
        meta, body = front_matter(f.read_text(encoding="utf-8"), f.name)
        meta["slug"] = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", f.stem)
        meta["path"] = f"news/{meta['slug']}.html"
        meta["dt"] = dt.datetime.fromisoformat(meta["date"])
        meta["section"] = meta["section"].lower()
        if meta["section"] not in SECTIONS:
            raise SystemExit(f"{f.name}: section must be one of {', '.join(SECTIONS)}")
        meta["html"] = markdown(body)
        words = len(re.sub(r"<[^>]+>", " ", meta["html"]).split())
        meta["mins"] = max(1, math.ceil(words / 230))
        arts.append(meta)
    arts.sort(key=lambda a: a["dt"], reverse=True)
    return arts


def load_pages():
    pages = []
    for f in sorted((ROOT / "content" / "pages").glob("*.html")):
        meta, body = front_matter(f.read_text(encoding="utf-8"), f.name)
        meta["body"] = body
        meta["path"] = f.name
        pages.append(meta)
    return pages


# ---------- layout ----------
def header(active, p):
    links = []
    for item in NAV:
        if item is None:
            links.append('<span class="sep" aria-hidden="true"></span>')
            continue
        href, label = item
        cur = ' aria-current="page"' if href == active else ""
        links.append(f'<a href="{p}{href}"{cur}>{label}</a>')
    return f"""<header class="mast">
<div class="wrap bar"><a href="#" data-portal hidden>Investor sign in</a><a class="pill sm" href="{p}signals.html">Subscribe</a></div>
<div class="wrap brandrow"><a class="logo" href="{p}index.html" aria-label="Kaulto home"><span class="k" aria-hidden="true">K</span><span class="wm">Kaulto</span></a>
<nav class="nav" id="nav" aria-label="Main">{"".join(links)}<a class="nav-portal" href="#" data-portal hidden>Investor sign in</a></nav>
<div class="mob"><a class="pill sm" href="{p}signals.html">Subscribe</a><button class="burger" type="button" aria-controls="nav" aria-expanded="false" aria-label="Menu"><svg viewBox="0 0 24 24" aria-hidden="true"><path class="b" d="M4 7h16M4 12h16M4 17h16"/><path class="x" d="M6 6l12 12M18 6L6 18"/></svg></button></div>
</div>
</header>"""


def footer(p):
    social = "".join(f'<a href="{u}" rel="noopener">{n}</a>' for n, u in SOCIAL)
    return f"""<footer class="foot"><div class="wrap">
<div class="foot-top"><a class="logo" href="{p}index.html" aria-label="Kaulto home"><span class="k" aria-hidden="true">K</span><span class="wm">Kaulto</span></a><p>{TAGLINE} Milton Keynes, UK.</p></div>
<div class="cols">
<div><h2>News</h2><a href="{p}news/index.html">Latest</a><a href="{p}news/markets.html">Markets</a><a href="{p}news/companies.html">Companies</a><a href="{p}news/economy.html">Economy</a></div>
<div><h2>Invest with Kaulto</h2><a href="{p}newsletter.html">The Kaulto Brief</a><a href="{p}signals.html">Kaulto Signals</a><a href="{p}private.html">Kaulto Private</a><a href="{p}fund.html">Kaulto Fund</a></div>
<div><h2>Kaulto</h2><a href="#" data-portal hidden>Investor sign in</a><a href="{p}legal.html">Important information</a><a href="{p}legal.html#privacy">Privacy</a><a href="{p}feed.xml">RSS feed</a><span data-email hidden></span></div>
<div><h2>Follow</h2>{social}</div>
</div>
<p class="risk">{RISK}</p>
<p class="copy">© {NOW.year} Kaulto</p>
</div></footer>"""


def layout(path, title, desc, body, active=None, head="", image=None, kind="website", extra_meta=""):
    p = "../" * path.count("/")
    canon = SITE_URL + "/" + ("" if path == "index.html" else path)
    image = image or SITE_URL + "/assets/og.png"
    serif = f'<link rel="preload" href="{p}assets/fonts/serif-latin.woff2" as="font" type="font/woff2" crossorigin>\n'
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>{extra_meta}
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canon}">
<meta property="og:site_name" content="Kaulto">
<meta property="og:type" content="{kind}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{esc(image)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0c0c0c" media="(prefers-color-scheme: dark)">
<link rel="icon" type="image/png" sizes="32x32" href="{p}assets/favicon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="{p}assets/favicon-192.png">
<link rel="apple-touch-icon" href="{p}assets/apple-touch-icon.png">
<link rel="alternate" type="application/rss+xml" title="Kaulto" href="{p}feed.xml">
<link rel="preload" href="{p}assets/fonts/sora-latin.woff2" as="font" type="font/woff2" crossorigin>
{serif}<link rel="stylesheet" href="{p}assets/site.css?v={ASSET_V}">
{head}</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{header(active, p)}
<main id="main">
{body}
</main>
{footer(p)}
<script src="{p}assets/config.js?v={ASSET_V}"></script>
<script src="{p}assets/site.js?v={ASSET_V}"></script>
</body>
</html>
"""


# ---------- pieces ----------
def kicker(a, p):
    return f'<a class="kick" href="{p}news/{a["section"]}.html">{SECTIONS[a["section"]]}</a>'


def meta_line(a):
    return f'<p class="meta"><time datetime="{a["dt"].isoformat()}">{long_date(a["dt"])}</time> · {a["mins"]} min read</p>'


def card(a, p):
    return f"""<article class="story card">{photo(a, "std", "(min-width: 960px) 260px, 100vw", full=False)}
{kicker(a, p)}<h3><a href="{p}{a["path"]}">{esc(a["title"])}</a></h3><p>{esc(a["standfirst"])}</p>{meta_line(a)}</article>"""


def list_item(a, p):
    return f'<li class="story">{kicker(a, p)}<h3><a href="{p}{a["path"]}">{esc(a["title"])}</a></h3>{meta_line(a)}</li>'


def brief_box(p, ident):
    return f"""<section class="brief" aria-labelledby="{ident}-h"><h2 id="{ident}-h">The Kaulto Brief</h2>
<p>Free market analysis, by email.</p>
<form class="inline" data-lead="newsletter" data-done="You're subscribed. Look out for the next Kaulto Brief.">
<label class="sr" for="{ident}-email">Email address</label><input id="{ident}-email" type="email" name="email" placeholder="Your email" autocomplete="email" required>
<input class="hp" name="company" tabindex="-1" autocomplete="off" aria-hidden="true">
<button class="pill" type="submit">Sign up</button>
<p class="status" role="status" aria-live="polite"></p>
</form>
<p class="note" style="margin-top:10px">Unsubscribe any time. <a href="{p}legal.html#privacy">Privacy</a></p>
</section>"""


SIGNALS_BAND = """<section class="band" aria-labelledby="sig-h"><div class="wrap">
<div><a class="kick" href="{p}signals.html">Kaulto Signals</a>
<h2 id="sig-h">See our trades before we make them.</h2>
<p class="sub">An email and a text before Kaulto buys or sells: the company, our price, and why we think the market has it wrong.</p>
<p class="price">£8 <small>a month · cancel any time</small></p>
<div class="ctas"><a class="pill lg" href="{p}signals.html">Get Kaulto Signals</a><a class="pill lg ghost" href="{p}signals.html#how">How it works</a></div></div>
{sms}
</div></section>"""

SMS = """<figure class="sms" aria-label="Example alert">
<div class="from"><span class="k sm" aria-hidden="true">K</span>Kaulto Signals<time>now</time></div>
<p class="bubble"><span class="tag">BUY</span> Acme Industries (ACME) up to $42.50. The market is pricing in a slump its order book doesn't show. Full note on kaulto.com</p>
<figcaption>Illustrative example, not a recommendation</figcaption>
</figure>"""

PROMOS = """<div class="wrap promos">
<section class="promo"><a class="kick" href="{p}private.html">Kaulto Private · by invitation</a><h2>Invest alongside us, one to one.</h2>
<p>We text you about each position. You pay a share of the profit on the trades you copy, and nothing if they don't make money.</p>
<a class="pill" href="{p}private.html#apply">Request an invitation</a></section>
<section class="promo"><a class="kick" href="{p}fund.html">Kaulto Fund</a><h2>Hedge fund management.</h2>
<p>For investors with a net worth over $1m or income over $200k a year.</p>
<a class="pill" href="{p}fund.html#apply">Apply to invest</a></section>
</div>"""


# ---------- pages ----------
def build_home(arts, diary):
    p = ""
    lead = next((a for a in arts if a.get("lead") == "true"), arts[0])
    rest = [a for a in arts if a is not lead]
    top = [a for a in rest if a.get("image")][:3]
    latest = [a for a in rest if a not in top][:5]
    days = "".join(f'<li data-date="{d["date"]}"><time datetime="{d["date"]}">{short_date(dt.date.fromisoformat(d["date"]))}</time><span>{esc(d["what"])}</span></li>'
                   for d in diary)
    body = f"""<h1 class="sr">Kaulto: market and company news, analysis and investing</h1>
<section class="tape" aria-label="Live market prices"><div class="wrap" data-tv="tape"></div></section>
<div class="wrap front">
<article class="story lead">{photo(lead, "wide", "(min-width: 960px) 780px, 100vw", eager=True)}
{kicker(lead, p)}<h2><a href="{lead["path"]}">{esc(lead["title"])}</a></h2>
<p class="sf">{esc(lead["standfirst"])}</p>{meta_line(lead)}</article>
<aside class="rail" aria-label="Newsletter and markets">
{brief_box(p, "home")}
<section aria-labelledby="mk-h"><h2 class="h" id="mk-h">Markets</h2><div class="tv-box" data-tv="overview"></div><p class="tv-credit">Live prices by <a href="https://www.tradingview.com/" rel="noopener nofollow">TradingView</a></p></section>
</aside>
</div>
<div class="wrap more">
<section class="cards" aria-label="Top stories">{"".join(card(a, p) for a in top)}</section>
<aside class="side">
{f'<section aria-labelledby="lt-h"><h2 class="h" id="lt-h">Latest</h2><ul class="list">{"".join(list_item(a, p) for a in latest)}</ul></section>' if latest else ""}
<section class="diary" aria-labelledby="wa-h"><h2 class="h" id="wa-h">Week ahead</h2><ul>{days}</ul></section>
</aside>
</div>
{SIGNALS_BAND.format(p=p, sms=SMS)}
{PROMOS.format(p=p)}"""
    return layout("index.html", "Kaulto: market news, analysis and investing",
                  "Market and company news and analysis from Kaulto, plus free email briefings, trade signals and hedge fund management.",
                  body)


def build_article(a, arts):
    p = "../"
    canon = f"{SITE_URL}/{a['path']}"
    others = [x for x in arts if x is not a][:3]
    share = urllib.parse.quote(canon, safe="")
    img = commons(a["image"], 1280) if a.get("image") else None
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": a["title"],
          "description": a["standfirst"], "datePublished": a["dt"].isoformat(), "dateModified": a["dt"].isoformat(),
          "author": {"@type": "Organization", "name": "Kaulto Research", "url": SITE_URL},
          "publisher": {"@type": "Organization", "name": "Kaulto",
                        "logo": {"@type": "ImageObject", "url": SITE_URL + "/assets/favicon-192.png"}},
          "mainEntityOfPage": canon}
    if img:
        ld["image"] = [img]
    head = '<script type="application/ld+json">' + json.dumps(ld).replace("</", "<\\/") + "</script>\n"
    body = f"""<article class="wrap art">
{kicker(a, p)}
<h1>{esc(a["title"])}</h1>
<p class="sf">{esc(a["standfirst"])}</p>
<div class="byline"><b>Kaulto Research</b><span><time datetime="{a["dt"].isoformat()}">{long_date(a["dt"])}</time> · {a["mins"]} min read</span>
<span class="share"><a href="https://www.linkedin.com/sharing/share-offsite/?url={share}" rel="noopener">LinkedIn</a><a href="https://x.com/intent/post?url={share}&amp;text={urllib.parse.quote(a["title"])}" rel="noopener">X</a><button type="button" data-copy>Copy link</button></span></div>
{photo(a, "wide", "(min-width: 1040px) 1000px, 100vw", eager=True)}
<div class="art-grid">
<div class="body">
{a["html"]}
</div>
<aside class="art-rail" aria-label="Kaulto Signals"><div class="mini"><a class="kick" href="{p}signals.html">Kaulto Signals</a><p class="mini-h">See our trades before we make them.</p><p>An email and a text with the company, our price and why. £8 a month.</p><a class="pill" href="{p}signals.html">Find out more</a></div></aside>
</div>
<p class="disc">This article is for information only and is not investment advice. Kaulto may hold positions in companies mentioned. <a href="{p}legal.html">Important information</a></p>
</article>
<div class="wrap after">
{brief_box(p, "art")}
<section aria-labelledby="mo-h"><h2 class="h" id="mo-h">More from Kaulto</h2><div class="cards">{"".join(card(x, p) for x in others)}</div></section>
</div>"""
    return layout(a["path"], f"{a['title']} | Kaulto", a["standfirst"], body,
                  active=f"news/{a['section']}.html", head=head, image=img, kind="article")


def build_section(path, title, arts, desc, tape=False):
    p = "../"
    rows = "".join(f"""<li class="story"><div>{kicker(a, p) if path == "news/index.html" else ""}<h2><a href="{p}{a["path"]}">{esc(a["title"])}</a></h2><p>{esc(a["standfirst"])}</p>{meta_line(a)}</div>{photo(a, "std", "260px", full=False)}</li>"""
                   for a in arts) or "<li><p>No stories yet.</p></li>"
    tv = '<section class="tape" aria-label="Live market prices"><div class="wrap" data-tv="tape"></div></section>' if tape else ""
    body = f'{tv}<div class="wrap sec"><h1>{esc(title)}</h1><ul class="rows">{rows}</ul></div>'
    return layout(path, f"{title} | Kaulto", desc, body, active=path)


def build_page(pg, arts):
    recent = "".join(f'<li class="story">{kicker(a, "")}<h3><a href="{a["path"]}">{esc(a["title"])}</a></h3>{meta_line(a)}</li>' for a in arts[:4])
    body = pg["body"].replace("{{recent}}", f'<ul class="list">{recent}</ul>').replace("{{sms}}", SMS)
    return layout(pg["path"], pg["title"], pg["description"], body, active=pg.get("active") or pg["path"])


def build_404():
    return f"""<!DOCTYPE html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found | Kaulto</title><meta name="robots" content="noindex">
<style>body{{margin:0;font:17px/1.55 system-ui,sans-serif;background:#fff;color:#0b0b0b}}@media(prefers-color-scheme:dark){{body{{background:#0c0c0c;color:#f1f1f1}}}}
main{{max-width:640px;margin:0 auto;padding:80px 20px}}.k{{display:inline-grid;place-items:center;width:44px;height:44px;border-radius:12px;background:currentColor}}.k b{{color:#fff;mix-blend-mode:difference;font-size:24px}}
h1{{font-size:44px;letter-spacing:-.03em;margin:24px 0 8px}}a{{color:inherit}}</style></head>
<body><main><span class="k"><b>K</b></span><h1>Page not found</h1><p>That page has moved or never existed. <a href="{SITE_URL}/">Go to the Kaulto front page</a>.</p></main></body></html>
"""


def build_feed(arts):
    items = "".join(f"""<item><title>{esc(a["title"])}</title><link>{SITE_URL}/{a["path"]}</link><guid isPermaLink="true">{SITE_URL}/{a["path"]}</guid><pubDate>{email.utils.format_datetime(a["dt"])}</pubDate><category>{SECTIONS[a["section"]]}</category><description>{esc(a["standfirst"])}</description></item>
""" for a in arts[:30])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<title>Kaulto</title><link>{SITE_URL}/</link><description>{esc(TAGLINE)}</description><language>en-gb</language>
<atom:link href="{SITE_URL}/feed.xml" rel="self" type="application/rss+xml"/>
{items}</channel></rss>
"""


def build_sitemap(paths):
    urls = "".join(f"<url><loc>{SITE_URL}/{'' if p == 'index.html' else p}</loc><lastmod>{NOW:%Y-%m-%d}</lastmod></url>\n" for p in paths)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'


def main():
    arts = load_articles()
    diary = json.loads((ROOT / "content" / "diary.json").read_text(encoding="utf-8"))
    out = {"index.html": build_home(arts, diary)}
    for a in arts:
        out[a["path"]] = build_article(a, arts)
    out["news/index.html"] = build_section("news/index.html", "Latest", arts, "The latest market and company news and analysis from Kaulto.")
    for key, name in SECTIONS.items():
        out[f"news/{key}.html"] = build_section(f"news/{key}.html", name, [a for a in arts if a["section"] == key],
                                                f"{name} news and analysis from Kaulto.", tape=key == "markets")
    for pg in load_pages():
        out[pg["path"]] = build_page(pg, arts)
    out["404.html"] = build_404()
    out["feed.xml"] = build_feed(arts)
    out["sitemap.xml"] = build_sitemap([k for k in out if k.endswith(".html") and k != "404.html"])
    out["robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n"
    for path, text in out.items():
        f = ROOT / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    print(f"Built {len(out)} files from {len(arts)} stories.")


if __name__ == "__main__":
    main()
