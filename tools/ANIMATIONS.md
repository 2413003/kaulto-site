# Animated story pictures

Galen's rule (20 December 2026): around one Kaulto story in ten carries an animated picture, made automatically, and it must look like the animated pictures on ft.com and bloomberg.com.

## When

Count the stories in `content/news/`, newest first, until you reach one with an `animation` line.

- Fewer than 7 without one: use an ordinary photo.
- 7 or 8: animate if the story has a strong idea for it.
- 9 or more: one is due. Animate this story, or the next one with an idea that works.

## What the FT and Bloomberg do

Seen on 20 December 2026 on Bloomberg's front, Businessweek, Weekend and Big Take pages, where roughly one picture in twelve moved, and in animations the FT has commissioned, on the artists' own sites.

| Pattern | Example | How it moves |
|---|---|---|
| One action | Bloomberg on Britain's tobacco ban: two giant fingers pinch out a lighter's flame | Everything else is frozen. The action lands, holds and resets, about every 3.6 seconds |
| Product in mid-air | Businessweek on PepsiCo's troubles: a can turns over against a blue sky while snacks fall past it | Steady speed, no visible join, under 6 seconds. Far pieces are small and sharp, near ones large and blurred |
| Hard cuts | Bloomberg's places to visit in 2027 | Full-frame photos, each held for just over a second. No fades |
| Swap in place | Bloomberg on AI shopping bots | The layout stays put while the objects in it change, on hard cuts |
| Living photo | Raindrops on a taxi window (New Yorker), a flashing sign on an empty street (New York Times) | A still photo in which one small thing moves |

What they share:

1. **The movement is the story's idea**, not decoration. Before making anything, finish this sentence: "In this picture ___ does ___, because the story says ___." If it can't be finished, the story isn't right for an animation.
2. **One or two things move.** The rest is completely still.
3. **Real objects, photographed.** One large subject, cut out cleanly, on a sheet of coloured paper or a real sky, with a real shadow. The FT's are often handmade objects on one coloured backdrop.
4. **Short, silent and endless.** Two and a half to six seconds, joining without a jump, opening on the moment that tells the story.
5. **Dry wit, no gimmicks.**

Never: words, numbers, charts or logos added to the picture; zooming or panning across a photo; fades, bounces, glows, sparks, glitches or confetti; drawn characters; anything that looks computer-generated.

## Keep it honest

- Never animate or alter a person, face or body.
- Never show an event that didn't happen: no invented crash, fire, spill, protest or closure, and no real place made to look damaged.
- Never change the words on a pack, sign or document.
- The site labels the picture "Photo illustration: Kaulto". Leave that in place.

## Make it

1. Write the sentence in point 1, then pick the pattern that says it best. Don't use the same pattern or background colour as the last animated story.
2. Find photos on Wikimedia Commons, under the same licences as every Kaulto photo. CC0, public domain and CC BY are best; product shots on a plain white background cut out best. The main photo must also work as an ordinary lead photo, because it goes in the `image` fields as usual.
3. Write a short script outside the repository that uses `tools/animate.py`:

| Recipe | Pattern | Good for |
|---|---|---|
| `split(name, sprite, back)` | One action | Break-ups, spin-offs, carve-ups, a divided market |
| `act(name, back, parts)` | One action | One thing pushing, lifting, blocking, replacing or leaving another |
| `tumble(name, hero, back, bits)` | Product in mid-air | A company in trouble, prices or demand falling, a product everywhere at once |
| `cuts(name, photos)` | Hard cuts | A shift across several companies or places |
| `swap(name, sprites, back)` | Swap in place | Rivals, choice, one product replacing another |
| `flow(name, photo, area, drift)` | Living photo | Energy, shipping, factories, weather: smoke, steam, water or cloud |

   `fetch()` downloads a photo (Commons is slow with shared addresses; let it retry), `cutout()` cuts an object out, `mono()` turns one black and white so that pieces from different photos match, and `render()` films anything else you can draw with `put()`. Keep what matters in the middle 1,060 pixels of the 1,280: cards crop the sides. Strong paper colours that have worked: `#d9a02b`, `#c8452f`, `#2f6f73`, `#30456e`, `#d98a8f`. Don't use the FT's salmon pink.

## Check it

- Look at every cut-out before using it: `look(one, two)` saves them on a coloured background. If part of the object is missing, or old background shows round it, crop in with `box` or use another photo.
- Look at the contact sheet, then at two or three frames at full size (`ffmpeg -ss 1 -i NAME.mp4 -frames:v 1 frame.png`).
- The printed check must not say TOO BIG or THE LOOP JUMPS.
- Ask whether a Businessweek art director would run it. If not, try once more with a different idea or photo. If it still falls short, publish the story with its ordinary photo and leave the `animation` line out; the next story is then due. Never hold a story back for its animation.

## Publish it

Fill in the photo fields as for any story, then add:

```
animation: NAME
animation_photos: Second photo.jpg | Author | CC BY 2.0 ;; Third photo.jpg | Author | CC0
```

`animation_photos` lists any photos used besides the one in `image`; leave it out if there are none. Write `image_alt` to describe the animated picture. The build adds the label, the credits and the share-alike line that CC BY-SA photos need, and stops if a file is missing. Taking the `animation` line out turns the story back into one with an ordinary photo.

On the site the loop plays silently on the front page, section pages and article. The small pictures beside headlines stay still, and so does everything for readers whose device asks for less motion.
