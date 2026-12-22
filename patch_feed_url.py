#!/usr/bin/env python3
"""
patch_feed_url.py - point Immersive Translate 1.18.1's rule sync at your own feed.

1.18.1 downloads https://config.immersivetranslate.com/default_config.json about
once an hour. This changes that one address in the unpacked extension folder
and nothing else. Every changed .js file is first copied to *.js.orig-feed.

  python3 patch_feed_url.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1 --url https://raw.githubusercontent.com/YOU/REPO/main/default_config.json
  python3 patch_feed_url.py --ext-dir ... --check       # show the current address
  python3 patch_feed_url.py --ext-dir ... --undo        # restore the original files

Chrome: then press the reload arrow at chrome://extensions. Don't press Remove: that
deletes your settings and API keys.

Firefox: unzip firefox-immersive-translate-1.18.1.zip, use the address of
default_config.firefox.json, and add --xpi to pack the result:

  python3 patch_feed_url.py --ext-dir ~/Downloads/firefox-1.18.1 --url .../default_config.firefox.json --xpi ~/Downloads/immersive-translate-1.18.1-feed.xpi

Only Firefox Developer Edition, Nightly and ESR can install that file (it is
unsigned), with xpinstall.signatures.required set to false in about:config.
Needs only Python 3.8+.
"""
import argparse
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

BACKUP = ".orig-feed"
# stock:   Ml=`${PL}default_config.json`      patched:   Ml=`https://.../default_config.json`
ADDRESS = re.compile(r"(?<==)`(\$\{[A-Za-z_$][\w$]*\}|https?://[^`$\\\s]*/)([\w.-]+\.json)`(?=[,;])")
BUNDLES = {"background.js", "content_script.js", "content_start.js", "offscreen.js",
           "options.js", "popup.js", "side-panel.js"}


def addresses(text):
    return [m for m in ADDRESS.finditer(text)
            if m.group(1).startswith("http") or m.group(2) == "default_config.json"]


def pack(ext, target):
    """Zip the folder as an add-on, without the backups and macOS files."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(ext.rglob("*")):
            if f.is_file() and not f.name.endswith(BACKUP) and f.name != ".DS_Store" \
                    and "META-INF" not in f.relative_to(ext).parts and f.resolve() != target.resolve():
                z.write(f, f.relative_to(ext).as_posix())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ext-dir", required=True)
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--url", help="https address of your default_config.json")
    what.add_argument("--check", action="store_true")
    what.add_argument("--undo", action="store_true")
    ap.add_argument("--xpi", metavar="FILE", help="Firefox: also pack the patched folder as FILE")
    a = ap.parse_args()
    if a.xpi and not a.url:
        ap.error("--xpi goes with --url")

    ext = Path(a.ext_dir).expanduser()
    try:
        manifest = json.loads((ext / "manifest.json").read_text("utf-8"))
    except OSError:
        sys.exit("error: no manifest.json in %s" % ext)
    version = manifest["version"]
    firefox = "gecko" in manifest.get("browser_specific_settings", {})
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

    if a.url and firefox != a.url.endswith(".firefox.json"):
        sys.exit("error: this is the %s build, it needs the address of %s"
                 % (("Firefox", "default_config.firefox.json") if firefox else ("Chrome", "default_config.json")))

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
    if a.xpi:
        target = Path(a.xpi).expanduser()
        pack(ext, target)
        print("\nwrote %s\nInstall it in Firefox with about:addons > gear > Install Add-on From File." % target)
    elif firefox:
        print("\nRun again with --xpi FILE to pack it for Firefox.")
    else:
        print("\nNow press the reload arrow of Immersive Translate at chrome://extensions.")


if __name__ == "__main__":
    main()
