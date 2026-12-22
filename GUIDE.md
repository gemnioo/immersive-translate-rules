# Immersive Translate 1.18.1 on X (x.com): how it works and how to fix it

Files in this folder:

| File | What it is |
| :--- | :--- |
| `top-sites-rules.json` | Paste into **Edit User Rules**. The 1.36.5 rules that changed since 1.18.1, only for the most visited sites and AI chat/docs sites, X included (section 5). |
| `x-user-rule-with-video.json` | X only: post, quoted post, article and hover card text, plus video subtitle button positions. Use it *instead of* `top-sites-rules.json` if you only want X changed. |
| `imt_rules.py` | The generator that made `top-sites-rules.json`. Rerun it after future releases (section 6). |
| `video-subtitle-addon.json` | Only the video part, for reference. |
| `show-more-probe.js` | Console snippet: clicks "Show more" on a translated post and records what X changes (section 9). |
| `debug/` | `simulate-pick.py` checks which rule each page gets with a rules file (section 6). The rest replays a recorded page change against the real engine in a test browser, to find and check rule fixes (section 9). |
| `twitter-rule-1.18.1-vs-1.36.5.diff` | The full diff of the built-in X rule between 1.18.1 and the current 1.36.5. |

---

## 1. How the engine decides what to translate on X

The Chrome zip's `content_script.js` and `immersive-translate.user.js` hold the same engine. Their built-in X rule is byte-identical: both were built 2025-06-12, version 1.18.1. For each page, the config is assembled in layers:

1. **Built-in defaults** (frozen into the build). These hold a `generalRule` plus 698 site rules. The X rule has `id: "twitter"`.
2. **Remote rule updates.** About once an hour, when you open a page, the extension downloads `https://config.immersivetranslate.com/default_config.json`. It stores the result as `buildinConfig` in *local storage*, but **only if the server's `minVersion` ≤ 1.18.1**. Otherwise it logs `local version is too old` and keeps the frozen 2025 rules.
3. **Your user config.** For each entry under **Edit User Rules** that has the same `id` as a built-in rule, the engine applies `generalRule`, then the built-in rule, then your rule. Your merged copy goes to the front of the list, so it wins the URL match. **Bug in this step:** see section 10.
4. **Per page.** The engine picks the first rule whose `matches` fits the URL and isn't hit by `excludeMatches`. It applies any `advanceMergeConfig` conditions (mobile, translation-only mode, …). Then it walks the DOM:
   - `selectors` – elements whose text is translated
   - `excludeSelectors` – never translated
   - `additionalStayOriginalSelectors` – kept as-is inside a translation (links)
   - `extraInlineSelectors` / `extraBlockSelectors` – how text is split into paragraphs
   - `likePreSelectors` – keep line breaks
   - `injectedCss`, `globalStyles` – CSS added to the page

Key suffixes in a rule (from the 1.18.1 merge function):

| Key form | Effect |
| :--- | :--- |
| `selectors` | **Replaces** the inherited list. Exception: arrays whose name starts with `additional…` are appended. |
| `selectors.add` | Union with the inherited list (objects are shallow-merged). |
| `selectors.remove` | Removes the listed items. |
| `selectors.add_v.[1.17.3]` | `.add`, but only if the extension version ≥ 1.17.3. |
| `rich.<key>…` | Applied only when "rich text" translation is active. |

**Why X broke.** The 1.18.1 rule only knows X's old React Native Web markup: `data-testid` attributes plus atomic classes like `css-175oi2r r-…`. The 1.36.5 rule (built 2026-12-15) adds selectors for X's newer markup:

- posts: `[data-navigation-stop] > article … div[dir=auto].text-body.text-primary.whitespace-pre-wrap`
- quoted posts: `[data-slot='embedded-tweet-frame']`
- body text: `.font-chirp.text-body`
- X articles: `article h1`, `.x-article-body`
- hover cards: `[data-base-ui-portal] … .line-clamp-3`
- a new video player: `button[data-testid=captions]`, `button[aria-label="Video Settings"]`, `[class~='group/controls']`

The new posts don't match any 1.18.1 selector, so nothing is translated.

`x-user-rule-with-video.json` carries those selectors back into 1.18.1. It uses only keys 1.18.1 actually reads. It leaves out what 1.18.1 ignores: `immediateVisibleOverlaySelectors`, `shareCardRule`, `restoreFloatBallOnRemoval`, `dismissOtherPlayerMenus`, and the newer `inputConfig` syntax.

**Photo viewer fix (both rule files).** Both the 1.18.1 and the 1.36.5 X rule list `[role=dialog]` as a translation target. Open a picture in a post and X shows it in a `role=dialog` with the post and replies beside it. That makes the whole side panel one block to translate: display names (e.g. "Lex Parsimoniae" → "奥卡姆剃刀"), "Show translation", "Views", "Reply", "Discover more". The X rule in both files therefore has `"selectors.remove": ["[role=dialog]"]`. Post text inside the viewer is still translated through the post selectors (`[data-testid=tweetText]`, `[data-navigation-stop] > article …`), and hover cards keep their own `[data-testid='HoverCard'] [role='dialog'] …` selector. Other X pop-ups (compose, prompts) are no longer translated as a whole; add a narrow selector to `selectors.add` if you need text from one.

**"Show more" fix (both rule files).** X's newer markup draws "Show more" (and the matching "Show less" / "Show translation" links) as `<button class="max-w-full text-[length:inherit] font-normal text-brand hover:underline">` with no `data-testid`. The 1.18.1 `generalRule` stopped excluding `BUTTON` in 1.4.9 (`"excludeTags.remove_v.[1.4.9]": ["BUTTON"]`) and treats it as a block, so the button became a paragraph of its own and got "显示更多" under it. Upstream (1.36.5 included) only excludes the old `[data-testid=tweet-text-show-more-link]`. Both files now exclude `button[class~='text-brand'][class~='hover:underline']`: in `additionalExcludeSelectors.add`. That key, unlike `excludeSelectors`, still applies when the engine translates the whole page (`translationArea: "body"`). It is an attribute selector on purpose. The engine joins every exclusion into one `element.matches()` call, so one invalid selector (an unescaped `.hover:underline`) would switch off *all* of X's exclusions.

**"Show more" duplicate-translation fix (both rule files).** On an already translated post, clicking "Show more" left the old, truncated translation in place and added the full one, so the post showed two translations. A recording of a real click (with `show-more-probe.js`) shows X doing two things in one batch:

1. It removes the button (and a `" "`) from the post text `div[dir=auto].text-body.whitespace-pre-wrap`. The engine has marked that div (`recordLength`), so it schedules a clean re-translate: delete every translation inside it, then translate it whole.
2. It replaces the `span.max-w-full` inside `span#…-text`. That span is inline, so the engine schedules a rebuild of the same div instead. It shares the div's timer, cancels step 1 and never deletes the old translation.

Both files now add `"mutationExcludeSelectors.add": ["div[dir='auto'].text-body.text-primary.whitespace-pre-wrap *"]`, the same `<container> *` pattern built-in rules use for Zoom and Teams. Changes *inside* the post text are ignored, so step 1 runs alone. Checked with the 1.18.1 engine on the recorded HTML and the recorded change sequence (the method is in section 9): one full translation afterwards, in 21 of 21 runs. Posts added while scrolling are still translated. Limits: in translation-only mode the engine skips the clean re-translate by design, so there the truncated translation stays (no duplicate). And if X ever edits post text without touching the div itself, that change isn't re-translated.

---

## 2. Step by step at `chrome-extension://bpoadfkcbjbfhfodiogcnhhhpibjhbnh/options.html#developer`

### Step 0: check whether remote rule updates still reach 1.18.1 (read-only)
Open **Click to expand the local storage object** and press `Ctrl+F` for `buildinConfig`.
- **Missing, or its `buildinConfigUpdatedAt` is 2025:** the server refuses to update 1.18.1. You need the user rule, which is the expected case.
- **A recent date:** the server still updates 1.18.1. Search inside it for `data-navigation-stop`. If it's there, X may already work; reload X before adding anything.

Optional: opening any X page with `?imt_refresh_rule=1` added to the URL forces a rule re-sync.

### Step 1: Edit User Rules
1. Expand **Edit User Rules**.
2. Choose one file:
   - **`top-sites-rules.json`** (your sites): paste its whole content, *replacing* what is there. It already contains X, so don't keep a second `"id": "twitter"` entry.
   - **`x-user-rule-with-video.json`** (X only): if the box is empty, paste the whole file. If it already holds rules, the box takes one JSON array. Paste only the `{ "id": "twitter", … }` object as one more element of your existing array, separated by a comma.
3. Click outside the box. It saves when it loses focus, and you'll see a "saved" toast. An error toast `Invalid JSON …` means nothing was saved.
4. The rules use only `.add`/`.remove` deltas, so the 1.18.1 built-in X rule stays active. The only built-in X selector taken away is `[role=dialog]` (the photo viewer fix in section 1).

### Step 2: Edit Injected CSS (leave it empty for this fix)
This box writes `generalRule["injectedCss.add"]`, which applies to **every website**. The CSS X needs is already inside the user rule's `injectedCss.add`, which applies on X only. If you want a cosmetic tweak anyway, scope it to X's elements, e.g.:
```css
[data-testid="tweetText"] .immersive-translate-target-inner,
.text-body.whitespace-pre-wrap .immersive-translate-target-inner { opacity: .85; }
```

### Step 3: confirm the merge
Reload the options page and expand **Click to expand the final config**. With `Ctrl+F`, `data-navigation-stop` should now appear inside the `"id": "twitter"` rule under `rules`.

### Step 4: test on X
Reload x.com completely (close and reopen the tab), then translate the page. If some text still isn't translated:
1. Right-click it → **Inspect**, or press `Ctrl+Shift+C` on ChromeOS.
2. Find the closest stable attribute, such as `data-testid=…`, `dir="auto"`, or a readable class (not `r-xxxx`).
3. Add that selector to the rule's `"selectors.add"` list. If text gets translated that shouldn't be, add a selector to `"excludeSelectors.add"`.

### Rollback
Click **Reset** under *Edit User Rules*. That clears only `rules`; nothing else changes.

---

## 3. The other Developer-page entries
- **Edit Full User Config**: not touched, as you asked. None of the fix needs it.
- **Edit Custom AI Assistant**: the built-in `twitter` AI assistant is only a *prompt* for AI translation services. It doesn't control what gets translated on the page, so it isn't needed here.
- **Sync / local storage objects**: read-only views, useful for Step 0.

## 4. Limits
- The selectors in `x-user-rule-with-video.json` come from the official 1.36.5 rule (built 2026-12-15). All 37 distinct selectors and 16 CSS rules parse in Chromium. The merge was checked with a re-implementation of 1.18.1's merge logic: on X the result has 32 translate selectors (built-in 20), 22 excludes (14) and 15 CSS rules (10). The only built-in item removed is `[role=dialog]`.
- This was **not** tested on live x.com, which needs a logged-in browser. X changes its markup often, so Step 4 is how you keep the rule current.
- `x.com/i/chat*` is excluded from the *updated* X rule only. DMs then fall through to 1.18.1's own `twitter` rule further down the list, so they are still translated, with the old rule (checked with the real engine). To keep DMs untranslated, add `x.com/i/chat*` to the sites that are never translated in Options.

---

## 5. `top-sites-rules.json`: changed rules for the sites you use

Made with `imt_rules.py` (whitelist mode, the default) against 1.36.5 (built 2026-12-15). Paste the whole file into **Edit User Rules**, *replacing* what is there.

| | |
| :--- | :--- |
| Sites | 114 domains, subdomains included: the world's most visited sites after Similarweb's global ranking (late 2026), adult sites left out, plus AI chat and docs sites (ChatGPT/OpenAI, Claude/Anthropic, Gemini/AI Studio/ai.google.dev, Perplexity, DeepSeek, Grok, Hugging Face) and Bluesky. The list is `TOP_SITES` / `AI_SITES` near the top of `imt_rules.py`; `--show-sites` prints it. |
| Rules written | 79: 60 updated, 12 new, 7 order guards. Merge check 79 of 79 ok. |
| Size once saved | about 58 KB of the extension's 10 MB local storage. 1.18.1 stores user config in local storage (`fullLocalUserConfig`). |

What goes in:
- **Only changed rules for listed sites.** A rule is written when it is new or different in 1.36.5 *and* covers a listed site. Rules for every other site, and rules that didn't change, are not written. Those pages keep their 1.18.1 built-in rule.
- **Shared rules are narrowed.** Many upstream rules cover many sites at once (`NoTranslate` has 53 patterns, `autoHeight` 44). 1.18.1 builds its rule list as *your rules, then all built-in rules*, and keeps the built-in copy of a rule you change (`rules = [...user, ...builtIn]`). So each written rule gets `"matches"` set to only its patterns for listed sites: on those, your updated copy wins; on every other site the untouched 1.18.1 copy further down still applies. The table printed by the script says, per rule, how many patterns stayed on 1.18.1.
- **Order guards.** The engine uses the *first* rule whose `matches` fits the URL. When an unchanged rule must stay ahead of a written one for the same pages (for example `oldReddit` ahead of `reddit`, `googleMail` ahead of `otherGoogle`), it comes along as `{"id": …, "matches": […]}` with no settings, so the 1.36.5 order holds. 7 of the 79 are guards.
- **No content matching.** Written rules don't keep `selectorMatches` (rules that switch on when the page holds some element, such as a Discourse forum's meta tag). Otherwise a written rule could jump ahead on sites that aren't listed.
- **Manga readers left out.** Rules that translate text in comic pictures (`imageRule` type `manga`, e.g. `comic.naver.com`, `manga.bilibili.com`) are skipped even on listed domains. `--manga` keeps them.
- **Country variants.** Upstream patterns like `www.amazon.*` or `www.google.*` count for amazon.com and google.com and cover every country site of them, as in 1.36.5.

Checked:
- Every written rule with the two merge checks below, plus: the merged rule's `matches` are exactly the narrowed list and it has no `selectorMatches`.
- Which rule a page gets, with `debug/simulate-pick.py` (section 6): 1.18.1's URL matcher was ported from its code and run on 1,715 URLs built from every rule pattern. On the 211 URLs on listed sites, the page got the same rule and settings as 1.36.5, except `notion_so` below. On the 1,504 others it got exactly the stock 1.18.1 rule, except 8 made-up hosts (`amazon.co.com`, `affiliate.tiktokx.com` …) that upstream's own wildcards for Amazon, Google Scholar and TikTok catch.

Limits:
- **`notion_so` (www.notion.so).** 1.36.5 removed this rule; 1.18.1 still applies its own copy there, and a user rule can't switch a built-in rule off. The script lists such cases at the end of its report.
- **Sites with no change.** For many listed sites nothing changed or upstream has no site rule at all: Pinterest, Spotify, Amazon's country stores, Notion, Canva, docs.claude.com / docs.anthropic.com, ai.google.dev and others use the general rule in both versions. `--list` shows this per site.
- **The merge check is too optimistic** for some rules, X included. See section 10.
- Not tested on the live sites. Keep your current Edit User Rules text, so going back is one paste.

---

### How each rule is built

- **Target.** For every 1.36.5 rule, the target is that rule resolved on the 1.18.1 engine (its `generalRule` and its merge logic).
- **Dropped keys.** Keys the 1.18.1 code never reads are removed, as are keys gated to newer versions (`.add_v.[1.24.5]` and up). The generator prints the list.
- **Rule written.** Each entry is the smallest user rule that turns 1.18.1's built-in rule with the same `id` into that target. Changes are written as `.add`/`.remove` deltas, never as complete values. A complete value would replace the copy in your own `generalRule`, and with it your Options settings: an early version of these files switched off "Enable Bilingual" subtitles on YouTube and about 100 other rules that way.
- **Why 16 rules have no `"matches"`.** A written rule is merged onto the built-in rule with the same `id` and inherits everything it doesn't set, `matches` included. Where the built-in `matches` already equals the narrowed list (`netflix`: `www.netflix.com`, `chatOpenai`: `chat.openai.com`, `chatgpt.com` …), nothing needs writing. Two order guards, `oldReddit` and `instagramMessage`, are a bare `{"id": …}` for the same reason: all they do is move their built-in rule to the front. (A search for `"id":` finds 80 hits for 79 rules: the extra one is inside the `tiktok` rule's `advanceMergeConfig`, a mobile variant for 1.36 and up that 1.18.1 never applies.)
- **Checked.** Every rule was checked with a re-implementation of 1.18.1's merge logic. First, the result on a page must equal the 1.36.5 rule. Second, with a `generalRule` carrying typical user changes (subtitle switches, injected CSS, an image setting, own exclusions), every setting stock 1.18.1 respects on that site must still be respected. Then `debug/simulate-pick.py` checks which rule each page gets (section 6).
- **New rules.** 1.36.5 rules that 1.18.1 doesn't have are added as plain rules. Upstream misspells one id as `yotube-embed`; the script corrects it to `youtube-embed` (`ID_FIXES` near the top of `imt_rules.py`). Nothing refers to that id, so the rename is safe.
- **Local fixes.** `RULE_PATCHES` (next to `ID_FIXES`) takes items out of upstream rules before porting. It currently drops `[role=dialog]` from X's `selectors`, the photo viewer fix in section 1, so a regenerated file keeps it. `RULE_ADDITIONS` (right below it) appends items instead. It currently adds the two "Show more" fixes from section 1 to X.
- **Immersive Translate's own sites are always left out** (immersivetranslate.com, infread.com: PDF and ebook pages, dashboard, onboarding). Their 1.36.5 rules are written for the current web app and the newer extension, so those pages keep 1.18.1's rules.

**X entry vs. `x-user-rule-with-video.json`.** The X rule in `top-sites-rules.json` follows 1.36.5 exactly, apart from the photo viewer and "Show more" fixes:
- X's exclusions are *added* to the general exclusion list instead of replacing it. Timestamps (`time`) are no longer excluded.
- `visibleObserverScreens: [0,0,0,0]` means only what's on screen is translated, with no pre-translation two screens ahead. That saves API calls, but text appears a moment later as you scroll.
- The line-clamp fixes moved from `globalStyles` to `!important` CSS.
- Two Grok selectors were added.
- The live-audio subtitle selectors were updated.

If X looks worse, replace the `"id": "twitter"` object in `top-sites-rules.json` with the one in `x-user-rule-with-video.json`.

---

## 6. `imt_rules.py`: regenerate rules yourself after future releases

One Python file that uses only the standard library. It runs with macOS's own `python3` (3.8 or newer) and needs no `pip install`. `top-sites-rules.json` above was produced by it.

**What it reads:**
- **Your unpacked 1.18.1 folder:** the built-in rules, `generalRule`, the version from `manifest.json`, and every name used in the old engine's `.js` files. Any setting name that never appears there can't be read by 1.18.1, so it gets dropped.
- **A newer `immersive-translate.user.js`:** by default the latest GitHub release. You can also pass a local file, or another URL with `--userscript`.

Both are only parsed as text. Nothing in them is executed.

**Run it** (folder path as on your Mac; adjust if you move it):
```bash
cd ~/Downloads/immersive-translate-x
```
```bash
python3 imt_rules.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1
```
By default it **only tracks the sites on its whitelist** (section 5): rules that are new in the newer release or changed since 1.18.1, for those sites only. Nothing else is written unless you add a site with `--add`. It writes a new file named with the date and time, e.g. `rules-2026-12-21_20-24-15.json`, in **the folder you run it from**, and prints the full path. Earlier files are never overwritten, so you can keep the previous one to go back to. Add `--userscript ~/Downloads/immersive-translate.user.js` to use a file you downloaded yourself.

See what would change, per rule and per site, without writing anything:
```bash
python3 imt_rules.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --list
```
Add sites (subdomains are included):
```bash
python3 imt_rules.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --add arxiv.org --add nature.com
```

**Options:**

| Option | Meaning |
| :--- | :--- |
| `--add DOMAIN` | Add a site to the whitelist. Repeat it for several. Subdomains are included (`google.com` also covers `mail.google.com`). `--site` is the same option under its old name. |
| `--skip DOMAIN` | Take a site out. Repeat it for several. It keeps its 1.18.1 built-in rules. `immersivetranslate.com` and `infread.com` are always left out (section 5). |
| `--sites-file FILE` | Use your own list instead of the built-in one: one domain per line, `#` starts a comment. `--add` and `--skip` still apply. |
| `--show-sites` | Print the whitelist in use and exit. |
| `--manga` | Also write manga / comic reader rules for listed sites (left out by default). |
| `--list` | Print each rule with its result and sites, and for each listed site which rules change or why none does. Writes no file. |
| `--userscript PATH_OR_URL` | The newer script. If the download fails (for example a certificate error with a python.org Python), download it with `curl -L -o immersive-translate.user.js <url>` and pass the file. |
| `--keep FILE` | A JSON array of your own hand-written rules, put first in the output so they win. A rule there with an id the script generates is left out in favour of the generated one. |
| `-o FILE` | Output file name, if you want a fixed one. |
| `-q` | Don't list the dropped settings. |

To change the built-in list for good, edit `TOP_SITES` / `AI_SITES` near the top of `imt_rules.py`.

**Output:** a table of the written rules (`updated`, `new rule`, `order guard`) with their merge check and the sites each is written for, plus the settings left out. The file is the whole array to paste into **Edit User Rules**. It replaces what's there, so use `--keep` for anything of your own. If any merge check fails, it says `FAIL`, prints a warning and exits with code 2. Review those entries before pasting.

**Check a new file before pasting it** with `debug/simulate-pick.py`. Give it the same inputs and site options as `imt_rules.py`:
```bash
python3 debug/simulate-pick.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --userscript ~/Downloads/immersive-translate.user.js --rules rules-2026-12-21_20-24-15.json
```
It takes every URL pattern of the 1.18.1 rules and the newer rules (each entry of a rule's `"matches"`, such as `www.reddit.com`, `https://x.com/i/chat*` or `*.google.*`) and builds a few test URLs from each, about 1,700 in all. For each URL it works out which rule 1.18.1 would use with your file pasted, using 1.18.1's URL matcher ported from its code: your rules first, then its built-in list, first match wins. On listed sites that must be the newer version's rule, with the same settings. Everywhere else it must be stock 1.18.1's rule. It prints every difference, marked `expected` (a rule 1.36.5 dropped that 1.18.1 still applies, or an upstream wildcard such as `www.amazon.*` also matching an invented host like `www.amazon.co.com`) or `UNEXPECTED`, and exits with code 1 if there's anything unexpected. It takes a few seconds. To confirm it catches mistakes, the `oldReddit` guard was deleted from a copy of the file: it reported `www.reddit.com/.compact` getting `reddit` instead of `oldReddit`.

**When to run it:** when a site you use stops translating properly. If a newer release on GitHub has an updated rule for that site, rerun the script, paste the output, and reload the site. If even the newest release doesn't fix it, fall back to section 2, Step 4: find the selector yourself and add it to that site's rule.

---

## 7. Errors listed at `chrome://extensions/?errors=…`

Chrome lists every error the extension *logs* there, including ones it handles itself. Neither error below comes from the user rules.

**`Error in event handler: Error: tab id not a valid number` (background.js)**
- **What it is:** 1.18.1's background message router expects every message from a content script to carry a tab id. Chrome leaves the id out when the sender isn't an ordinary tab, for example a page Chrome is preloading in the background, or a frame outside a normal tab.
- **Effect:** the router throws for that one message and keeps working. Ignore it unless a feature visibly fails at the same moment.
- **Why the rules aren't involved:** they only affect how pages are translated, not message routing.

**`youtube translate subtitle error:` (content_script.js, `requestYoutubeTranslateSubtitle`)**
- **What it is:** for bilingual YouTube subtitles, 1.18.1 first asks YouTube for its own machine-translated track (the caption URL plus `&tlang=<your language>`). YouTube now often refuses these plain requests.
- **Effect:** the error is caught, the function returns nothing, and the extension falls back to translating the original captions with your translation service. Subtitles still appear, translated by your service instead of YouTube.
- **Optional:** with **Pre-translation** on (Options → Subtitles), 1.18.1 skips this request entirely. It then translates the whole subtitle file in advance, which may use more of your translation quota.

**"You have not yet enabled bilingual subtitles" when downloading subtitles.** This dialog appears when bilingual subtitles are off for the page. The global "Enable Bilingual" switch counts, and so does the per-page switch in the player button. Files made before the delta fix in section 5 ("Rule written") overrode the global switch on YouTube and about 100 other sites. With the regenerated files it works again.


---

## 8. Bilingual subtitles on X videos

**How 1.18.1 does it.** X's subtitle handler (type `twitter`) doesn't download caption files. It watches the `<video>` element's text tracks, and when a track's cues change (`cuechange`) it reads them and draws the translation into the player. The player is found with `multipleVideoContainerSelector`. Tracks of kind `captions` are skipped. The 1.36.5 engine works the same way, so this isn't a missing feature of the old engine.

**What turns it on.** On YouTube the **YouTube auto-enable bilingual subtitles** switch (`youtubeAutoEnableSubtitle`) counts. **It is ignored on every other site.** On X the handler needs either:
- the general **Auto-enable bilingual captions** switch (`autoEnableSubtitle`), or
- the per-video toggle from the extension's button in the player.

With the rules applied, `autoEnableSubtitle` is unset, so X videos stay untranslated until one of these is on.

**Steps**
1. Open any X post with a video.
2. Click the Immersive Translate icon in Chrome's toolbar and turn on **Auto-enable bilingual captions**. It saves to your settings, so it applies on every supported video site.
3. Reload the page, turn on CC in X's player, and play the video.

**If it still doesn't translate**, open DevTools on the X tab (`⌥⌘J` on a Mac), paste this into the Console and press Enter. It only reads the page:
```js
document.querySelectorAll('video').forEach((v, i) => {
  const box = ":is([data-testid='videoComponent'], div.relative.isolate:has(> video):has(button[class~='lg:hidden']):has(button[class~='max-lg:hidden']):not([data-testid='videoComponent'] *))";
  console.log('video', i, '| player found:', !!v.closest(box),
    [...v.textTracks].map(t => ({kind: t.kind, label: t.label, language: t.language, mode: t.mode, cues: t.cues ? t.cues.length : null})));
});
```

| Result | Meaning |
| :--- | :--- |
| `player found: false` | X changed its player markup again; the selector needs updating. |
| empty track list `[]` | X draws these captions itself, without browser text tracks. Neither engine can read them. |
| `kind: "captions"` | Both engines skip this kind on purpose. Not fixable through rules. |
| `cues: null` or `0` | CC isn't on, or the video hasn't loaded captions yet. Play it for a few seconds and run it again. |
| `language: ""` | 1.18.1 uses the track's language label. 1.36.5 detects the language from the text instead. An empty label can make 1.18.1's translation fail. That's an engine difference rules can't fix. |

---

## 9. Debugging how a site and the engine interact (the method behind the "Show more" fixes)

Use this when translation goes wrong only *after* you do something on the page: a click, an expand, a refresh of part of the page. A static rule check can't show those bugs. You need to see what the site changes and how the engine reacts. There are three stages:

1. **Record** in your own browser what the site changes (`show-more-probe.js`).
2. **Replay** that change against the real engine in a test browser (`debug/`), with tracing, until the test shows the same bug.
3. **Fix** the rule and rerun the replay until the bug is gone, several runs in a row. Then confirm on the live site.

### 9.1 Record (in Firefox or Chrome, on the live site)
1. Reload the site with translation on. Scroll to a post that has "Show more" and wait until its Chinese translation appears. Don't click "Show more".
2. Open the Console (⌥⌘K in Firefox, ⌥⌘J in Chrome) and paste `show-more-probe.js`. If Firefox asks, type `allow pasting` first. Press Enter.
3. Wait for `PROBE: copied N changes …`. Glance at the post: does it now show the bug (here: two translations)?
4. Run this in the Console to copy the full report (changes, plus the post's HTML before and after the click):
   ```js
   copy(__probeReport)
   ```
5. Paste it into a file, e.g. `report.json`. Do this soon, since X may refresh the timeline.

The probe only reads the page and the one click it makes. It records with a `MutationObserver`, the same mechanism the engine uses to notice page changes, so it sees exactly what the engine sees. For another kind of click, change how the probe finds its button (the `shown` list) and what counts as "translated".

**Reading the report.** `before` is the HTML just before the click. Search it for `immersive-translate-target-wrapper` to see *where* the engine put the existing translation, and which element carries `data-immersive-translate-paragraph`. `log` lists every change, in order, each with:
- `target`: the element whose children changed. This decides how the engine reacts (9.3).
- `added` / `removed`: what changed. Entries with `"imt": true` are the engine's own translations.

**Alternative: let Claude record, with Claude in Chrome.** If you work with Claude in a session on your Mac (the Claude desktop app or Claude Code there) and the Claude in Chrome extension is connected, Claude can do 9.1 itself, in a new tab of your real Chrome, signed in as you:
- Claude opens x.com and waits for a translated post with "Show more". It runs `show-more-probe.js` with its JavaScript tool and reads `__probeReport` straight back, with no copying and pasting. (`copy()` exists only in the DevTools Console; the probe already falls back to keeping the report in `__probeReport`.)
- It can read the page's console output, filtered to `Immersive Translate` messages, and take screenshots to see the duplicate itself.
- After you've pasted a new rule, it can reload x.com and check the fix live.

Limits:
- **Chrome only.** The extension doesn't exist for Firefox. The 1.18.1 engine is the same in both browsers, but a bug that shows only in Firefox has to be recorded by you.
- **You still paste the rules.** Chrome doesn't let an extension act on another extension's pages (`chrome-extension://…`), so Edit User Rules stays manual.
- **No view of the engine's decisions.** Immersive Translate's code runs separately from the page, so console scripts can't hook into it. The trace in 9.3 still needs the replay in 9.2.
- **Privacy.** Claude sees your signed-in X timeline in that tab. Chrome asks you to allow each site (here x.com) before Claude can act on it.
- **Not in a cloud session.** A Claude Code session running in the cloud (like the one that wrote this guide) has no Chrome tools. There, use 9.1 by hand and send Claude the report.

### 9.2 Replay (on your Mac)
One-time setup in this folder (needs Node.js 18 or newer):
```bash
cd ~/Downloads/immersive-translate-x/debug
```
```bash
npm install playwright
```
```bash
npx playwright install chromium firefox
```
```bash
curl -L -o immersive-translate.user.js https://github.com/immersive-translate/immersive-translate/releases/download/v1.18.1/immersive-translate.user.js
```
That's the **userscript build of 1.18.1**. It contains the same engine and built-in rules as the 1.18.1 extension you installed (its SHA-256 starts with `6efc17c486234`). As a single script it runs in any page.

Turn the report into a test page:
```bash
python3 report-to-page.py ~/Downloads/report.json post.html
```
Then replay:
```bash
node replay.js --engine immersive-translate.user.js --rules ../top-sites-rules.json --page post.html --action actions/show-more.js --trace
```
What `replay.js` does:
- Serves `post.html` at `https://x.com/home` (inside the test browser only), so the X rule matches.
- Loads the engine with `gm-shim.js`, a stand-in for Tampermonkey's `GM_*` functions, and your rules file.
- Translates with the engine's built-in **mock** service. Every translation is the source text prefixed with `模拟：`. No network, no API key, same result every run.
- Waits for the first translation, runs the action (`actions/show-more.js` performs the recorded changes in X's order), waits again, and lists every translation in the post: which element it sits in, its length, and how it starts and ends.

Options: `--runs 10` repeats the replay and counts the outcomes, which matters because the engine works with timers. `--browser firefox` uses Playwright's Firefox (not tried yet; everything above was tested in Chromium). `--wait 8000` gives a slow machine more time. `--watch <selector>` reports on another element than the post text.

**Before trusting a replay, check that its first translation sits where `before` says it was on the live page.** In this case it didn't at first: without X's CSS, the engine placed it inside the inner `<span>`, and the bug didn't happen. X styles the post text `white-space: pre-wrap`, which makes the `" "` before the button count as text, so the engine anchors the translation in the outer `div`. `report-to-page.py` therefore adds the few X CSS rules that matter. If your first translation lands somewhere else than on the live page, look for a similar CSS rule and add it to `X_CSS`.

### 9.3 Reading the trace: how 1.18.1 reacts to page changes
`--trace` logs every page change the engine sees, plus which of three paths it takes. These rules come from the engine's `MutationObserver` (1.18.1):

| Page change | Engine reaction | Trace line |
| :--- | :--- | :--- |
| children of an element that holds translated paragraphs (it has a `recordLength`) | **clean re-translate**: after `mutationConfig.consumeTimeout` (X: 1000 ms), delete every translation inside, then translate it whole. Skipped in translation-only mode. | `hT … scheduled`, later `a4 old translations deleted` |
| text edited in place (`characterData`) up to 5 levels below such an element | the same clean re-translate | `hT …` |
| children of an *inline* element (`span`, `a` …) that is already marked as processed | **rebuild** of the nearest block ancestor after `buildTimeout`. Old translations are **not** deleted. | `fT … scheduled` |
| target matches `mutationExcludeSelectors` | ignored | (no path) |
| added nodes that are the engine's own translations | ignored | (no path) |

The trap this bug fell into: the clean re-translate and the rebuild **share one timer per element**. Whichever is scheduled last cancels the other. In the old trace you see `hT` twice (button and `" "` removed from the div), then `fT` (span swapped inside it), and never `a4`. After the fix, the span changes are ignored, so only `hT` runs, and `a4` follows.

The other selectors behave like this:
- `excludeSelectors` and `additionalExcludeSelectors` are joined with commas into **one** `element.matches()` call, so one invalid selector breaks all of them. Prefer attribute selectors (`[class~='hover:underline']`) over class names that need escaping.
- An excluded element is still translated if it also matches `selectors`.
- Since 1.4.9, `BUTTON` is translated and treated as a block of its own.

### 9.4 Fix and verify
1. Copy the rules file, edit the site's rule in the copy, and replay with `--runs 10` against both the old and the new file. The new one must give the right result every run.
2. Also replay the plain page load without `--action`, so new content still gets translated.
3. Put the fix into `RULE_PATCHES` / `RULE_ADDITIONS` in `imt_rules.py`, so regenerated rule files keep it. Regenerate, and check the merge report says `0 mismatch` and that only the intended rule changed.
4. Paste the rules and test on the live site. The replay is a model: the live page is the final check.

Pitfalls met along the way:
- **Guessing the site's markup wastes time.** Two guessed layouts behaved opposite to each other and to the real page. Record first.
- **Count only what's there after the action.** Translations listed before the action are not a second copy.
- **Build test content from HTML, not `cloneNode`.** A cloned post was never translated in the test (with or without the fix), while the same post inserted from HTML was.
- **The live symptom can differ slightly.** Live Firefox showed the old translation *and* a new one. The replay shows the old one staying with the new one missing. Both are the same bug (`a4` never runs), and the fix removes both.
- **Function names are minified.** `hT`, `fT`, `a4` and `Rs` in `replay.js` belong to the 1.18.1 build. A different build names them differently: `--trace` warns when a hook isn't found. Search that build for `recordLength` to find them again.

---

## 10. The rule feed (option B), and why it is better than pasting

**The engine bug.** When an Edit User Rules entry has the same `id` as a built-in rule, 1.18.1 (function `pC`) merges each entry of the *built-in* rule onto `generalRule`, not onto the entries before it. If the built-in rule sets one setting in several entries, only the last survives. X's rule has `subtitleRule.add`, `subtitleRule.add_v.[1.2.1]` and `subtitleRule.add_v.[1.17.3]`, so any pasted `"id": "twitter"` rule loses `subtitleRule.type`, and the engine never starts X video subtitles. That applies to `top-sites-rules.json` and `x-user-rule-with-video.json`, and comes before everything in section 8. Mobile YouTube loses its subtitle settings the same way; desktop YouTube loses 7 exclusions. The check in `imt_rules.py` and `debug/simulate-pick.py` adds the entries up, so neither sees this.

**The feed** puts the updated rules into the config 1.18.1 downloads, so that merge never happens. Resolved with the real 1.18.1 engine, all 79 rules equal the 1.36.5 target, and every tested URL gets the same rule as with the pasted file.

**Feed layout** (`default_config.json`): 1.18.1's complete built-in config, with the 79 rules in front of its 698. Built-in rules that have a newer version stay behind it, renamed to `<id>@1.18.1`, for the sites outside the whitelist.

**Update the rules:**
```bash
python3 imt_rules.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --feed default_config.json
```
Commit and push the file. 1.18.1 takes it within about an hour, or at once if you open `https://x.com/home?imt_refresh_rule=1` (GitHub caches the file for up to 5 minutes).

**Your own rules** still go into Edit User Rules and are applied on top of the feed. Keep them to `.add` / `.remove` entries. `medium` and `tiktok` need both an `.add` and a `.remove` for `additionalExcludeSelectors`, so an own rule with one of those ids hits the bug above.

**Go back to stock 1.18.1:** run `patch_feed_url.py --ext-dir ... --undo`, reload the extension, then open its *service worker* link at `chrome://extensions` and run this in the Console:
```js
chrome.storage.local.remove("buildinConfig")
```

---

## 11. Firefox

Firefox 1.18.1 is built from the same engine but has its own built-in config (481 rules, Chrome has 698), so it has its own feed, `default_config.firefox.json`: 88 updated rules in front. 9 more than Chrome, because those were already in Chrome's 1.18.1. All 88 equal the 1.36.5 target in the real engine, run in Firefox 162.

First turn off automatic updates for Immersive Translate in `about:addons`, or Firefox replaces 1.18.1 with the current version.

### Route 1: regular Firefox, add-on unchanged
Regular Firefox refuses modified add-ons, even with `xpinstall.signatures.required` set to `false`. But 1.18.1 reads its rules from its own storage, so the feed can be put there directly:

1. Open `about:debugging#/runtime/this-firefox`, find Immersive Translate, click **Inspect**, open **Console**.
2. Paste this and press Enter (Firefox may ask you to type `allow pasting` first):
   ```js
   fetch("https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/default_config.firefox.json").then(r => r.json()).then(c => browser.storage.local.set({buildinConfig: c})).then(() => console.log("rules updated"))
   ```
3. When it prints `rules updated`, reload your open pages.

The rules stay after a restart. Repeat this after each feed update. The official sync doesn't overwrite them as long as the official file's `minVersion` is above 1.18.1.

### Route 2: Developer Edition, Nightly or ESR, updates itself
1. In `about:config`, set `xpinstall.signatures.required` to `false`. This turns off signature checks for every add-on in that Firefox.
2. Unzip `firefox-immersive-translate-1.18.1.zip` and pack a patched copy:
   ```bash
   python3 patch_feed_url.py --ext-dir ~/Downloads/firefox-immersive-translate-1.18.1 --url https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/default_config.firefox.json --xpi ~/Downloads/immersive-translate-1.18.1-feed.xpi
   ```
3. `about:addons` > gear > **Install Add-on From File**. Install it over the existing one; don't remove that first, or its settings and API keys are deleted.

### Update the Firefox feed
```bash
python3 imt_rules.py --ext-dir ~/Downloads/firefox-immersive-translate-1.18.1 --feed default_config.firefox.json
```

### Go back
In the same Console: `browser.storage.local.remove("buildinConfig")`. For route 2, also install the original add-on again.
