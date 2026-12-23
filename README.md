# Immersive Translate 1.18.1 rule feed

Keep the old Immersive Translate **1.18.1** browser extension, but give it the up-to-date website rules from the newest version (**1.36.5**).

This is an unofficial, personal project. It works with unpacked Chrome and with Firefox, and has been tried in both on macOS and Windows 10/11.

**Official 1.18.1 download:** [Immersive Translate v1.18.1 release page](https://github.com/immersive-translate/immersive-translate/releases/tag/v1.18.1) ([check your copy](#check-your-1181-download))

**Just want to install it?** Go to [Chrome on macOS](#setup-for-chrome-macos), [Chrome on Windows 10/11](#setup-for-chrome-windows-1011), [Firefox on macOS](#setup-for-firefox-macos) or [Firefox on Windows 10/11](#setup-for-firefox-windows-1011).

- [1. Why this project exists](#1-why-this-project-exists)
- [2. What changed between 1.18.1 and 1.36.5](#2-what-changed-between-1181-and-1365)
- [3. What this project covers, and what it can't do](#3-what-this-project-covers-and-what-it-cant-do)
- [4. How it works](#4-how-it-works)
- [5. How to use it](#5-how-to-use-it)
- [Files in this repository](#files-in-this-repository)

---

## 1. Why this project exists

Immersive Translate has two parts:

- **The engine**: the program code that finds text, translates it and shows the result.
- **The rules**: a list that tells the engine, for each website, which text to translate and which to skip.

Websites change their layout often, so rules get old quickly. When X (Twitter) launched its new layout, 1.18.1 stopped finding the post text and translated nothing. The engine wasn't broken. Its rules were just from June 2025.

**Why doesn't 1.18.1 update its own rules?** It tries to. About once an hour it downloads the official rule file, `default_config.json`. But that file says which extension version it needs (`minVersion`), and 1.18.1 only accepts the file if that number is 1.18.1 or lower. The file shipped with 1.36.5 says **1.21.1**, so 1.18.1 refuses it and keeps its old rules.

**Why can the old engine still use new rules?** Most of a rule is a list of CSS selectors, such as "translate the text in this box, skip this button". 1.18.1 understands those just as well as 1.36.5 does. The script in this project, `imt_rules.py`:

1. downloads the newest official release,
2. picks out the rules that changed for popular websites,
3. removes the settings 1.18.1 doesn't understand,
4. writes a new `default_config.json` that 1.18.1 accepts.

1.18.1 then downloads that file from this repository instead of the official server.

---

## 2. What changed between 1.18.1 and 1.36.5

| | 1.18.1 | 1.36.5 |
| :--- | :--- | :--- |
| Where the built-in rules are | Inside the code: the same block copied into 7 JS files | In a separate file, `default_config.json` |
| Page script | `content_script.js`, 3.1 MB | `content_main.js`, 4.9 MB, plus a small loader (`content_guard.js`) |
| Site rules (Chrome) | 698 | 814 (210 added, 97 removed, 293 changed) |
| Site rules (Firefox) | 481 | 684 (257 added, 56 removed, 192 changed) |
| YouTube / video script | 18 KB | 109 KB |

<sub>A few 1.36.5 rules share an id. Added, removed and changed are counted by id, so they add up to slightly less than the total.</sub>

This project doesn't bring over all of these changes. It takes the changed rules for 114 domains: the most visited websites, plus AI chat and documentation sites. Every other website keeps its original 1.18.1 rule.

| Newer rules in the feed | Chrome | Firefox |
| :--- | :--- | :--- |
| Updated rules | 60 | 60 |
| New rules | 12 | 25 |
| Unchanged rules, included only to keep the right order | 7 | 3 |
| **Total** | **79** | **88** |

---

## 3. What this project covers, and what it can't do

It focuses on two features:

- **Webpage translation**
- **Bilingual subtitles on YouTube and other video sites**

Other features (comic/image translation, PDF and e-book pages, AI writing, share cards …) are not a goal here.

> **This project updates the rules. It does not change the engine.** If a feature needs code that only 1.36.5 has, no rule can add it to 1.18.1.

### Some rule settings don't work in 1.18.1

The site rules in 1.36.5 use 125 different settings:

| | Settings |
| :--- | :--- |
| 1.18.1's page script knows them | **97** |
| 1.18.1's page script doesn't know them | **28** (14 of these aren't used by 1.36.5's own page script either) |

1.18.1 simply ignores a setting it doesn't know. It causes no error, but it also does nothing.

### Example: X (Twitter)

The newer X rule differs from the old one in two ways.

**Selectors: these work.** They say which elements to translate, skip or keep as they are. 1.18.1 can use all of the ones in the X rule, so they were all brought over.

| Selectors for X | 1.18.1 | This feed |
| :--- | :--- | :--- |
| Text to translate | 20 | 34 |
| Never translate | 57 | 65 |
| Keep as original (links, @names) | 31 | 35 |
| Keep line breaks | 2 | 8 |

The feed also contains three small X fixes that aren't in the official 1.36.5 rule:

- The photo viewer's side panel (names, "Views", "Reply" …) is no longer translated as one big block.
- The "Show more" button is no longer translated.
- After you click "Show more", you get one full translation instead of an old one plus a new one.

**Feature settings: these don't work.** Only the newer engine has the code behind them, so they are left out:

| Setting | What it does in 1.36.5 |
| :--- | :--- |
| `immediateVisibleOverlaySelectors` | Translates hover-card pop-ups instantly |
| `shareCardRule` | Shares a post and its translation as an image card |
| `restoreFloatBallOnRemoval` | Brings back the floating button if X removes it |
| `inputConfig.autoLanguageSelectors` | Picks the reply-box language from the post |
| `dismissOtherPlayerMenus` | Closes the player's other menus when you open the subtitle menu |
| `maxDurationHours`, `quotedPostClosestSelector` | Limits for AI subtitles: long videos and videos in quoted posts |

---

## 4. How it works

### Where the rules come from

- **1.36.5** keeps its rules in a plain JSON file.
- **1.18.1** has them built into its JS files. The same block is in all 7 of them: `background.js`, `content_script.js`, `content_start.js`, `offscreen.js`, `options.js`, `popup.js` and `side-panel.js`.

1.18.1 can also use a downloaded copy, which it saves in the browser's storage under the name `buildinConfig`. This project uses that official path:

```text
newest official release ──┐
                          ├─ imt_rules.py ─→ default_config.json (this repository)
your 1.18.1 folder ───────┘                          │
                                                     │ about once an hour
                                                     ▼
web page ←── 1.18.1 engine ←── browser storage (buildinConfig)
```

`patch_feed_url.py` makes the only change to the extension itself: it replaces the official download address with the address of this feed.

### What 1.18.1 does with the downloaded file

1. **Checks the version.** The file's `minVersion` must be 1.18.1 or lower.
2. **Checks the date.** The file's `buildinConfigUpdatedAt` must be newer than the rules it has now.
3. **Saves it** in browser storage. If the download fails or isn't valid JSON, 1.18.1 keeps the last good rules.

You can see the result in the page's Console (messages start with `Immersive Translate`):

| Message | Meaning |
| :--- | :--- |
| `sync remote rules success, latest: …` | The new rules were saved. |
| `no need to sync rules, latest: …` | You already have the newest rules. Only shown in debug mode. |
| `local version is too old, please update to … or later` | The file's `minVersion` is too high. This is what blocks the official file. |
| `sync rules error:` | The download failed. The old rules stay in use. |

**Why not edit the rules inside the 7 JS files?** Because the engine compares dates and uses whichever is newer: the rules in the code or the saved copy in browser storage. A saved copy could silently replace your edited rules.

### Which rule a page gets

- 1.18.1 reads its rule list from top to bottom. **Only the first rule that matches the page is used.** So the feed puts the updated rules first, and the original 1.18.1 rules after them.
- Rules you add under **Edit User Rules** go in front of everything else.
- If your rule has the **same `id`** as a built-in rule, 1.18.1 merges the two: general rule + built-in rule + your changes.

The official documentation describes the same order:

> Priority (from high to low): Matched rules > generalRule > built-in default config. When a rule is matched, generalRule and the matched rule will be merged, with the rule fields taking priority.
>
> — [Immersive Translate docs: Rules & Matching](https://immersivetranslate.com/en/docs/advanced/#rules--matching)

That page also explains the JSON settings, such as `matches`, `selectors`, `excludeSelectors`, `.add` and `.remove`. It is the best place to start if you want to write your own rule. It describes the current version, so [some settings may not work in 1.18.1](#some-rule-settings-dont-work-in-1181), and it doesn't cover the 1.18.1 bug below.

### Why the feed is better than Edit User Rules

That merge has a bug in 1.18.1. A built-in rule may set the same thing in several steps. The X rule sets its subtitles in three:

```text
subtitleRule.add
subtitleRule.add_v.[1.2.1]     ← sets type: "twitter", which turns on X video subtitles
subtitleRule.add_v.[1.17.3]
```

When a user rule with the same `id` exists, 1.18.1 keeps **only the last step**. `type: "twitter"` is lost, so X video subtitles never start. This happens with any pasted `"id": "twitter"` rule, even one that only adds a single text selector.

A pasted rule could avoid this by repeating every subtitle setting. The pasted files in this repository contain only the differences, so they don't. Netflix and the mobile YouTube site lose their subtitle `type` the same way.

The feed avoids the bug. Its rules are already the built-in rules, so no merge is needed, and `imt_rules.py` writes these settings as a single step. You can still add your own X rule on top of the feed.

### Pasted rules compared with the feed

Both contain the same 79 updated rules (Chrome).

| | Pasted into Edit User Rules | Feed |
| :--- | :---: | :---: |
| X posts in the new layout are translated | ✅ | ✅ |
| "Show more" gives one full translation | ✅ | ✅ |
| Photo viewer side panel is left alone | ✅ | ✅ |
| **X, Netflix and mobile YouTube keep their subtitle settings** | ❌ | ✅ |
| **X video subtitles start** | ❌ | ✅ |
| YouTube titles and Substack articles are translated | ✅ | ✅ |
| New rules arrive by themselves | ❌ paste again | ✅ |

<sub>Checked with the real 1.18.1 engine on test pages, not on every live website. Out of 3,733 test addresses, each one got the same rule both ways. X subtitles also need a switch turned on, see <a href="GUIDE.md#6-bilingual-subtitles-on-x-videos">GUIDE.md</a>.</sub>

---

## 5. How to use it

The scripts need **Python 3.8 or newer** and no extra packages.

| | Where Python comes from | Check your version |
| :--- | :--- | :--- |
| **macOS** | `python3` comes with Apple's Command Line Tools. If they aren't installed yet, macOS offers to install them the first time you run it. | `python3 --version` |
| **Windows 10/11** | Not included. Download and install it from [python.org](https://www.python.org/downloads/windows/). | `py --version` |

On Windows, the Chrome setup has been tested with Python 3.12.6.

Click the arrow under your browser and system to show the steps.

### Setup for Chrome (macOS)

<details>
<summary>Show the steps for Chrome on macOS</summary>

> 1.18.1 has the same extension ID as the Chrome Web Store version, so you can't use both in one Chrome profile. Removing an extension deletes its settings and API keys, so save those first.

First, download this repository:

```bash
git clone https://github.com/gemnioo/immersive-translate-rules.git ~/Downloads/immersive-translate-rules
```

**1. Get 1.18.1.** Download [chrome-immersive-translate-1.18.1.zip](https://github.com/immersive-translate/immersive-translate/releases/download/v1.18.1/chrome-immersive-translate-1.18.1.zip) and unzip it to a place where it can stay, for example your Desktop. Chrome loads the extension from this folder every time it starts.

**2. Point it to this feed:**

```bash
python3 ~/Downloads/immersive-translate-rules/patch_feed_url.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --url https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/default_config.json
```

You should see:

```text
patched background.js        (2 places)
patched content_script.js    (2 places)
patched content_start.js     (2 places)
patched offscreen.js         (2 places)
patched options.js           (2 places)
patched popup.js             (2 places)
patched side-panel.js        (2 places)

Now press the reload arrow of Immersive Translate at chrome://extensions.
```

The original files are kept next to them as `*.js.orig-feed`.

**3. Load it in Chrome.** Open `chrome://extensions`.

- **New install:** turn on **Developer mode**, click **Load unpacked** and choose the folder.
- **Already loaded from this folder:** press the reload arrow. Don't press **Remove**.

**4. Get the rules now** instead of waiting for the hourly check. Open this page, wait about 10 seconds, then reload it:

```text
https://x.com/home?imt_refresh_rule=1
```

**5. Clear old pasted rules.** If you pasted rules from this project into **Edit User Rules** before, remove them. The feed replaces them.

**To check that it worked**, open `chrome-extension://bpoadfkcbjbfhfodiogcnhhhpibjhbnh/options.html#developer`, expand the local storage object and search for `buildinConfigUpdatedAt`. It should show the same date as the end of [`default_config.json`](default_config.json).

</details>

### Setup for Chrome (Windows 10/11)

<details>
<summary>Show the steps for Chrome on Windows 10/11</summary>

> The note about the Chrome Web Store version above applies here too: save your settings and API keys before you remove it.

Run the commands in **PowerShell** (press Start and type `powershell`). If something doesn't work, please open an issue.

**1. Check Python.**

```powershell
py --version
```

If Windows can't find `py`, install Python from [python.org](https://www.python.org/downloads/windows/) and open a new PowerShell window. If you installed Python another way, try `python` instead of `py` in all commands.

**2. Download 1.18.1 and unzip it** to your user folder. Chrome loads the extension from this folder every time it starts, so don't move or delete it later.

```powershell
curl.exe -L -o "$HOME\Downloads\chrome-immersive-translate-1.18.1.zip" https://github.com/immersive-translate/immersive-translate/releases/download/v1.18.1/chrome-immersive-translate-1.18.1.zip
```

```powershell
Expand-Archive "$HOME\Downloads\chrome-immersive-translate-1.18.1.zip" -DestinationPath "$HOME\chrome-immersive-translate-1.18.1"
```

**3. Download the patch script:**

```powershell
curl.exe -L -o "$HOME\Downloads\patch_feed_url.py" https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/patch_feed_url.py
```

**4. Point the extension to this feed:**

```powershell
py "$HOME\Downloads\patch_feed_url.py" --ext-dir "$HOME\chrome-immersive-translate-1.18.1" --url https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/default_config.json
```

You should see the same 7 `patched …` lines as on macOS.

**5. Load it in Chrome.** Open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked** and choose the folder `chrome-immersive-translate-1.18.1` in your user folder (`C:\Users\<your name>`).

**6. Get the rules now** instead of waiting for the hourly check. Open this page, wait about 10 seconds, then reload it:

```text
https://x.com/home?imt_refresh_rule=1
```

**7. Clear old pasted rules.** If you pasted rules from this project into **Edit User Rules** before, remove them. The feed replaces them.

**To check that it worked**, open `chrome-extension://bpoadfkcbjbfhfodiogcnhhhpibjhbnh/options.html#developer`, expand the local storage object and search for `buildinConfigUpdatedAt`. It should show the same date as the end of [`default_config.json`](default_config.json).

</details>

### Before you set up Firefox

**Firefox has its own feed file, `default_config.firefox.json`. Don't use the Chrome file there.**

The engine is the same, but the Firefox build of 1.18.1 comes with a different built-in config: 481 site rules instead of 698, a different list of supported video sites, and different shortcuts and service settings. A feed replaces that whole config, so each browser needs a file made from its own build. `patch_feed_url.py` stops with an error if you mix them up.

First, turn off automatic updates for Immersive Translate in `about:addons`. Otherwise Firefox replaces 1.18.1 with the newest version.

Then choose the way that fits your Firefox:

| Your Firefox | What to do | New rules |
| :--- | :--- | :--- |
| Developer Edition, Nightly or ESR | **A.** Install a patched `.xpi` (not tested) | arrive by themselves |
| Regular Firefox, with the Mozilla-signed 1.18.1 | **B.** Run a short snippet | run it again after each feed update |

Regular Firefox only installs add-ons signed by Mozilla. Changing the download address breaks that signature, so a patched `.xpi` can't be installed there.

**Developer Edition, Nightly, or ESR** — Method A (patched `.xpi`) way has not been tested.

### Setup for Firefox (macOS)

<details>
<summary>Show the steps for Firefox on macOS</summary>

#### A. Patched .xpi (Developer Edition, Nightly, ESR): not tested

1. Download this repository, if you haven't yet:

   ```bash
   git clone https://github.com/gemnioo/immersive-translate-rules.git ~/Downloads/immersive-translate-rules
   ```

2. Download [firefox-immersive-translate-1.18.1.zip](https://github.com/immersive-translate/immersive-translate/releases/download/v1.18.1/firefox-immersive-translate-1.18.1.zip) and unzip it in Downloads.
3. Patch and pack it:

   ```bash
   python3 ~/Downloads/immersive-translate-rules/patch_feed_url.py --ext-dir ~/Downloads/firefox-immersive-translate-1.18.1 --url https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/default_config.firefox.json --xpi ~/Downloads/immersive-translate-1.18.1-feed.xpi
   ```

4. In `about:config`, set `xpinstall.signatures.required` to `false`. This turns off signature checks for **every** add-on in that Firefox.
5. In `about:addons`, click the gear, then **Install Add-on From File**, and choose the `.xpi`. Install it over the existing version. If you remove the old one first, your settings and API keys are deleted.
6. Open `https://x.com/home?imt_refresh_rule=1`, wait about 10 seconds and reload.

#### B. Snippet (regular Firefox, with 1.18.1 already installed)

This only works with the Mozilla-signed 1.18.1 add-on. If you have its `.xpi` file but it isn't installed, open `about:addons`, click the gear, then **Install Add-on From File**. The zip from the GitHub release isn't signed, so regular Firefox won't install it, and this project doesn't provide the signed file.

1. Open `about:debugging#/runtime/this-firefox`, find Immersive Translate, click **Inspect** and open **Console**.
2. Paste this and press Enter. Firefox may ask you to type `allow pasting` first.

   ```js
   fetch("https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/default_config.firefox.json").then(r => r.json()).then(c => browser.storage.local.set({buildinConfig: c})).then(() => console.log("rules updated"))
   ```

3. When it prints `rules updated`, reload your open pages. The rules stay after a restart.

</details>

### Setup for Firefox (Windows 10/11)

<details>
<summary>Show the steps for Firefox on Windows 10/11</summary>

#### A. Patched .xpi (Developer Edition, Nightly, ESR): not tested

Run the commands in **PowerShell**. You need Python, see [How to use it](#5-how-to-use-it).

1. Download 1.18.1 and unzip it:

   ```powershell
   curl.exe -L -o "$HOME\Downloads\firefox-immersive-translate-1.18.1.zip" https://github.com/immersive-translate/immersive-translate/releases/download/v1.18.1/firefox-immersive-translate-1.18.1.zip
   ```

   ```powershell
   Expand-Archive "$HOME\Downloads\firefox-immersive-translate-1.18.1.zip" -DestinationPath "$HOME\firefox-immersive-translate-1.18.1"
   ```

2. Download the patch script:

   ```powershell
   curl.exe -L -o "$HOME\Downloads\patch_feed_url.py" https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/patch_feed_url.py
   ```

3. Patch and pack the extension:

   ```powershell
   py "$HOME\Downloads\patch_feed_url.py" --ext-dir "$HOME\firefox-immersive-translate-1.18.1" --url https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/default_config.firefox.json --xpi "$HOME\Downloads\immersive-translate-1.18.1-feed.xpi"
   ```

4. In `about:config`, set `xpinstall.signatures.required` to `false`. This turns off signature checks for **every** add-on in that Firefox.
5. In `about:addons`, click the gear, then **Install Add-on From File**, and choose the `.xpi`. Install it over the existing version. If you remove the old one first, your settings and API keys are deleted.
6. Open `https://x.com/home?imt_refresh_rule=1`, wait about 10 seconds and reload.

#### B. Snippet (regular Firefox, with 1.18.1 already installed)

These steps are the same as on macOS. You don't need Python or PowerShell.

This only works with the Mozilla-signed 1.18.1 add-on. If you have its `.xpi` file but it isn't installed, open `about:addons`, click the gear, then **Install Add-on From File**. The zip from the GitHub release isn't signed, so regular Firefox won't install it, and this project doesn't provide the signed file.

1. Open `about:debugging#/runtime/this-firefox`, find Immersive Translate, click **Inspect** and open **Console**.
2. Paste this and press Enter. Firefox may ask you to type `allow pasting` first.

   ```js
   fetch("https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/default_config.firefox.json").then(r => r.json()).then(c => browser.storage.local.set({buildinConfig: c})).then(() => console.log("rules updated"))
   ```

3. When it prints `rules updated`, reload your open pages. The rules stay after a restart.

</details>

### How the feed gets updated

A new official release doesn't change this feed by itself. Someone has to run `imt_rules.py` once for each browser, using that browser's own 1.18.1 folder (patched or not, both work). It downloads the latest official release and writes the new file:

```bash
cd ~/Downloads/immersive-translate-rules
```

```bash
python3 imt_rules.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --feed default_config.json
```

```bash
python3 imt_rules.py --ext-dir ~/Downloads/firefox-immersive-translate-1.18.1 --feed default_config.firefox.json
```

After the files are committed and pushed to `main`, patched extensions pick them up within about an hour. Add `--list` to see what would change without writing anything. Add `--add example.com` to include another website. You need to repeat `--add` every time, so to keep a website for good, add it to `TOP_SITES` in `imt_rules.py`.

**Want full control?** Fork this repository and use your fork's address in the `--url` option. A feed replaces the extension's whole built-in config, including its translation service settings, so only use a feed from someone you trust.

### Undo

**Chrome:** restore the original files, then press the reload arrow at `chrome://extensions`.

On macOS:

```bash
python3 ~/Downloads/immersive-translate-rules/patch_feed_url.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --undo
```

On Windows:

```powershell
py "$HOME\Downloads\patch_feed_url.py" --ext-dir "$HOME\chrome-immersive-translate-1.18.1" --undo
```

Then click the extension's **service worker** link on the same page and run this in its Console to delete the downloaded rules:

```js
chrome.storage.local.remove("buildinConfig")
```

**Firefox:** run `browser.storage.local.remove("buildinConfig")` in the Console from way B. If you used way A, also install the original add-on again.

### Check your 1.18.1 download

This repository doesn't include the 1.18.1 zip files, because Immersive Translate publishes no license that allows sharing them. Keep your own copy in case the official release is ever removed.

If you got a zip from somewhere else, check that it is the same as the official one.

On macOS:

```bash
shasum -a 256 ~/Downloads/chrome-immersive-translate-1.18.1.zip ~/Downloads/firefox-immersive-translate-1.18.1.zip
```

On Windows (it shows the same number in capital letters):

```powershell
Get-FileHash "$HOME\Downloads\chrome-immersive-translate-1.18.1.zip"
```

```powershell
Get-FileHash "$HOME\Downloads\firefox-immersive-translate-1.18.1.zip"
```

| File | SHA-256 |
| :--- | :--- |
| `chrome-immersive-translate-1.18.1.zip` | `175bec91343aee883372687a2b26b0871e11d06b0d4fae451ccba64089faae67` |
| `firefox-immersive-translate-1.18.1.zip` | `0bba96cb70a1a61319f7d197b50f20fbf9d8e1a210212f7d9e3476825414366e` |

If the numbers differ, don't install the file.

---

## Files in this repository

| File | What it is |
| :--- | :--- |
| [`default_config.json`](default_config.json) | Feed for **Chrome**: 1.18.1's own config with 79 rules in front |
| [`default_config.firefox.json`](default_config.firefox.json) | Feed for **Firefox**: the Firefox build's own config with 88 rules in front |
| [`imt_rules.py`](imt_rules.py) | Makes the feed files |
| [`patch_feed_url.py`](patch_feed_url.py) | Points your copy of 1.18.1 to a feed. `--check` shows the current address, `--undo` restores the original files. |
| [`GUIDE.md`](GUIDE.md) | Technical details, all script options and troubleshooting |
| [`top-sites-rules.json`](top-sites-rules.json), [`x-user-rule-with-video.json`](x-user-rule-with-video.json) | The older way, for pasting into Edit User Rules. X video subtitles don't work with these. |

Never put API keys in these files. The feed doesn't need any.

## Credits and license

The scripts (`imt_rules.py`, `patch_feed_url.py`) and the documentation in this repository are under the [MIT License](LICENSE).

The MIT License does **not** cover the rule data in the JSON files. That data and the extension come from [Immersive Translate](https://github.com/immersive-translate/immersive-translate), which publishes no license for them. This project isn't connected to or supported by its makers.
