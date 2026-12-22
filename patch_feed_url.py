#!/usr/bin/env python3
"""
patch_feed_url.py - point Immersive Translate 1.18.1's rule sync at your own feed.

1.18.1 downloads https://config.immersivetranslate.com/default_config.json about
once an hour. This changes that one address in the unpacked extension folder
and nothing else. Every changed .js file is first copied to *.js.orig-feed.

  python3 patch_feed_url.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --url https://raw.githubusercontent.com/YOU/REPO/main/default_config.json
  python3 patch_feed_url.py --ext-dir ... --check       # show the current address
  python3 patch_feed_url.py --ext-dir ... --undo        # restore the original files

Then press the reload arrow at chrome://extensions. Don't press Remove: that
deletes your settings and API keys. Needs only Python 3.8+.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

BACKUP = ".orig-feed"
# stock:   Ml=`${PL}default_config.json`      patched:   Ml=`https://.../default_config.json`
ADDRESS = re.compile(r"(?<==)`(\$\{[A-Za-z_$][\w$]*\}|https?://[^`$\\\s]*/)([\w.-]+\.json)`(?=[,;])")
BUNDLES = {"background.js", "content_script.js", "content_start.js", "offscreen.js",
           "options.js", "popup.js", "side-panel.js"}


def addresses(text):
    return [m for m in ADDRESS.finditer(text)
            if m.group(1).startswith("http") or m.group(2) == "default_config.json"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ext-dir", required=True)
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--url", help="https address of your default_config.json")
    what.add_argument("--check", action="store_true")
    what.add_argument("--undo", action="store_true")
    a = ap.parse_args()

    ext = Path(a.ext_dir).expanduser()
    try:
        version = json.loads((ext / "manifest.json").read_text("utf-8"))["version"]
    except OSError:
        sys.exit("error: no manifest.json in %s" % ext)
    if version != "1.18.1":
        sys.exit("error: this is version %s, not 1.18.1" % version)

    if a.undo:
        backups = sorted(ext.glob("*.js" + BACKUP))
        for b in backups:
            b.replace(b.with_name(b.name[:-len(BACKUP)]))
        print("restored %d files" % len(backups))
        return

    if a.url and not re.fullmatch(r"https://[\w.-]+/[\w./~%-]*[\w-]\.json", a.url):
        sys.exit("error: the address must be plain https and end in .json: %s" % a.url)

    # Look at everything first, so a surprise leaves the folder untouched.
    found = {}
    for f in sorted(ext.glob("*.js")):
        text = f.read_text("utf-8")
        hits = addresses(text)
        if hits:
            found[f] = (text, hits)
    if {f.name for f in found} != BUNDLES:
        sys.exit("error: expected the address in %s, found it in %s; nothing changed"
                 % (sorted(BUNDLES), sorted(f.name for f in found)))
    if a.check:
        for f, (_t, hits) in found.items():
            print("%-20s %s" % (f.name, ", ".join(sorted({m.group(0).strip("`") for m in hits}))))
        return

    for f, (text, hits) in found.items():
        backup = f.with_name(f.name + BACKUP)
        if not backup.exists():
            shutil.copy2(f, backup)
        for m in reversed(hits):
            text = text[:m.start()] + "`" + a.url + "`" + text[m.end():]
        with open(f, "w", encoding="utf-8", newline="") as out:
            out.write(text)
        print("patched %-20s (%d places)" % (f.name, len(hits)))
    print("\nNow press the reload arrow of Immersive Translate at chrome://extensions.")


if __name__ == "__main__":
    main()
