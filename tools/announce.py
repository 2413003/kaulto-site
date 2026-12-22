#!/usr/bin/env python3
"""Tell search engines and feed readers about new and changed stories.

    python3 tools/announce.py BASE     the stories changed since commit BASE
    python3 tools/announce.py --all    every page in sitemap.xml

.github/workflows/announce.yml runs this by itself whenever a push changes a story, so nobody has to.
It waits until the pages are live, then:
- sends their addresses to IndexNow, which passes them to Bing, Yandex, Naver, Seznam and Yep (not Google);
- tells the WebSub hub named in feed.xml that the feed has changed, so feed readers fetch it at once.
Google takes no such notices: it reads sitemap.xml and news-sitemap.xml by itself.
Standard library only.
"""
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from build import INDEXNOW_KEY, SITE_URL, WEBSUB_HUB  # noqa: E402

AGENT = {"User-Agent": "KaultoAnnounce/1.0 (+https://kaulto.com)"}


def fetch(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={**AGENT, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except OSError as e:
        return 0, str(e)


def changed_paths(base):
    """The pages of the stories added or edited since BASE, then the front page and those stories' sections."""
    names = subprocess.run(["git", "diff", "--name-only", "--diff-filter=AMR", base, "HEAD", "--", "content/news"],
                           cwd=ROOT, check=True, capture_output=True, text=True).stdout.split()
    stories, sections = [], set()
    for n in names:
        f = ROOT / n
        stories.append(f"news/{re.sub(r'^[0-9]{4}-[0-9]{2}-[0-9]{2}-', '', f.stem)}.html")
        sections.add(re.search(r"^section:\s*(\w+)", f.read_text(encoding="utf-8"), re.M).group(1).lower())
    return stories + ["index.html", "news/index.html"] + [f"news/{s}.html" for s in sorted(sections)] if stories else []


def address(path):
    return f"{SITE_URL}/{'' if path == 'index.html' else path}"


def story_text(page):
    m = re.search(r"<article.*?</article>", page, re.S)
    return m.group(0) if m else page.strip()


def wait_until_live(paths, minutes=12):
    """GitHub Pages takes a minute or two to publish. A story is live once its text matches the copy in this folder."""
    end, waiting = time.time() + minutes * 60, list(paths)
    while True:
        waiting = [p for p in waiting if story_text(fetch(f"{address(p)}?check={int(time.time())}")[1])
                   != story_text((ROOT / p).read_text(encoding="utf-8"))]
        if not waiting or time.time() > end:
            return waiting
        time.sleep(20)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    if sys.argv[1] == "--all":
        locs = re.findall(r"<loc>(.*?)</loc>", (ROOT / "sitemap.xml").read_text(encoding="utf-8"))
        paths = [u[len(SITE_URL) + 1:] or "index.html" for u in locs]
    else:
        paths = changed_paths(sys.argv[1])
    if not paths:
        print("No story has changed.")
        return
    # the front page and the section pages change with every story, so only the stories and the key are checked
    stories = [p for p in paths if '<article class="wrap art">' in (ROOT / p).read_text(encoding="utf-8")]
    late = wait_until_live(stories + [f"{INDEXNOW_KEY}.txt"])
    if late:
        raise SystemExit("Not announced: these pages are not live yet: " + ", ".join(late))
    urls = [address(p) for p in paths]
    body = {"host": urllib.parse.urlsplit(SITE_URL).netloc, "key": INDEXNOW_KEY,
            "keyLocation": f"{SITE_URL}/{INDEXNOW_KEY}.txt", "urlList": urls}
    code, text = fetch("https://api.indexnow.org/indexnow", json.dumps(body).encode(),
                       {"Content-Type": "application/json; charset=utf-8"})
    print(f"IndexNow: {code} for {len(urls)} addresses {text[:200]}")
    hub, note = fetch(WEBSUB_HUB, urllib.parse.urlencode({"hub.mode": "publish", "hub.url": f"{SITE_URL}/feed.xml"}).encode())
    print(f"WebSub: {hub} {note[:200]}")
    if code not in (200, 202) or hub not in (200, 202, 204):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
