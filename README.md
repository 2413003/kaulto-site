# kaulto.com

Kaulto's website: market and company news.

Kaulto Research (£8/month) is switched off for now. It came off with the newsletter in the commit "Switch off the newsletter and Kaulto Research for now"; the newsletter is back (see Newsletter below), so restore only that commit's Research parts. The Stripe product, payment link and customer portal still exist.

Plain HTML, CSS and JavaScript, built by `build.py` (Python standard library only). The built pages are committed, so GitHub Pages serves the repo as it is.

## Go live

1. **Contact email.** Add it to `email` in `assets/config.js` (shown in the footer and on the Legal page). The privacy text needs one now that the site collects email addresses.
2. **Hosting.** Settings → Pages → Deploy from a branch → `main`, `/ (root)`. Set the custom domain to `kaulto.com` and point the domain's DNS at GitHub Pages ([GitHub's guide](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)). This replaces the Carrd site.

Settings in `assets/config.js` take effect when committed; no rebuild needed.

## Analytics

Google Analytics runs through the Google tag whose ID is `analyticsId` in `assets/config.js` (`GTM-K4NC923T`, the Kaulto web stream's tag, Measurement ID `G-L3DJXR09S2`). Emptying it switches analytics off. After changing it, run `python3 build.py` so every page loads the new settings.

There is no cookie question (Galen's decision, 19 December 2026): the tag loads for every visitor. Don't add a cookie banner or pop-up back. Visitors can switch analytics off, and on again, with the "Turn off analytics" link in the Privacy section of the Legal page, which the footer's Privacy link opens (Galen moved it out of the footer itself on 21 December 2026). That section's text switches to the analytics wording by itself. Analytics stays off for visitors who switched it off, for browsers that send a Global Privacy Control signal and for automated browsers, unless someone switches it on in that browser.

UK rules (PECR Schedule A1, in force since 5 February 2026) allow analytics cookies without consent only for statistics used to improve the site, when visitors are told and can object easily, and when the provider uses the data only on the site's behalf. Whether Google Analytics fits this exception is disputed. To stay as close to it as possible: keep the Privacy text and the off link in place, keep every data sharing setting off in the Google Analytics account (Admin > Account settings), and never switch on Google signals or advertising features.

Checks of the live site must not be counted as visits. Automated browsers are left out by themselves: the site skips the tag when `navigator.webdriver` is set or the user agent contains `HeadlessChrome` or `Claude-Agent` (Claude's cloud browser). For any other browser that shouldn't be counted, open `https://kaulto.com/?analytics=off` once; it switches analytics off in that browser. Never click "Turn on analytics" during a check.

The tag is added by script, so Google's "Test installation" button may not see it; check the Realtime report instead. The newsletter sign-up is the site's only form. Analytics records that it was used (a `form_start` event) but never the address: site.js denies `ad_user_data`, and User-provided data collection (Admin > Data collection) must stay off. A check on 20 December 2026 found neither the address nor a hash of it in anything the tag sends. Review this and the privacy text before adding any other form.

MK Chess has its own stream (`G-0M2KYCHMVW`); never put that ID here, or the two sites' numbers would mix.

## Newsletter

The Kaulto Brief sign-up form is on its own page (`newsletter.html`) and in a box after every article. The front page only links to that page, with a line and a Subscribe button and no form, because neither ft.com nor bloomberg.com has a form on its front page (Galen's ruling, 22 December 2026). Newsletter is also in the menu and footer. `NEWSLETTER` in `build.py` switches all of it off and on again; run `python3 build.py` after changing it. The newsletter parts of the privacy text follow the same switch (`{{#newsletter}}…{{/newsletter}}` in `content/pages/legal.html`).

Each sign-up is emailed to the address in `signups` in `assets/config.js` by FormSubmit (formsubmit.co): the subscriber's address and the page they signed up on. Galen asked for email instead of Firebase on 21 December 2026, as the easiest way to receive them, so sign-ups no longer go to Firestore. A new address has to be activated once: after the first sign-up FormSubmit emails it an "Activate Form" link, and holds sign-ups until it is clicked. The address is visible in the site's code; FormSubmit's confirmation email gives a random string that can replace it in `signups` to hide it. After changing `signups`, run `python3 build.py`. FormSubmit keeps a copy of each sign-up for 30 days, as the privacy text says; update that text if the service changes.

Every newsletter email needs an unsubscribe link: the privacy text promises one, and UK rules require it.

## Being found

Galen asked for the site to promote itself without him (22 December 2026). That day Google listed one page of kaulto.com, the Legal page, and Bing none. `build.py` and `tools/announce.py` now do what can be done from here, and nothing needs running by hand:

- `sitemap.xml` gives each page the date its content last changed; `news-sitemap.xml` lists the stories of the past two days for Google News. `robots.txt` names both. Search Console is the only way to submit them to Google directly.
- Every page allows large picture previews, which Google Discover asks for. Stories carry their headline, date, section and picture for search results and link previews, and `feed.xml` carries pictures.
- `.github/workflows/announce.yml` runs `tools/announce.py` whenever a push changes a story. Once the story is live it sends its address to IndexNow (Bing, Yandex, Naver, Seznam and Yep, not Google) and tells feed readers that the feed has changed. The key file in the root folder proves the notice came from this site; don't delete it. To announce every page again: `python3 tools/announce.py --all`. Do that only after a change to all of them.

Don't post links in Trading 212's communities by script or on a schedule. Its Community Guidelines bar unsolicited promotion and repetitive content.

## Add a story

1. Copy a file in `content/news/` to `content/news/YYYY-MM-DD-short-slug.md` and edit it.
2. Run `python3 build.py`.
3. Commit everything.

The newest story leads the front page; add `lead: true` to pin a different one.

The front page shows every story, newest first, up to the newest 100 (`HOME_MAX` in `build.py`), each one once, laid out like the front pages of ft.com and bloomberg.com (Galen's ruling, 22 December 2026). At the top are three columns: the lead; the next three; and the next five under Latest with their dates, above the newsletter box. Below come the week ahead in one line, a band of up to eight stories with small pictures for each section that has two or more left, and the rest under More stories. Every story carries its `sector` as a label, and its date. A section loses its band once that would set it above newer stories that another band had no room for. Galen wants the front page to carry many stories, as ft.com and bloomberg.com do (20 December 2026), so don't cut that number or hide stories from it. Past 100, an "All stories" link leads to the Latest page, which lists everything.

Phones have their own look, the last part of `assets/site.css`, laid out as bloomberg.com is on one. Galen said the site looked nothing like ft.com or bloomberg.com on a phone and sent screenshots and full-page PDFs of both (22 December 2026). It follows Bloomberg rather than a mix of the two, because Kaulto is black and white with a sans-serif wordmark. From those files:

- A black header with the menu, the wordmark beside it and Subscribe, then the two market figures as dark chips. Nothing sits between the header and the figures (Galen's ruling): the sections are in the menu.
- The lead, then the second story, each under a 16:9 photo inside the margins; the next two side by side; Latest, the newest six after those four, in red with a date column; a link to the newsletter; then a module for each section: one story under a photo, headlines, then pairs under small photos. Only Latest repeats stories shown elsewhere, as Bloomberg's does.
- Length: on 22 December 2026 the same screen width showed about 100 headlines over 14,700 points on ft.com and 125 over 28,200 on bloomberg.com; Kaulto had 14 stories. The page lengthens as stories are added. Don't pad it by repeating stories.
- Everything is in Sora (Galen's ruling, 22 December 2026), never another sans-serif or a serif headline; only article text is in Source Serif 4. Main headlines are 23px, other headlines 15px and summaries 13.5px, a little smaller and tighter than Bloomberg's because Sora is wider. The topic is in plain black type above the bigger headlines. Dates show only in Latest, on the section pages and on the story.
- A thin grey line the width of the screen between modules, no filled boxes, and a dark footer with two columns of links.
- No Week ahead: neither site has one.

A scheduled task ("Kaulto stories") adds two stories a day, one at each run, following these steps.

Stories cover the range of topics ft.com and bloomberg.com do (Galen's ruling, 22 December 2026; until then they were about companies only): politics and policy, companies, technology, markets, the economy, and work and life. No two stories running are in the same section. There is no Climate section (Galen removed it on 24 December 2026): don't add it back. An energy, farming or weather story goes in the section it fits best, usually the economy, companies or politics. Stories are not about the stock market. Share prices, market reactions, valuations and analysts' forecasts stay out of all but about one story in seven (`stocks: yes`); the rest don't mention them at all.

Headlines read like FT or Bloomberg headlines: one plain declarative sentence with a subject and an active verb, saying who is doing what and why. No labels, riddles or clever contrasts.

Headlines are as short as theirs: about 60 characters and 8 to 11 words, and never more than 65 characters (Galen's rule, 21 December 2026, after he called Kaulto's titles, then 70 to 87 characters, too long). Bloomberg's news headlines measured that day had a median of 62 characters. A headline has one main clause and at most one short qualifier; second causes, dates and extra figures go in the standfirst. Count the characters before publishing.

Stories are shaped like FT and Bloomberg news stories (Galen's rule, 21 December 2026, after a comparison with Bloomberg's own story on the same news):

- The standfirst is one line: a single sentence of 12 to 20 words.
- No subheadings and no figures box. The story is continuous prose.
- Paragraphs are short: one to three sentences, and no more than about 60 words.
- Two to four short quotations from named people, each under 25 words, taken word for word from a primary source.
- Sources are named in the sentences that rely on them, with a few inline links to primary documents. There is no source list at the end. The addresses a story used are kept in its `sources` front-matter line, which the site does not show.

All 14 stories then on the site were reshaped this way; only that day's story had quotations added.

Stories must not be repetitive. Each one is about a broader theme, not only the day's event, and consecutive stories differ in format, sector, headline shape, structure and photo. `format`, `sector`, `theme` and `stocks` record what has been done, so check them across recent stories before writing a new one.

Every story has a photo (Galen's rule, 19 December 2026). Never publish a story without one, and never remove the photo fields to get a story out. A photo is chosen only after looking at it. If no photo can be fetched and checked, the story waits.

About one story in ten has an animated picture in the style of ft.com and bloomberg.com (Galen's rule, 20 December 2026). `tools/ANIMATIONS.md` says when, how they should look and how to make one with `tools/animate.py`. The photo fields are still filled in, so the story falls back to its photo if the `animation` line is taken out.

Front matter:

| Field | Example |
|---|---|
| `title` | Fed lifts rates to 4–4.25% and signals… |
| `standfirst` | One line under the headline: a single sentence of 12 to 20 words |
| `section` | `politics` (governments, diplomacy, conflict, law), `companies`, `technology`, `markets`, `economy` or `life` (work, property, travel, sport, culture; shown as Work & Life). A section joins the menu and the front page with its first story |
| `date` | `2026-12-12T20:00:00+00:00` |
| `format` | The kind of story: `theme`, `deal`, `explainer`, `profile`, `numbers`, `sector`, `crisis`, `ruling`, `results`, `policy`, `data`, `trend`, `finding` (not shown on the site) |
| `sector` | The industry or topic, e.g. `retail`, `AI and chips`, `UK politics`. It is the label above the headline on the front page, so keep it to three words at most |
| `theme` | The bigger idea the story is about, in a few words (not shown on the site) |
| `stocks` | `yes` if the story mentions share prices or the stock market at all, otherwise `no` (not shown on the site) |
| `image` | A Wikimedia Commons file name, e.g. `Adobe HQ.jpg` (required for every new story) |
| `image_size` | Original size, e.g. `3072x2154` |
| `image_alt`, `caption`, `credit` | Alt text, caption, photographer |
| `license` | `CC0`, `Public domain`, `CC BY` or `CC BY-SA` with its version (2.0, 2.5, 3.0 or 4.0), e.g. `CC BY-SA 4.0` |
| `animation` | For an animated story, the name of its files in `assets/animations/` |
| `sources` | The addresses of the sources the story used, separated by spaces (not shown on the site) |
| `animation_photos` | Other photos used in the animation: `File name.jpg \| Author \| CC BY 2.0 ;; Next file.jpg \| Author \| CC0` |

Body: short paragraphs, `- lists`, `**bold**`, `*italic*` and `[links](https://…)`. `build.py` also still understands `## Headings` and two blocks that stories no longer use:

```
::: figures
$35.4bn | Revenue in the quarter, up 97%
:::

::: sources
- [Title](https://…), Publisher
:::
```

The week-ahead diary on the front page is `content/diary.json`; past dates hide themselves.

The FTSE 100 and S&P 500 moves under the header come from `content/markets.json`: `change` is the % change from the previous close, `places` how many decimals the source gave (1 or 2), `date` the trading day, and `time` the London time the figure was true, or `close`. A scheduled task updates it three times each weekday, at about 13:00, 18:00 and 22:00 London time (each run starts seven minutes before), from published market reports. Never take the figures from Google Finance, Yahoo Finance or another quote page: their terms don't allow it.

## Files

- `content/` stories, page bodies (`content/pages/*.html`) and the diary
- `assets/` stylesheet, script, `config.js`, fonts (Sora, Source Serif 4), icons and animated pictures
- `build.py` writes `index.html`, `news/`, the Newsletter and Legal pages, `feed.xml`, `sitemap.xml`, `news-sitemap.xml`, `robots.txt` and the IndexNow key file
- `tools/` how animated pictures are made, and `announce.py`, which tells search engines about new stories

News photos are hot-linked from Wikimedia Commons (animated pictures are made from them and kept in `assets/animations/`); their credits sit in each article's sources and on the Legal page.
