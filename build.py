#!/usr/bin/env python3
"""Build the Kaulto website.

    python3 build.py

Reads content/news/*.md (stories), content/pages/*.html (page bodies) and
content/diary.json (week ahead), and writes the finished site into this folder:
index.html, news/*.html, the product pages, feed.xml and sitemap.xml.
Standard library only. Runtime settings (Stripe link, email, sign-ups) live in
assets/config.js and need no rebuild.
"""
import datetime as dt
import email.utils
import hashlib
import html
import json
import pathlib
import re
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent
SITE_URL = "https://kaulto.com"
TAGLINE = "Market and company news, analysis and investing."
# In menu order. A section joins the menu and footer, and gets its page, with its first story.
SECTIONS = {"politics": "Politics", "companies": "Companies", "technology": "Technology", "markets": "Markets",
            "economy": "Economy", "climate": "Climate", "life": "Work & Life"}
LIVE = []  # the sections that have stories; main() fills it
NEWSLETTER = True  # the sign-up boxes, the Newsletter page and its links; see "Newsletter" in the README
HOME_MAX = 100  # about as many as ft.com; stories on the front page; older ones stay on the Latest and section pages
SOCIAL = [("LinkedIn", "https://www.linkedin.com/company/kaulto/"),
          ("YouTube", "https://www.youtube.com/@kaulto-1"),
          ("Facebook", "https://www.facebook.com/kaultomedia/")]
INDEXNOW_KEY = "ff4f6062c06c072454322422a563199d"  # proves to search engines that kaulto.com sent the notice; public by design. See tools/announce.py
WEBSUB_HUB = "https://pubsubhubbub.appspot.com/"  # tells feed readers at once that feed.xml has changed
LICENCES = {"CC0": "https://creativecommons.org/publicdomain/zero/1.0/",
            "CC BY 2.0": "https://creativecommons.org/licenses/by/2.0/",
            "CC BY 2.5": "https://creativecommons.org/licenses/by/2.5/",
            "CC BY 3.0": "https://creativecommons.org/licenses/by/3.0/",
            "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
            "CC BY-SA 2.0": "https://creativecommons.org/licenses/by-sa/2.0/",
            "CC BY-SA 2.5": "https://creativecommons.org/licenses/by-sa/2.5/",
            "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
            "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
            "Public domain": "https://creativecommons.org/publicdomain/mark/1.0/"}

esc = html.escape
NOW = dt.datetime.now(dt.timezone.utc)
ASSET_V = hashlib.md5(b"".join((ROOT / "assets" / n).read_bytes()
                               for n in ("site.css", "site.js", "config.js"))).hexdigest()[:8]


# ---------- helpers ----------
def long_date(d):
    return f"{d.day} {d:%B %Y}"


def short_date(d):
    return f"{d:%a} {d.day} {d:%b}"


def day_month(d):
    return f"{d.day} {d:%b}"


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


def licence_link(lic):
    return f'<a href="{LICENCES[lic]}" rel="license noopener">{esc(lic)}</a>' if lic in LICENCES else esc(lic)


def photo_credit(a):
    """Credit required by the licences of the Wikimedia Commons photos a story uses."""
    photos = [(a["image"], a.get("credit", ""), a.get("license", ""))]
    if a.get("animation"):
        photos += [tuple(x.strip() for x in p.split("|")) for p in a.get("animation_photos", "").split(";;") if p.strip()]
    credits = []
    for name, who, lic in photos:
        page = "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(name.replace(" ", "_"))
        credits.append(f'<a href="{page}" rel="noopener">{esc(who)}</a> / Wikimedia Commons, {licence_link(lic)}')
    if not a.get("animation"):
        return f"Photo: {credits[0]}"
    share = any(lic.startswith("CC BY-SA") for _, _, lic in photos)  # the licence asks that altered versions carry it too
    return (f'Photo illustration: Kaulto, from photos by {"; ".join(credits)}'
            + (f'. The illustration is shared under {licence_link("CC BY-SA 4.0")}' if share else ""))


def animation(a):
    """Address of an animated story's files, without the ending. See tools/ANIMATIONS.md."""
    return f"/assets/animations/{a['animation']}"


def photo(a, cls="wide", sizes="100vw", eager=False, widths=(500, 960, 1280), film=True):
    """widths: the sizes offered to the browser. Keep to ones Wikimedia serves: 250, 330, 500, 960, 1280.
    film: whether an animated story plays here; otherwise its still shows."""
    if not a.get("image"):
        return ""
    clip = ""
    if a.get("animation"):  # the loop lies over its own still; the small pictures beside headlines stay still
        w, h = 1280, 720
        src = animation(a) + ".jpg"
        srcset = f"{animation(a)}-500.jpg 500w, {src} 1280w"
        if film and max(widths) > 500:
            clip = (f'<video src="{animation(a)}.mp4" autoplay muted loop playsinline disablepictureinpicture '
                    f'disableremoteplayback aria-hidden="true" tabindex="-1"></video>')
    else:
        w, h = (int(x) for x in a["image_size"].split("x"))
        fit = [n for n in widths if n <= w]
        src = commons(a["image"], 960 if 960 in fit else max(fit, default=500))
        srcset = ", ".join(f"{commons(a['image'], n)} {n}w" for n in fit)
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    img = (f'<img src="{src}" srcset="{srcset}" sizes="{sizes}" '
           f'width="1280" height="{round(1280 * h / w)}" alt="{esc(a.get("image_alt", ""))}" {load} decoding="async">')
    return f'<div class="ph {cls}">{img}{clip}</div>'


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
        if meta.get("animation"):
            lost = [n for n in (".mp4", ".jpg", "-500.jpg") if not (ROOT / (animation(meta)[1:] + n)).exists()]
            if lost or not meta.get("image"):
                raise SystemExit(f"{f.name}: an animated story needs its photo fields and its files in assets/animations/ (missing: {', '.join(lost) or 'image'})")
        html_body = markdown(body)
        if meta.get("image"):  # the photo credit goes at the end of the sources
            credit = f"<li>{photo_credit(meta)}</li>"
            if "</ul></aside>" in html_body:
                i = html_body.rindex("</ul></aside>")
                html_body = html_body[:i] + credit + html_body[i:]
            else:
                html_body += f'\n<aside class="srcs"><ul>{credit}</ul></aside>'
        meta["html"] = html_body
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
    here = ' aria-current="page"' if active == "news/index.html" else ""
    links = [f'<a class="nav-m" href="{p}news/index.html"{here}>Latest</a>']  # in the phone menu only
    for item in [(f"news/{k}.html", esc(SECTIONS[k])) for k in LIVE] + ([None, ("newsletter.html", "Newsletter")] if NEWSLETTER else []):
        if item is None:
            links.append('<span class="sep" aria-hidden="true"></span>')
            continue
        href, label = item
        cur = ' aria-current="page"' if href == active else ""
        links.append(f'<a href="{p}{href}"{cur}>{label}</a>')
    return f"""<header class="mast">
<div class="wrap brandrow"><div class="mob"><button class="burger" type="button" aria-controls="nav" aria-expanded="false" aria-label="Menu"><svg viewBox="0 0 24 24" aria-hidden="true"><path class="b" d="M4 7h16M4 12h16M4 17h16"/><path class="x" d="M6 6l12 12M18 6L6 18"/></svg></button></div>
<a class="logo" href="{p}index.html" aria-label="Kaulto home"><span class="wm">Kaulto</span></a>
<nav class="nav" id="nav" aria-label="Main">{"".join(links)}</nav>{f'<a class="subs" href="{p}newsletter.html">Subscribe</a>' if NEWSLETTER else ""}
</div>
</header>"""


def footer(p):
    social = "".join(f'<a href="{u}" rel="noopener">{n}</a>' for n, u in SOCIAL)
    return f"""<footer class="foot"><div class="wrap">
<div class="foot-top"><a class="logo" href="{p}index.html" aria-label="Kaulto home"><span class="wm">Kaulto</span></a></div>
<div class="cols">
<div><h2>News</h2><a href="{p}news/index.html">Latest</a>{"".join(f'<a href="{p}news/{k}.html">{esc(SECTIONS[k])}</a>' for k in LIVE)}</div>
<div><h2>Kaulto</h2>{f'<a href="{p}newsletter.html">Newsletter</a>' if NEWSLETTER else ""}<a href="{p}legal.html">Legal</a><a href="{p}legal.html#privacy">Privacy</a><span data-email hidden></span></div>
<div><h2>Follow</h2>{social}</div>
</div>
<p class="copy">© {NOW.year} Kaulto</p>
</div></footer>"""


def layout(path, title, desc, body, active=None, head="", image=None, kind="website", extra_meta="", share_title=None):
    p = "../" * path.count("/")
    canon = SITE_URL + "/" + ("" if path == "index.html" else path)
    image = image or SITE_URL + "/assets/og.png"
    # on phones only the article text is in the serif
    serif = f'<link rel="preload" href="{p}assets/fonts/serif-latin.woff2" as="font" type="font/woff2"{"" if kind == "article" else ' media="(min-width: 700px)"'} crossorigin>\n'
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="robots" content="max-image-preview:large">{extra_meta}
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canon}">
<meta property="og:site_name" content="Kaulto">
<meta property="og:locale" content="en_GB">
<meta property="og:type" content="{kind}">
<meta property="og:title" content="{esc(share_title or title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{esc(image)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#000000" media="(max-width: 899px)">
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
THUMB = "120px"  # the picture beside a headline on a phone
BIG = (330, 500, 960)  # widths for a picture that fills a phone's screen


def card(a, p, sizes=f"(min-width: 700px) 320px, {THUMB}"):
    return f"""<article class="story card">{photo(a, "std", sizes)}
<h3><a href="{p}{a["path"]}">{esc(a["title"])}</a></h3></article>"""


def label(a):
    """The topic label above a headline on the front page: the story's sector, or else its section."""
    s = (a.get("sector") or SECTIONS[a["section"]]).strip()
    return s[:1].upper() + s[1:]


def kicker(a):
    return (f'<p class="kk"><span>{esc(label(a))}</span>'
            f'<time datetime="{a["dt"].isoformat()}">{day_month(a["dt"])}</time></p>')


def tease(a, p, cls="", pic=None, summary=False, tag="h3", eager=False, widths=(250, 330, 500), film=False):
    """A story on the front page: its picture (if `pic` gives the sizes), its label and date, its headline
    and, if asked for, its standfirst. Only the lead plays its animation; the others show a still."""
    img = photo(a, "wide", pic, eager=eager, widths=widths, film=film) if pic else ""
    sf = f'<p class="sum">{esc(a["standfirst"])}</p>' if summary else ""
    cls = " ".join(x for x in ("story t", cls, "" if img else "np") if x)
    return (f'<article class="{cls}">{img}{kicker(a)}'
            f'<{tag}><a href="{p}{a["path"]}">{esc(a["title"])}</a></{tag}>{sf}</article>')


def timed(a, p):
    """A line of the Latest list: the date, then the headline."""
    return (f'<li class="story"><time datetime="{a["dt"].isoformat()}">{day_month(a["dt"])}</time>'
            f'<h3><a href="{p}{a["path"]}">{esc(a["title"])}</a></h3></li>')


GRID_SIZES = "(min-width: 1000px) 282px, (min-width: 560px) 46vw, "  # then the size on a phone


def band(title, href, ident, items, p, after=""):
    """A band of the front page: a heading and up to two rows of four stories with small pictures. So that no
    row is left part empty, the first stories of a band whose number would leave a gap are set on their side,
    the words beside the picture and the standfirst shown, and take two places each. Phones have their own bands: see phone_modules."""
    n = len(items)
    wide = n if n < 3 else -n % 4
    cells = "".join(tease(a, p, ("w solo" if n == 1 else "w") if i < wide else "", pic=GRID_SIZES + "1px", summary=i < wide)
                    for i, a in enumerate(items))
    head = f'<a href="{p}{href}">{title}</a>' if href else title
    return (f'<section class="fp-band" aria-labelledby="b-{ident}"><h2 class="h" id="b-{ident}">{head}</h2>'
            f'<div class="fp-grid">{cells}</div>{after}</section>\n')


def brief_box(p, ident):
    """The newsletter sign-up box. site.js sends the form (form[data-lead]) to the address in config.js."""
    return f"""<section class="brief" aria-labelledby="{ident}-h"><div><h2 id="{ident}-h">The Kaulto Brief</h2>
<p>Free market analysis, by email.</p></div>
<form class="inline" data-lead="newsletter" data-done="You're signed up.">
<label class="sr" for="{ident}-email">Email address</label><input id="{ident}-email" type="email" name="email" placeholder="Your email" autocomplete="email" maxlength="254" required>
<input class="hp" name="company" tabindex="-1" autocomplete="off" aria-hidden="true">
<button class="pill" type="submit">Sign up</button>
<p class="status" role="status" aria-live="polite"></p>
</form>
</section>"""


def brief_link(p, ident="home"):
    """The newsletter on the front page: a line and a button to its page. No form there, as neither ft.com nor
    bloomberg.com has one on its front page (Galen's ruling, 22 December 2026)."""
    return f"""<section class="brief go" aria-labelledby="{ident}-h"><div><h2 id="{ident}-h">The Kaulto Brief</h2>
<p>Free market analysis, by email.</p></div>
<a class="pill" href="{p}newsletter.html" aria-label="Subscribe to The Kaulto Brief">Subscribe</a></section>"""


def phone_modules(pool, p):
    """What follows the top stories on a phone, in the way of bloomberg.com: Latest, the newsletter, then a module
    for each section. A section runs in blocks of nine: a story under a wide photo, up to four headlines, then up to four
    stories in pairs under small photos. The page grows with the number of stories and leaves none out. Each story is in one section. Only Latest repeats: it lists the newest six after the top stories,
    which come up again in their sections, as on bloomberg.com."""
    big, half = "(min-width: 700px) 1px, 100vw", "(min-width: 700px) 1px, 46vw"
    topics = {}
    for a in pool:  # newest first, so the section with the newest story leads
        topics.setdefault(a["section"], []).append(a)
    out = (f'<section class="lt" aria-labelledby="m-latest"><h2 class="h" id="m-latest"><a href="{p}news/index.html">Latest</a></h2>'
           f'<ol class="timed">{"".join(timed(a, p) for a in pool[:6])}</ol>'
           f'<p class="see"><a href="{p}news/index.html">See all latest</a></p></section>\n')
    if NEWSLETTER:
        out += brief_link(p, "m-brief") + "\n"

    def lines(items):
        rows = "".join(f'<li class="story t"><h3><a href="{p}{a["path"]}">{esc(a["title"])}</a></h3></li>' for a in items)
        return f'<ul class="hl">{rows}</ul>' if items else ""

    for key, items in topics.items():
        head = f'<a href="{p}news/{key}.html">{esc(SECTIONS[key])}</a>'
        out += f'<section aria-labelledby="m-{key}"><h2 class="h" id="m-{key}">{head}</h2>'
        for n in range(0, len(items), 9):
            heads, pairs = items[n + 1:n + 5], items[n + 5:n + 9]
            if len(pairs) % 2:  # an odd one joins the headlines
                heads, pairs = heads + pairs[:1], pairs[1:]
            out += (tease(items[n], p, "big", pic=big, summary=True, widths=BIG) + lines(heads)
                    + (f'<div class="pairs">{"".join(tease(a, p, pic=half) for a in pairs)}</div>' if pairs else ""))
        out += "</section>\n"
    return out


def index_strip(markets):
    """FTSE 100 and S&P 500 % change on the day, from content/markets.json.
    The figures are a button: tapping them shows how often they update."""
    items = []
    for m in markets["indices"]:
        cls = "up" if m["change"] >= 0 else "dn"
        val = f'{"+" if m["change"] >= 0 else "−"}{abs(m["change"]):.{m.get("places", 2)}f}%'
        items.append(f'<span><b>{esc(m["name"])}</b> <span class="{cls}">{val}</span></span>')
    return (f'<section class="idx" aria-label="FTSE 100 and S&amp;P 500"><div class="wrap idx-row">'
            f'<button class="idx-btn" type="button" aria-expanded="false" aria-controls="idx-note" aria-describedby="idx-note">{"".join(items)}</button>'
            f'<p class="idx-note" id="idx-note" hidden>Updated hourly while markets are open.</p></div></section>')


# ---------- pages ----------
def build_home(arts, diary, markets):
    """The front page shows the newest HOME_MAX stories, each once, laid out the way ft.com and bloomberg.com
    lay out theirs (Galen's ruling, 22 December 2026). Three columns at the top: the lead; the next three; and
    the next five under Latest with their dates, above the newsletter box. Then the week ahead in one line, a
    band of up to eight for each section that still has two or more stories, and the rest under More stories.
    Every story carries its sector as a label, and its date. On a phone, laid out as bloomberg.com is on one: the lead and the second story,
    each under a wide photo; the next two side by side; then phone_modules in place of the right-hand
    column, the week ahead and the bands."""
    p = ""
    lead = next((a for a in arts if a.get("lead") == "true"), arts[0])
    rest = [a for a in arts if a is not lead]
    shown = rest[:HOME_MAX - 1]
    top, latest, pool = shown[:3], shown[3:8], shown[8:]
    phone = phone_modules(shown[3:], p)
    # the pictures of the second and third show on phones only
    second = "".join(tease(a, p, pic="(min-width: 700px) 1px, 46vw" if i else "(min-width: 1160px) 290px, (min-width: 700px) 36vw, 100vw",
                           summary=i == 0, widths=(250, 330, 500) if i else BIG) for i, a in enumerate(top))
    lower = ""
    groups = {sec: [a for a in pool if a["section"] == sec] for sec in SECTIONS}
    # A band holds eight. A section keeps its band only while that doesn't set it above newer stories
    # that another section's band had no room for: those go under More stories, in date order.
    spill = max((a["dt"] for items in groups.values() for a in items[8:]), default=None)
    for sec, items in groups.items():
        items = items[:8]
        if len(items) >= 2 and (spill is None or items[0]["dt"] >= spill):
            pool = [a for a in pool if a not in items]
            lower += band(esc(SECTIONS[sec]), f"news/{sec}.html", sec, items, p)
    if pool:
        # the link shows only once there are more stories than the front page carries
        all_link = '<p class="all"><a href="news/index.html">All stories</a></p>' if len(rest) > len(shown) else ""
        if len(pool) <= 4:
            lower += band("More stories", "", "more", pool, p, all_link)
        else:
            rows = "".join(f'<li class="story">{kicker(a)}<h3><a href="{p}{a["path"]}">{esc(a["title"])}</a></h3></li>' for a in pool)
            lower += (f'<section class="fp-band" aria-labelledby="b-more"><h2 class="h" id="b-more">More stories</h2>'
                      f'<ul class="fp-more">{rows}</ul>{all_link}</section>\n')
    # site.js drops the dates that have passed by the time the page is read, and keeps the next four
    days = "".join(f'<li data-date="{d["date"]}"><time datetime="{d["date"]}">{short_date(dt.date.fromisoformat(d["date"]))}</time><span>{esc(d["what"])}</span></li>'
                   for d in diary if d["date"] >= NOW.date().isoformat())
    body = f"""<h1 class="sr">Kaulto: market and company news, analysis and investing</h1>
{index_strip(markets)}
<div class="wrap fp">
{tease(lead, p, "lead", pic="(min-width: 1160px) 540px, (min-width: 700px) 60vw, 100vw", summary=True, tag="h2", eager=True, widths=(500, 960, 1280), film=True)}
{f'<section class="fp-top" aria-label="Top stories">{second}</section>' if top else ""}
<aside class="fp-rail" aria-label="Latest stories and newsletter">
{f'<section aria-labelledby="lt-h"><h2 class="h" id="lt-h"><a href="news/index.html">Latest</a></h2><ol class="timed">{"".join(timed(a, p) for a in latest)}</ol></section>' if latest else ""}
{brief_link(p) if NEWSLETTER else ""}
</aside>
</div>
{f'<section class="diary" aria-labelledby="wa-h"><div class="wrap"><h2 id="wa-h">Week ahead</h2><ul>{days}</ul></div></section>' if days else ""}
{f'<div class="wrap fp-bands">{chr(10)}{lower}</div>' if lower else ""}
<div class="wrap fp-m">
{phone}</div>
"""
    # tells search engines the site's name and which social pages are its own
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "Kaulto", "url": SITE_URL + "/"},
        {"@type": "NewsMediaOrganization", "name": "Kaulto", "url": SITE_URL + "/",
         "logo": SITE_URL + "/assets/favicon-192.png", "sameAs": [u for _, u in SOCIAL]}]}
    return layout("index.html", "Kaulto: market news, analysis and investing",
                  "Market and company news and analysis from Kaulto.",
                  body, head='<script type="application/ld+json">' + json.dumps(ld) + "</script>\n")


def share_image(a):
    """Address, width and height of the picture that search results, link previews and feeds show for a story."""
    if a.get("animation"):
        return SITE_URL + animation(a) + ".jpg", 1280, 720
    w, h = (int(x) for x in a["image_size"].split("x"))
    return commons(a["image"], 1280), 1280, round(1280 * h / w)


def share_meta(a):
    out = (f'<meta property="article:published_time" content="{a["dt"].isoformat()}">\n'
           f'<meta property="article:section" content="{esc(SECTIONS[a["section"]])}">\n')
    if a.get("image"):  # these describe the og:image that layout() writes, so they must come after it
        _, w, h = share_image(a)
        out += (f'<meta property="og:image:width" content="{w}">\n<meta property="og:image:height" content="{h}">\n'
                f'<meta property="og:image:alt" content="{esc(a.get("image_alt", ""))}">\n')
    return out


def build_article(a, arts):
    p = "../"
    canon = f"{SITE_URL}/{a['path']}"
    others = [x for x in arts if x is not a][:3]
    share = urllib.parse.quote(canon, safe="")
    img = share_image(a)[0] if a.get("image") else None
    sector = label(a)
    cap = '\n<p class="cap">Photo illustration: Kaulto</p>' if a.get("animation") else ""
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": a["title"],
          "description": a["standfirst"], "datePublished": a["dt"].isoformat(), "dateModified": a["dt"].isoformat(),
          "author": {"@type": "Organization", "name": "Kaulto", "url": SITE_URL},
          "publisher": {"@type": "Organization", "name": "Kaulto",
                        "logo": {"@type": "ImageObject", "url": SITE_URL + "/assets/favicon-192.png"}},
          "articleSection": SECTIONS[a["section"]], "isAccessibleForFree": True,
          "mainEntityOfPage": canon}
    if img:
        ld["image"] = [img]
    box = brief_box(p, "art") + "\n" if NEWSLETTER else ""
    head = share_meta(a) + '<script type="application/ld+json">' + json.dumps(ld).replace("</", "<\\/") + "</script>\n"
    body = f"""<article class="wrap art">
<p class="kk"><span>{esc(sector)}</span></p>
<h1>{esc(a["title"])}</h1>
<p class="sf">{esc(a["standfirst"])}</p>
<div class="byline"><time datetime="{a["dt"].isoformat()}">{long_date(a["dt"])}</time>
<span class="share"><a href="https://www.linkedin.com/sharing/share-offsite/?url={share}" rel="noopener">LinkedIn</a><a href="https://x.com/intent/post?url={share}&amp;text={urllib.parse.quote(a["title"])}" rel="noopener">X</a><button type="button" data-copy>Copy link</button></span></div>
{photo(a, "wide", "(min-width: 1040px) 1000px, 100vw", eager=True)}{cap}
<div class="art-grid">
<div class="body">
{a["html"]}
</div>
</div>
</article>
<div class="wrap after">
{box}<section aria-labelledby="mo-h"><h2 class="h" id="mo-h">More from Kaulto</h2><div class="cards">{"".join(card(x, p) for x in others)}</div></section>
</div>"""
    return layout(a["path"], f"{a['title']} | Kaulto", a["standfirst"], body,
                  active=f"news/{a['section']}.html", head=head, image=img, kind="article", share_title=a["title"])


def build_section(path, title, arts, desc):
    p = "../"
    rows = "".join(f"""<li class="story"><div>{kicker(a)}<h2><a href="{p}{a["path"]}">{esc(a["title"])}</a></h2><p>{esc(a["standfirst"])}</p></div>{photo(a, "std", "(min-width: 700px) 260px, " + (THUMB if i else "100vw"))}</li>"""
                   for i, a in enumerate(arts)) or "<li><p>No stories yet.</p></li>"
    body = f'<div class="wrap sec"><h1>{esc(title)}</h1><ul class="rows">{rows}</ul></div>'
    return layout(path, f"{title} | Kaulto", desc, body, active=path)


def switch(body, name, on):
    """In a page body, keep {{#name}}…{{/name}} when the switch is on and {{^name}}…{{/name}} when it is off."""
    body = re.sub(r"\{\{#%s\}\}(.*?)\{\{/%s\}\}" % (name, name), lambda m: m.group(1) if on else "", body, flags=re.S)
    return re.sub(r"\{\{\^%s\}\}(.*?)\{\{/%s\}\}" % (name, name), lambda m: "" if on else m.group(1), body, flags=re.S)


def build_page(pg, arts):
    recent = "".join(f'<li class="story"><h3><a href="{a["path"]}">{esc(a["title"])}</a></h3></li>' for a in arts[:4])
    credits = "".join(f'<li>{esc(a.get("caption") or a["title"])}. {photo_credit(a)}</li>' for a in arts if a.get("image"))
    body = (switch(pg["body"], "newsletter", NEWSLETTER).replace("{{recent}}", f'<ul class="list">{recent}</ul>')
            .replace("{{photo_credits}}", f"<ul>{credits}</ul>"))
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
    def picture(a):
        if not a.get("image"):
            return ""
        url, w, h = share_image(a)
        return f'<media:content url="{esc(url)}" medium="image" type="image/jpeg" width="{w}" height="{h}"/>'
    items = "".join(f"""<item><title>{esc(a["title"])}</title><link>{SITE_URL}/{a["path"]}</link><guid isPermaLink="true">{SITE_URL}/{a["path"]}</guid><pubDate>{email.utils.format_datetime(a["dt"])}</pubDate><category>{esc(SECTIONS[a["section"]])}</category><description>{esc(a["standfirst"])}</description>{picture(a)}</item>
""" for a in arts[:30])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/"><channel>
<title>Kaulto</title><link>{SITE_URL}/</link><description>{esc(TAGLINE)}</description><language>en-gb</language>
<atom:link href="{SITE_URL}/feed.xml" rel="self" type="application/rss+xml"/>
<atom:link href="{WEBSUB_HUB}" rel="hub"/>
{items}</channel></rss>
"""


def build_sitemap(paths, arts):
    """Every page, with the date its content last changed: a story's own date, and for the front page and the
    section pages the date of their newest story. Google ignores lastmod on a site where it isn't true."""
    changed = {a["path"]: a["dt"] for a in arts}
    changed["index.html"] = changed["news/index.html"] = arts[0]["dt"]
    for a in reversed(arts):
        changed[f"news/{a['section']}.html"] = a["dt"]
    urls = "".join(f"<url><loc>{SITE_URL}/{'' if p == 'index.html' else p}</loc>"
                   + (f"<lastmod>{changed[p].isoformat()}</lastmod>" if p in changed else "") + "</url>\n" for p in paths)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'


def build_news_sitemap(arts):
    """The stories of the past two days, in the form Google News asks for."""
    urls = "".join(f"""<url><loc>{SITE_URL}/{a["path"]}</loc><news:news><news:publication><news:name>Kaulto</news:name><news:language>en</news:language></news:publication><news:publication_date>{a["dt"].isoformat()}</news:publication_date><news:title>{esc(a["title"])}</news:title></news:news></url>
""" for a in arts if NOW - a["dt"] < dt.timedelta(days=2))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            f'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n{urls}</urlset>\n')


def main():
    arts = load_articles()
    LIVE[:] = [k for k in SECTIONS if any(a["section"] == k for a in arts)]
    diary = json.loads((ROOT / "content" / "diary.json").read_text(encoding="utf-8"))
    markets = json.loads((ROOT / "content" / "markets.json").read_text(encoding="utf-8"))
    out = {"index.html": build_home(arts, diary, markets)}
    for a in arts:
        out[a["path"]] = build_article(a, arts)
    out["news/index.html"] = build_section("news/index.html", "Latest", arts, "The latest market and company news and analysis from Kaulto.")
    for key in LIVE:
        name = SECTIONS[key]
        out[f"news/{key}.html"] = build_section(f"news/{key}.html", name, [a for a in arts if a["section"] == key],
                                                f"{name} news and analysis from Kaulto.")
    for pg in load_pages():
        if pg["path"] == "newsletter.html" and not NEWSLETTER:
            (ROOT / pg["path"]).unlink(missing_ok=True)  # switched off: take the page down
            continue
        out[pg["path"]] = build_page(pg, arts)
    out["404.html"] = build_404()
    out["feed.xml"] = build_feed(arts)
    out["sitemap.xml"] = build_sitemap([k for k in out if k.endswith(".html") and k != "404.html"], arts)
    out["news-sitemap.xml"] = build_news_sitemap(arts)
    out[f"{INDEXNOW_KEY}.txt"] = INDEXNOW_KEY
    out["robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\nSitemap: {SITE_URL}/news-sitemap.xml\n"
    for path, text in out.items():
        f = ROOT / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    print(f"Built {len(out)} files from {len(arts)} stories.")


if __name__ == "__main__":
    main()
