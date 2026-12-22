# Immersive Translate 1.18.1 rule feed

Site rules for a personal, unpacked copy of Immersive Translate 1.18.1. Unofficial.

| File | What it is |
| :--- | :--- |
| `default_config.json` | Chrome feed: 1.18.1's own built-in config plus 79 newer site rules. |
| `default_config.firefox.json` | Firefox feed: the Firefox build's own config plus 88 newer site rules. Not interchangeable with the Chrome one. |
| `imt_rules.py` | Generates the feed (`--feed`) or an Edit User Rules array. |
| `patch_feed_url.py` | One-time change: points 1.18.1's rule sync at this feed. `--undo` restores it. |
| `GUIDE.md` | How the engine works. Section 10 covers the feed. |
| `top-sites-rules.json`, `x-user-rule-with-video.json` | Older, pasted alternative. Breaks X video subtitles (GUIDE section 10). |

## One-time setup, Chrome (macOS)

```bash
python3 patch_feed_url.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --url https://raw.githubusercontent.com/gemnioo/immersive-translate-rules/main/default_config.json
```

Press the reload arrow (not Remove) at `chrome://extensions`, open `https://x.com/home?imt_refresh_rule=1`, wait about 10 seconds, reload the page, then clear Edit User Rules.

## Firefox

See GUIDE.md section 11. In short: on regular Firefox, run the snippet there once per rule update; on Developer Edition, Nightly or ESR, install a patched add-on that updates itself.

Never put API keys here. The feed doesn't need any.

The rule data comes from [Immersive Translate](https://github.com/immersive-translate/immersive-translate), which publishes no license for it.
