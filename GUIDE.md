# Technical guide

How Immersive Translate 1.18.1 uses its rules, how the feed is made, and what to do when something isn't translated. To install the feed, see [README.md](README.md#5-how-to-use-it).

- [1. How 1.18.1 builds its config](#1-how-1181-builds-its-config)
- [2. The X (Twitter) rule](#2-the-x-twitter-rule)
- [3. The feed file](#3-the-feed-file)
- [4. imt_rules.py](#4-imt_rulespy)
- [5. Pasting rules instead (older way)](#5-pasting-rules-instead-older-way)
- [6. Bilingual subtitles on X videos](#6-bilingual-subtitles-on-x-videos)
- [7. When some text still isn't translated](#7-when-some-text-still-isnt-translated)
- [8. How 1.18.1 reacts when a page changes](#8-how-1181-reacts-when-a-page-changes)
- [9. Errors shown at chrome://extensions](#9-errors-shown-at-chromeextensions)
- [10. What was checked, and known limits](#10-what-was-checked-and-known-limits)

Function names such as `pC` are the shortened names in the 1.18.1 build. Other builds use different names.

---

## 1. How 1.18.1 builds its config

The config for a page is put together in layers:

1. **Built-in config**, frozen into the code. It holds one `generalRule` (used everywhere) and the site rules: 698 in Chrome, 481 in Firefox. X's rule has `id: "twitter"`.
2. **Downloaded config.** About once an hour, when you open a page, 1.18.1 downloads `default_config.json` and saves it in local storage as `buildinConfig`. It does so only if the file's `minVersion` is 1.18.1 or lower **and** its `buildinConfigUpdatedAt` is newer than the current one. When the config is loaded, the newer of layers 1 and 2 is used **as a whole**. They are not mixed.
3. **Your own config.** Entries under **Edit User Rules** go in front of the list. An entry with the same `id` as an existing rule is merged with it first.
4. **The page.** 1.18.1 takes the first rule whose `matches` fits the address and whose `excludeMatches` doesn't. Then it walks through the page using that rule.

The settings that matter most for text are below. The [official documentation](https://immersivetranslate.com/en/docs/advanced/#rules--matching) describes more of them, but for the current version, so some may do nothing in 1.18.1.

| Setting | What it does |
| :--- | :--- |
| `selectors` | Elements to translate |
| `excludeSelectors`, `additionalExcludeSelectors` | Elements never to translate |
| `additionalStayOriginalSelectors` | Kept as they are inside a translation, such as links |
| `extraInlineSelectors`, `extraBlockSelectors` | How text is split into paragraphs |
| `likePreSelectors` | Keep line breaks |
| `mutationExcludeSelectors` | Page changes to ignore ([section 8](#8-how-1181-reacts-when-a-page-changes)) |
| `injectedCss`, `globalStyles` | CSS added to the page |

A setting's name can have an ending that changes how it is applied:

| Written as | Effect |
| :--- | :--- |
| `selectors` | **Replaces** the inherited list. Lists whose name starts with `additional` are added to it instead. |
| `selectors.add` | Adds to the inherited list |
| `selectors.remove` | Takes items out of it |
| `selectors.add_v.[1.17.3]` | Same as `.add`, but only in version 1.17.3 or newer |
| `rich.…` | Used only when "rich text" translation is on |

### The merge bug

When a user rule has the same `id` as a rule in the config, 1.18.1 merges them in the function `pC`. It applies each step of the *existing* rule to `generalRule` instead of to the result of the step before:

```js
getMergedValue: a => e[a],            // reads generalRule every time (the bug)
onMergedResult: (a, i) => r[a] = i    // so each step overwrites the one before
```

If the existing rule changes one setting in several steps, only the last step survives. Without a user rule for that site, a different function does the merge, and it works correctly.

Effect of the pasted `top-sites-rules.json` on the Chrome build:

| Rule | What is lost |
| :--- | :--- |
| `twitter` (X) | Subtitle `type`, so video subtitles never start |
| `netflix`, `youtubeMobile` | Subtitle `type` and several other subtitle settings |
| `youtube` (desktop) | 7 entries of the "never translate" list |

---

## 2. The X (Twitter) rule

**Why 1.18.1 stopped working on X.** Its rule only knows X's old page structure: `data-testid` attributes and generated class names such as `css-175oi2r r-…`. The new layout doesn't match, so nothing is translated. The 1.36.5 rule (built on 2026-12-15) adds selectors for the new layout:

| Part of the page | New selector (shortened) |
| :--- | :--- |
| Posts | `[data-navigation-stop] > article … div[dir='auto'].text-body.text-primary.whitespace-pre-wrap` |
| Quoted posts | `[data-slot='embedded-tweet-frame'] …` |
| Body text | `.font-chirp.text-body.font-normal` |
| X articles | `article h1`, `article .x-article-body` |
| Hover cards | `[data-base-ui-portal] … .line-clamp-3` |
| New video player | `button[data-testid="captions"]`, `button[aria-label="Video Settings"]`, `[class~='group/controls']` |

Also different from the old rule: only text on the screen is translated, not text further down (`visibleObserverScreens`). This saves requests to your translation service, but text appears a moment later when you scroll.

### Fixes added by this project

These are in the feed and in both pasted files, but not in the official 1.36.5 rule. In `imt_rules.py` they are in `RULE_PATCHES` and `RULE_ADDITIONS`.

**Photo viewer.** The official rule lists `[role=dialog]` as text to translate. When you open a picture, X shows the post and replies in such a dialog, so names, "Views", "Reply" and "Discover more" were all translated. The fix removes `[role=dialog]`. Post text in the viewer is still translated, because other selectors find it. Other X pop-ups are no longer translated as a whole.

**"Show more" button.** X's new "Show more" is a plain `<button>` without a `data-testid`, so the engine translated it as its own paragraph. The fix excludes `button[class~='text-brand'][class~='hover:underline']`.

**Two translations after "Show more".** Clicking it makes X do two things at once: remove the button from the post, and replace the text inside. 1.18.1 plans a clean re-translation for the first change. Then the second change cancels that plan, so the old, shortened translation is never deleted. The fix ignores changes *inside* the post text (`mutationExcludeSelectors`), so only the clean re-translation runs. In translation-only mode the shortened translation still stays, because 1.18.1 skips the clean re-translation there.

---

## 3. The feed file

A feed is a **complete** 1.18.1 config, not only a list of rules, because the downloaded file replaces the built-in config as a whole. It contains:

1. The updated rules (79 for Chrome, 88 for Firefox), first in the list.
2. All original rules of that build after them. An original rule that also has an updated version is renamed to `<id>@1.18.1`, for example `twitter@1.18.1`. It still applies to pages the updated rule doesn't cover.
3. The rest of the original config, unchanged, including `minVersion` (`0.6.2`), which is why 1.18.1 accepts it.
4. A new date in `buildinConfigUpdatedAt`.

**Chrome and Firefox feeds are different** because the two builds of 1.18.1 are. 467 rule ids exist in both, 231 only in Chrome and 14 only in Firefox. The Firefox feed has 9 more updated rules because Chrome's 1.18.1 already had those: `aliexpress`, `bbc`, `character.ai`, `espn`, `msn`, `otherOldReddit`, `swaycloud`, `twitch` and `ya.ru`.

**Your own rules** can still go into Edit User Rules, on top of the feed. Use `.add` and `.remove` so you change only what you need. The merge bug doesn't affect them, with two exceptions: `medium` and `tiktok` need both an `.add` and a `.remove` step for `additionalExcludeSelectors`, so a user rule with one of those ids loses one of the two steps.

**Update timing.** GitHub can serve the previous version of a file for up to 5 minutes. After that, 1.18.1 picks it up within about an hour, or right away if you open a page with `?imt_refresh_rule=1` at the end of its address.

---

## 4. imt_rules.py

One Python file that uses only the standard library. It reads:

- **your unpacked 1.18.1 folder**: the built-in rules, the version number, and every name used in the JS code;
- **a newer `immersive-translate.user.js`**: by default from the latest official release on GitHub.

It only parses both as text. It doesn't run anything from them.

Make a feed:

```bash
python3 imt_rules.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --feed default_config.json
```

See what would change, per rule and per website, without writing a file:

```bash
python3 imt_rules.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --list
```

| Option | Meaning |
| :--- | :--- |
| `--feed FILE` | Write a complete feed. Without it, the script writes rules for pasting ([section 5](#5-pasting-rules-instead-older-way)). |
| `--add DOMAIN` | Also include this website and its subdomains. Can be repeated. |
| `--skip DOMAIN` | Leave this website out, so it keeps its 1.18.1 rule. Can be repeated. |
| `--sites-file FILE` | Use your own list of websites: one domain per line, `#` starts a comment |
| `--show-sites` | Print the list of websites and stop |
| `--manga` | Also include rules for comic readers on the listed websites |
| `--list` | Only show what would be written |
| `--userscript FILE_OR_URL` | Use this newer script instead of the latest release |
| `--keep FILE` | Pasting only: your own rules, placed first in the output |
| `-o FILE` | Pasting only: name of the output file |
| `-q` | Don't list the settings that were left out |

If the download fails, for example with a certificate error, download the file yourself and pass it with `--userscript`:

```bash
curl -L -o immersive-translate.user.js https://github.com/immersive-translate/immersive-translate/releases/latest/download/immersive-translate.user.js
```

### What it does with each rule

1. **Picks rules** that are new or changed and cover a listed website. The list (`TOP_SITES` and `AI_SITES` in the script) has 114 domains.
2. **Limits shared rules.** Some official rules cover many websites at once. The updated copy only applies to the listed ones. All others keep the original 1.18.1 rule.
3. **Removes settings** whose name appears nowhere in 1.18.1's code, and those marked for a newer version, such as `.add_v.[1.24.5]`.
4. **Applies this project's fixes** ([section 2](#fixes-added-by-this-project)).
5. **Keeps the order.** The first matching rule wins, so an unchanged rule sometimes has to move to the front together with a changed one. For example, `oldReddit` must stay ahead of `reddit`. The report calls these `order guard`.
6. **Combines several steps** for one setting into one, so the merge bug has nothing to drop.
7. **Checks the result** with its own copy of 1.18.1's merge logic. If a check fails, no feed is written.

Always left out: Immersive Translate's own websites (`immersivetranslate.com`, `infread.com`), because their new rules are made for the new extension.

---

## 5. Pasting rules instead (older way)

This works without changing the extension, but the [merge bug](#the-merge-bug) breaks video subtitles on X, Netflix and mobile YouTube, and you have to paste again for every update.

| File | Covers |
| :--- | :--- |
| `top-sites-rules.json` | The same 79 rules as the Chrome feed |
| `x-user-rule-with-video.json` | Only X |

1. Open `chrome-extension://bpoadfkcbjbfhfodiogcnhhhpibjhbnh/options.html#developer` and expand **Edit User Rules**.
2. Paste the whole content of **one** of the files. The box holds one JSON array, so if you have rules of your own, add them as more elements of the same array.
3. Click outside the box to save. A message starting with `Invalid JSON` means nothing was saved.
4. Reload your open pages.

To check, expand the final config on the same page and search for `data-navigation-stop`. To undo, click **Reset** under Edit User Rules.

To make a new file for pasting, run `imt_rules.py` without `--feed`. It writes `rules-<date>_<time>.json` to the current folder.

---

## 6. Bilingual subtitles on X videos

1.18.1 doesn't download X's caption files. It reads the captions from the browser's own video player while they are shown, and draws the translation on top. For this it needs the feed, or the original built-in X rule, without a pasted `twitter` rule from section 5.

**Turn it on:**

1. Open an X post with a video.
2. Click the Immersive Translate icon in the toolbar and turn on **Auto-enable bilingual captions**. The YouTube switch has no effect on X.
3. Reload the page, turn on CC in X's player and play the video.

**If it still doesn't work**, open the Console on that page (`⌥⌘J` in Chrome, `⌥⌘K` in Firefox) and paste this. It only reads the page:

```js
document.querySelectorAll('video').forEach((v, i) => {
  const box = ":is([data-testid='videoComponent'], div.relative.isolate:has(> video):has(button[class~='lg:hidden']):has(button[class~='max-lg:hidden']):not([data-testid='videoComponent'] *))";
  console.log('video', i, '| player found:', !!v.closest(box),
    [...v.textTracks].map(t => ({kind: t.kind, label: t.label, language: t.language, mode: t.mode, cues: t.cues ? t.cues.length : null})));
});
```

| Result | Meaning |
| :--- | :--- |
| `player found: false` | X changed its player. The selector in the rule needs an update. |
| Empty list `[]` | X draws these captions itself, so the engine can't read them. |
| `kind: "captions"` | 1.18.1 skips this kind on purpose. A rule can't change that. |
| `cues: null` or `0` | CC is off, or no captions have loaded yet. Play a few seconds and try again. |
| `language: ""` | 1.18.1 needs the language label and may fail without it. 1.36.5 detects the language from the text. A rule can't change that. |

---

## 7. When some text still isn't translated

Websites keep changing, so a rule can get old again.

1. Check whether a newer official release fixes it: run `imt_rules.py` with `--list` and look for the website. If its rule changed, make a new feed.
2. If not, find the selector yourself. Right-click the text and choose **Inspect**. Look for the closest stable name, such as `data-testid="…"`, `dir="auto"` or a readable class. Avoid generated names such as `r-1a2b3c`.
3. Add it under **Edit User Rules**, for example:

   ```json
   [
     {
       "id": "twitter",
       "selectors.add": ["[data-testid='example']"]
     }
   ]
   ```

   To stop something from being translated, use `additionalExcludeSelectors.add`.

The [official documentation](https://immersivetranslate.com/en/docs/advanced/#rules--matching) explains the settings and how to write `matches`. Use a rule's exact `id` from the feed. Only do this together with the feed. Without it, the merge bug applies.

All "never translate" selectors are checked together in one call, so **one invalid selector turns all of them off**. Class names with special characters are a common cause: write `[class~='hover:underline']`, not `.hover:underline`.

---

## 8. How 1.18.1 reacts when a page changes

Useful when a translation goes wrong only *after* a click or when part of the page reloads.

| Change on the page | What 1.18.1 does |
| :--- | :--- |
| Something is added to or removed from an element that holds translated text | **Clean re-translation**: waits a moment (1 second on X), deletes the old translations inside and translates it again. Skipped in translation-only mode. |
| Text is edited in place, up to 5 levels below such an element | The same clean re-translation |
| Something changes inside an *inline* element (`span`, `a` …) that was already handled | **Rebuild** of the surrounding block. Old translations are **not** deleted. |
| The changed element matches `mutationExcludeSelectors` | Nothing |

The clean re-translation and the rebuild **share one timer per element**, so the later one cancels the earlier one. That is how X's "Show more" ended up with two translations. If you see the same problem on another website, exclude the inner changes with `mutationExcludeSelectors.add`.

---

## 9. Errors shown at chrome://extensions

Chrome lists every error the extension logs, including ones it handles itself. These come from 1.18.1, not from the feed.

**`Error in event handler: Error: tab id not a valid number`**: 1.18.1 got a message from a page without a normal tab, such as a page Chrome was preloading. You can ignore it.

**`youtube translate subtitle error:`**: 1.18.1 first asks YouTube for its own translated subtitles, and YouTube often refuses. The extension then translates the original captions with your translation service, so subtitles still appear. Turning on **Pre-translation** in the subtitle options skips this request, but it translates the whole video in advance and may use more of your quota.

**"You have not yet enabled bilingual subtitles"** when downloading subtitles: bilingual subtitles are off for this page. Check the switch in the options and the one in the video player.

---

## 10. What was checked, and known limits

**Checked:**

- Each updated rule gives the same result in 1.18.1 as the 1.36.5 rule, apart from the settings 1.18.1 can't use and this project's fixes.
- For Chrome, 3,733 test addresses were run through the real 1.18.1 engine. Each got the same rule from the feed as from the pasted file.
- The "Show more" fix was replayed with the real engine on a recorded X post. It gave one full translation in 21 of 21 runs.
- The Chrome setup was run from start to finish: patch, load, download and save the feed from GitHub.
- Installed by hand with the latest stable Chrome and Firefox (December 2026) on macOS and on Windows 10/11. Firefox used the Mozilla-signed 1.18.1 `.xpi` with `default_config.firefox.json`.
- **Not tested:** the patched `.xpi` for Firefox Developer Edition, Nightly and ESR.

**Known limits:**

- Not every website was tested live.
- **Rules that 1.36.5 removed stay active.** This affects `notion_so` (`www.notion.so`) and `Tencent-Manga` (`m.ac.qq.com`).
- **X direct messages** (`x.com/i/chat`) aren't covered by the updated X rule. They are still translated with the original 1.18.1 rule. To stop that, add the address to the websites that are never translated.
