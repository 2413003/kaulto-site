# kaulto.com

Kaulto's website: market and company news on the front page, plus The Kaulto Brief (free newsletter), Kaulto Research (£8/month), Kaulto Private (invite only) and the Kaulto Fund (apply).

Plain HTML, CSS and JavaScript, built by `build.py` (Python standard library only). The built pages are committed, so GitHub Pages serves the repo as it is.

## Go live

1. **Forms.** Paste `firebase/leads.rules` into the Firestore rules of the `kaulto-investor-dashboard` Firebase project and publish. Every form (newsletter, Research waitlist, Private invitations, Fund applications) then saves to the `leads` collection, with a `type` field saying which. If the project's API key is restricted to certain websites, add `kaulto.com`.
2. **Research checkout.** Create a £8/month Stripe Payment Link and paste it into `researchCheckout` in `assets/config.js`. Until then the Research page shows a waitlist form. Check whether charging for research needs FCA authorisation before you add the link.
3. **Contact email.** Add it to `email` in `assets/config.js` (shown in the footer and on the Important information page).
4. **Hosting.** Settings → Pages → Deploy from a branch → `main`, `/ (root)`. Set the custom domain to `kaulto.com` and point the domain's DNS at GitHub Pages ([GitHub's guide](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)). This replaces the Carrd site.

Settings in `assets/config.js` take effect when committed; no rebuild needed.

## Add a story

1. Copy a file in `content/news/` to `content/news/YYYY-MM-DD-short-slug.md` and edit it.
2. Run `python3 build.py`.
3. Commit everything.

The newest story leads the front page; add `lead: true` to pin a different one.

Front matter:

| Field | Example |
|---|---|
| `title` | Fed lifts rates to 4–4.25% and signals… |
| `standfirst` | One or two sentences under the headline |
| `section` | `markets`, `companies` or `economy` |
| `date` | `2026-12-12T20:00:00+00:00` |
| `image` | A Wikimedia Commons file name, e.g. `Adobe HQ.jpg` (optional) |
| `image_size` | Original size, e.g. `3072x2154` |
| `image_alt`, `caption`, `credit` | Alt text, caption, photographer |
| `license` | `CC BY 2.0`, `CC BY-SA 3.0`, `CC BY-SA 4.0` or `Public domain` |

Body: paragraphs, `## Headings`, `- lists`, `**bold**`, `*italic*`, `[links](https://…)`, plus two blocks:

```
::: figures
$35.4bn | Revenue in the quarter, up 97%
:::

::: sources
- [Title](https://…), Publisher
:::
```

The week-ahead diary on the front page is `content/diary.json`; past dates hide themselves.

The FTSE 100 and S&P 500 moves under the header come from `content/markets.json` (% change at the last close, with its date). A scheduled task updates it every weekday evening after the US close.

## Files

- `content/` stories, page bodies (`content/pages/*.html`) and the diary
- `assets/` stylesheet, script, `config.js`, fonts (Sora, Source Serif 4) and icons
- `build.py` writes `index.html`, `news/`, the product pages, `feed.xml`, `sitemap.xml` and `robots.txt`
- `firebase/leads.rules` the Firestore rule for the forms

News photos are hot-linked from Wikimedia Commons; their credits sit in each article's sources and on the Important information page.
