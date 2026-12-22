#!/usr/bin/env python3
"""
imt_rules.py - port newer Immersive Translate site rules to the 1.18.1 engine,
only for the sites on a whitelist.

Reads:
  * your unpacked 1.18.1 extension folder (built-in rules, generalRule, version,
    and the list of setting names the old engine's code actually uses)
  * a newer immersive-translate.user.js (downloaded, or a local file)

Writes one JSON array for Options -> Developer -> "Edit User Rules":
rules-<date>_<time>.json in the current folder, so an earlier file is never
overwritten.

Only sites on the whitelist are touched: SITES
below (the world's most visited sites, adult sites left out, plus AI chat and
docs sites), changed with --add, --skip and --sites-file. Out of the newer
rules it keeps only the ones that are new or changed compared to 1.18.1 and
that cover a whitelisted site. Each one's "matches" is narrowed to the
whitelisted sites: 1.18.1 puts your rules in front of its built-in list and
keeps the built-in copy behind them, so every other site a shared rule covers
keeps its 1.18.1 rule exactly. Manga / comic reader rules are left out
(--manga keeps them). Where an unchanged rule must stay ahead of a
changed one on the same site (the engine uses the first rule that matches), it
comes along as an order guard: {"id": ..., "matches": [...]}, no settings.

For every rule it writes the smallest user rule that turns 1.18.1's built-in
rule into the newer rule, keeping only settings the 1.18.1 engine reads. Each
result is checked against a re-implementation of 1.18.1's own rule-merge logic.
Rules for Immersive Translate's own sites (immersivetranslate.com, infread.com)
are always left out, so those pages keep their 1.18.1 rules.

With --feed FILE it writes a complete rule feed instead: 1.18.1's own built-in
config with the same rules in front, for a 1.18.1 whose sync URL was changed
with patch_feed_url.py. Pages get the same settings as with the pasted array.

Both inputs are only parsed as text. Nothing from them is executed.
Needs only Python 3.8+ (standard library).

Examples
  python3 imt_rules.py --ext-dir ~/Desktop/chrome-immersive-translate-1.18.1
  python3 imt_rules.py --ext-dir ~/ext/it-1.18.1 --userscript ~/Downloads/immersive-translate.user.js
  python3 imt_rules.py --ext-dir ~/ext/it-1.18.1 --add arxiv.org --add nature.com     # add sites
  python3 imt_rules.py --ext-dir ~/ext/it-1.18.1 --skip tiktok.com     # take a site out
  python3 imt_rules.py --ext-dir ~/ext/it-1.18.1 --sites-file my-sites.txt   # your own list
  python3 imt_rules.py --ext-dir ~/ext/it-1.18.1 --list          # what changed, no file written
  python3 imt_rules.py --ext-dir ~/ext/it-1.18.1 --show-sites    # print the whitelist
  python3 imt_rules.py --ext-dir ~/ext/it-1.18.1 --feed default_config.json   # rule feed
"""
import argparse
import copy
import datetime
import json
import os
import re
import sys
import urllib.request

DEFAULT_URL = ("https://github.com/immersive-translate/immersive-translate/"
               "releases/latest/download/immersive-translate.user.js")

# --------------------------------------------------------------------------
# The whitelist
# --------------------------------------------------------------------------
# Each entry covers the domain and all its subdomains: "google.com" also covers
# mail.google.com, gemini.google.com and docs.google.com. A rule written for
# "google.*" counts for google.com. Edit freely, or use --add / --skip /
# --sites-file.
#
# TOP_SITES: the world's most visited sites, after Similarweb's global ranking
# (late 2026), with adult sites left out. Regional variants of a site in that
# ranking (amazon.co.jp, yahoo.co.jp ...) are listed separately.
TOP_SITES = [
    # search, portals, mail
    "google.com", "bing.com", "yahoo.com", "yahoo.co.jp", "baidu.com", "yandex.ru",
    "ya.ru", "duckduckgo.com", "naver.com", "msn.com", "dzen.ru", "mail.ru", "qq.com",
    "live.com", "outlook.com",
    # social, messaging, video
    "youtube.com", "facebook.com", "instagram.com", "x.com", "twitter.com",
    "whatsapp.com", "tiktok.com", "reddit.com", "linkedin.com", "pinterest.com",
    "threads.com", "threads.net", "discord.com", "telegram.org", "t.me", "vk.com",
    "ok.ru", "quora.com", "twitch.tv", "bilibili.com", "weibo.com", "zhihu.com",
    "douyin.com", "dailymotion.com",
    "bsky.app",                                     # Bluesky: not top 100, added by request
    # streaming, music, games
    "netflix.com", "spotify.com", "primevideo.com", "disneyplus.com", "max.com",
    "roblox.com", "steampowered.com", "steamcommunity.com",
    # knowledge, developer
    "wikipedia.org", "fandom.com", "imdb.com", "github.com", "stackoverflow.com",
    "medium.com", "archive.org", "notion.so", "notion.com",
    # shopping, travel, payments
    "amazon.com", "amazon.co.jp", "amazon.de", "amazon.in", "amazon.co.uk",
    "ebay.com", "aliexpress.com", "temu.com", "shein.com", "walmart.com",
    "etsy.com", "rakuten.co.jp", "wildberries.ru", "ozon.ru", "avito.ru",
    "mercadolivre.com.br", "mercadolibre.com", "coupang.com", "booking.com",
    "paypal.com",
    # Microsoft, Apple, Samsung, tools
    "microsoft.com", "microsoftonline.com", "office.com", "cloud.microsoft",
    "apple.com", "icloud.com", "samsung.com", "canva.com", "zoom.us",
    # news, weather, sports, jobs
    "weather.com", "accuweather.com", "cnn.com", "bbc.com", "bbc.co.uk",
    "nytimes.com", "theguardian.com", "dailymail.co.uk", "foxnews.com",
    "globo.com", "uol.com.br", "espn.com", "cricbuzz.com", "indeed.com",
    "usps.com", "tradingview.com",
]
# AI_SITES: AI chat apps and their docs (OpenAI, Anthropic / Claude, Google
# Gemini, ...). google.com above already covers gemini.google.com.
AI_SITES = [
    "chatgpt.com", "openai.com",                    # ChatGPT, platform/help docs
    "claude.ai", "claude.com", "anthropic.com",     # Claude, docs.claude.com, docs.anthropic.com
    "ai.google.dev", "aistudio.google.com",         # Gemini API docs, AI Studio
    "perplexity.ai", "deepseek.com", "grok.com", "character.ai", "huggingface.co",
]
SITES = TOP_SITES + AI_SITES

# --------------------------------------------------------------------------
# Local fixes to upstream rules
# --------------------------------------------------------------------------
# Typo fixes for ids of rules that are new (not in 1.18.1). Nothing else refers
# to these ids, so renaming them is safe; harmless if upstream fixes them.
ID_FIXES = {"yotube-embed": "youtube-embed"}

# Our own corrections to upstream rules, applied before porting: for each rule
# id, list items to take out of the named settings (only where present).
# twitter: upstream lists "[role=dialog]" as a translate target, so every X
# modal is translated whole. In the photo viewer (click a picture in a post)
# that is the side panel's names, "@handle", "Views", "Reply", "Show
# translation", "Discover more" ... Post text in a dialog is still found by
# the post selectors ([data-testid=tweetText], [data-navigation-stop] ...).
RULE_PATCHES = {"twitter": {"selectors": ["[role=dialog]"]}}

# Our own additions to upstream rules, applied after RULE_PATCHES: for each
# rule id, items to append to the named list settings.
# twitter: X's newer markup draws "Show more" (and "Show less", "Show
# translation") as <button class="... text-brand hover:underline">, with no
# data-testid. Since 1.4.9 the engine no longer excludes BUTTON and treats it
# as a block, so the button became its own paragraph ("Show more" -> "显示更多").
# Upstream only excludes the old [data-testid=tweet-text-show-more-link].
# Attribute selectors, because the engine joins all exclusions into one
# element.matches() call and one bad selector would break every exclusion.
# twitter, mutationExcludeSelectors: clicking "Show more" removes the button
# from the post text div (the engine schedules a clean re-translate of the
# div) and swaps the text <span> inside it (the engine schedules a rebuild of
# the same div that cancels the first and never deletes the old translation).
# Result: the truncated translation stays next to the new one. Ignoring
# changes *inside* the post text leaves only the clean re-translate.
RULE_ADDITIONS = {"twitter": {
    "additionalExcludeSelectors": ["button[class~='text-brand'][class~='hover:underline']"],
    "mutationExcludeSelectors": ["div[dir='auto'].text-body.text-primary.whitespace-pre-wrap *"],
}}

# Immersive Translate's own web apps (PDF and ebook pages, dashboard,
# onboarding): their newer rules are written for the newer extension.
DEFAULT_SKIP = ["immersivetranslate.com", "infread.com"]


# --------------------------------------------------------------------------
# JS text helpers (parsing only, no execution)
# --------------------------------------------------------------------------
class ParseError(Exception):
    pass


def _fix_surrogates(s):
    # JS strings may hold UTF-16 surrogate pairs written as \uD83D\uDD14.
    try:
        return s.encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeError:
        return s


_SIMPLE_ESC = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def _read_escape(src, i):
    """src[i] is the char after a backslash. Returns (decoded, next_index)."""
    c = src[i]
    if c == "u":
        if src[i + 1] == "{":
            end = src.index("}", i)
            return chr(int(src[i + 2:end], 16)), end + 1
        return chr(int(src[i + 1:i + 5], 16)), i + 5
    if c == "x":
        return chr(int(src[i + 1:i + 3], 16)), i + 3
    if c in _SIMPLE_ESC and not (c == "0" and src[i + 1].isdigit()):
        return _SIMPLE_ESC[c], i + 1
    if c == "\r" and src[i + 1] == "\n":
        return "", i + 2
    if c in "\n\r\u2028\u2029":
        return "", i + 1
    return c, i + 1


class JSLiteral:
    """Parser for the JS object/array literals that hold the built-in config."""

    IDENT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
    NUM = re.compile(r"(0[xX][0-9a-fA-F]+|(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?)")

    def __init__(self, src, pos):
        self.s, self.i = src, pos

    def ws(self):
        s, i, n = self.s, self.i, len(self.s)
        while i < n:
            if s[i] in " \t\r\n":
                i += 1
            elif s.startswith("/*", i):
                i = s.index("*/", i) + 2
            elif s.startswith("//", i):
                j = s.find("\n", i)
                i = n if j < 0 else j
            else:
                break
        self.i = i

    def err(self, msg):
        raise ParseError("%s at offset %d: %r" % (msg, self.i, self.s[self.i:self.i + 60]))

    def value(self):
        self.ws()
        c = self.s[self.i]
        if c == "{":
            return self.obj()
        if c == "[":
            return self.arr()
        if c in "\"'`":
            return self.string()
        if c == "!":
            self.i += 1
            return not self.value()
        if c == "-":
            self.i += 1
            return -self.value()
        m = self.NUM.match(self.s, self.i)
        if m:
            self.i = m.end()
            t = m.group(0)
            if t.lower().startswith("0x"):
                return int(t, 16)
            f = float(t)
            return int(f) if f.is_integer() and "." not in t and "e" not in t.lower() else f
        m = self.IDENT.match(self.s, self.i)
        if m:
            word = m.group(0)
            if word in ("true", "false", "null"):
                self.i = m.end()
                return {"true": True, "false": False, "null": None}[word]
            if word == "void":
                self.i = m.end()
                self.value()
                return None
        self.err("unsupported value (not a plain literal)")

    def string(self):
        q = self.s[self.i]
        self.i += 1
        out = []
        s = self.s
        while True:
            c = s[self.i]
            if c == "\\":
                ch, self.i = _read_escape(s, self.i + 1)
                out.append(ch)
            elif c == q:
                self.i += 1
                return _fix_surrogates("".join(out))
            elif q == "`" and s.startswith("${", self.i):
                self.err("template expression in string")
            else:
                out.append(c)
                self.i += 1

    def key(self):
        self.ws()
        c = self.s[self.i]
        if c in "\"'`":
            return self.string()
        m = self.IDENT.match(self.s, self.i) or self.NUM.match(self.s, self.i)
        if not m:
            self.err("bad object key")
        self.i = m.end()
        return m.group(0)

    def obj(self):
        self.i += 1
        out = {}
        while True:
            self.ws()
            if self.s[self.i] == "}":
                self.i += 1
                return out
            k = self.key()
            self.ws()
            if self.s[self.i] != ":":
                self.err("expected ':'")
            self.i += 1
            out[k] = self.value()
            self.ws()
            if self.s[self.i] == ",":
                self.i += 1

    def arr(self):
        self.i += 1
        out = []
        while True:
            self.ws()
            if self.s[self.i] == "]":
                self.i += 1
                return out
            out.append(self.value())
            self.ws()
            if self.s[self.i] == ",":
                self.i += 1


def decode_json_in_js_string(src, start):
    """Newer builds keep the config as JSON text inside a JS string literal.
    Decode JS escapes from `start` while tracking JSON nesting, and stop at
    the end of the JSON value that starts there."""
    out = []
    depth = 0
    in_str = False
    esc = False
    i = start
    n = len(src)
    while i < n:
        c = src[i]
        if c == "\\":
            c, i = _read_escape(src, i + 1)
        else:
            i += 1
        out.append(c)
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c in "[{":
            depth += 1
        elif c in "]}":
            depth -= 1
            if depth == 0:
                return json.loads(_fix_surrogates("".join(out)))
    raise ParseError("unterminated JSON value at %d" % start)


# --------------------------------------------------------------------------
# Loading the two inputs
# --------------------------------------------------------------------------
def load_old_engine(ext_dir):
    ext_dir = os.path.expanduser(ext_dir)
    man_path = os.path.join(ext_dir, "manifest.json")
    cs_path = os.path.join(ext_dir, "content_script.js")
    for p in (man_path, cs_path):
        if not os.path.isfile(p):
            sys.exit("error: %s not found - is --ext-dir the unpacked extension folder?" % p)
    with open(man_path, encoding="utf-8") as f:
        version = json.load(f)["version"]
    with open(cs_path, encoding="utf-8") as f:
        cs = f.read()

    g = cs.find("generalRule:{_comment:")
    if g < 0:
        sys.exit("error: built-in generalRule not found in content_script.js")
    general = JSLiteral(cs, g + len("generalRule:")).value()
    r = cs.find("rules:[{id:", g)
    if r < 0:
        sys.exit("error: built-in rules not found in content_script.js")
    rules = JSLiteral(cs, r + len("rules:")).value()

    # Every name-like token in the old engine's code: a setting whose name never
    # appears anywhere in it cannot be read by it.
    tokens = set()
    for root, _dirs, files in os.walk(ext_dir):
        for name in files:
            if name.endswith(".js"):
                with open(os.path.join(root, name), encoding="utf-8", errors="replace") as f:
                    tokens.update(re.findall(r"[A-Za-z_$][A-Za-z0-9_$]*", f.read()))
    return version, general, rules, tokens


def load_old_config(ext_dir):
    """1.18.1's whole built-in config (rules, generalRule, services ...)."""
    with open(os.path.join(os.path.expanduser(ext_dir), "content_script.js"), encoding="utf-8") as f:
        cs = f.read()
    start = cs.rfind("{releaseVersion:", 0, cs.find("generalRule:{_comment:"))
    if start < 0:
        sys.exit("error: built-in config not found in content_script.js")
    config = JSLiteral(cs, start).value()
    for key in ("rules", "generalRule", "translationServices", "interval", "minVersion"):
        if key not in config:
            sys.exit("error: built-in config has no %r" % key)
    return config


def load_new_rules(source):
    if re.match(r"https?://", source):
        print("downloading %s ..." % source, file=sys.stderr)
        req = urllib.request.Request(source, headers={"User-Agent": "imt-rules-script"})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                text = resp.read().decode("utf-8")
        except Exception as e:  # noqa: BLE001
            sys.exit("error: download failed (%s).\nDownload the file yourself, e.g.\n"
                     "  curl -L -o immersive-translate.user.js %s\n"
                     "then pass --userscript immersive-translate.user.js" % (e, source))
    else:
        with open(os.path.expanduser(source), encoding="utf-8") as f:
            text = f.read()

    m = re.search(r'@version\s+(\S+)', text[:3000])
    new_version = m.group(1) if m else "?"

    # Newer builds: JSON inside a string. Pick the largest rules array found.
    best = None
    for m in re.finditer(r'"rules":\[\{"id":', text):
        try:
            arr = decode_json_in_js_string(text, m.start() + len('"rules":'))
        except (ParseError, ValueError):
            continue
        if best is None or len(arr) > len(best):
            best = arr
    if best is None:  # older style: plain JS literal
        for m in re.finditer(r"rules:\[\{id:", text):
            try:
                arr = JSLiteral(text, m.start() + len("rules:")).value()
            except ParseError:
                continue
            if best is None or len(arr) > len(best):
                best = arr
    if not best:
        sys.exit("error: could not find the site rules in %s" % source)
    return new_version, best


# --------------------------------------------------------------------------
# 1.18.1's rule-merge logic, re-implemented from its code
# --------------------------------------------------------------------------
def vt(v):
    return [int(x) for x in re.findall(r"\d+", v)]


def split_key(k):
    t = k.rfind("[")
    ver, base = "", k
    if t > 0:
        ver, base = k[t + 1:-1], k[:t - 1]
    return base.split(".") + [ver]


def _union(d, c):
    if isinstance(d, list):
        out = []
        for x in d + (c if isinstance(c, list) else [c]):
            if x not in out:
                out.append(x)
        return out
    if isinstance(d, dict) and isinstance(c, dict):
        merged = dict(d)
        merged.update(c)
        return merged
    return c


def _subtract(d, c):
    cl = c if isinstance(c, list) else [c]
    if isinstance(d, list):
        return [x for x in d if x not in cl]
    if isinstance(d, dict) and isinstance(c, (dict, list)):
        # JS deletes Object.keys(c): for an array those are its indexes
        drop = [str(i) for i in range(len(c))] if isinstance(c, list) else list(c.keys())
        return {k: v for k, v in d.items() if k not in drop}
    return None  # a scalar becomes undefined


_UNSET = object()


def merge_into(rule, acc, version):
    def order(k):
        p = split_key(k)
        return (p[0], 1 if p[-1] else 0, vt(p[-1]) if p[-1] else [], k)

    for key in sorted(rule, key=order):
        p = split_key(key)
        name, op, ver = p[0], (p[1] if len(p) > 2 else ""), p[-1]
        if name == "rich":                    # applied later, at translation time
            acc[key] = copy.deepcopy(rule[key])
            continue
        val = copy.deepcopy(rule[key])
        cur = acc.get(name)
        if cur is None:
            acc[name] = val
            continue
        res = _UNSET
        if op == "add_v":
            if vt(version) < vt(ver):
                continue
            res = _union(cur, val)
        elif op == "remove_v":
            if vt(version) < vt(ver):
                continue
            res = _subtract(cur, val)
        elif op == "add":
            res = _union(cur, val)
        elif op == "remove":
            res = _subtract(cur, val)
        if res is not _UNSET:
            if res is None:
                acc.pop(name, None)
            else:
                acc[name] = res
            continue
        if isinstance(rule.get(name), list) and name.startswith("additional"):
            acc[name] = _union(cur, val)
        else:
            acc[name] = val
    return acc


def resolve(general, version, *rules):
    acc = copy.deepcopy(general)
    for r in rules:
        merge_into(r, acc, version)
    return acc



# --------------------------------------------------------------------------
# URL patterns and sites
# --------------------------------------------------------------------------
# 1.18.1's matcher (Bh): "<all>"/"<all_urls>" match everything; "x.com" (no
# scheme, no "*") is an exact host; "*." matches one or more labels in front
# (not the bare domain); any other "*" matches within the host.
ALL_PATTERNS = ("<all>", "<all_urls>")


def rule_patterns(rule):
    m = rule.get("matches", [])
    m = m if isinstance(m, list) else [m]
    return [x for x in m if isinstance(x, str) and x]


def pattern_host(p):
    if p in ALL_PATTERNS:
        return "*"
    return re.sub(r"^[a-z*]+://", "", p).split("/")[0].split(":")[0].lower()


def hosts_of(rule):
    return [pattern_host(p) for p in rule_patterns(rule)]


def _host_samples(h):
    """Concrete host names a host glob matches, for comparing globs."""
    s = h
    if s.startswith("*."):
        s = "www." + s[2:]
    if s.endswith(".*"):
        s = s[:-2] + ".com"
    out = [s.replace("*", "x")]
    bare = re.sub(r"\.\.+", ".", s.replace("*", "")).strip(".")   # a "*" may match nothing
    if bare and bare not in out:
        out.append(bare)
    return out


def _host_regex(h):
    if h == "*":
        return re.compile(r"^[^/]+$")
    r = ""
    if h.startswith("*."):
        r, h = r"[^/]*?\.", h[2:]
    return re.compile("^" + r + re.escape(h).replace(r"\*", "[^/]*") + "$")


def site_of(host, domains):
    """The domain in `domains` this host glob belongs to, or None. A glob for
    every host ("*", "<all>") belongs to none."""
    for s in _host_samples(host):
        for d in domains:
            if s == d or s.endswith("." + d):
                return d
    return None


def hosts_overlap(a, b):
    if a == b:
        return True
    return any(_host_regex(b).match(s) for s in _host_samples(a)) or \
        any(_host_regex(a).match(s) for s in _host_samples(b))


def patterns_overlap(pa, pb):
    return any(hosts_overlap(pattern_host(a), pattern_host(b)) for a in pa for b in pb)


def covers(rule, domains):
    return any(site_of(h, domains) for h in hosts_of(rule))


def narrow(patterns, sites, skip):
    """The patterns that belong to a whitelisted site and not to a skipped one."""
    return [p for p in patterns
            if site_of(pattern_host(p), sites) and not site_of(pattern_host(p), skip)]


# --------------------------------------------------------------------------
# Porting
# --------------------------------------------------------------------------
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# Settings that pick the page rather than shape the translation. In whitelist
# mode they are written as plain values (they replace what 1.18.1 has).
PICK_KEYS = ("matches", "selectorMatches")


def strip_unsupported(obj, version, tokens, dropped, path=""):
    if isinstance(obj, list):
        return [strip_unsupported(x, version, tokens, dropped, path) for x in obj]
    if not isinstance(obj, dict):
        return obj
    out = {}
    for k, v in obj.items():
        p = split_key(k)
        name = p[1] if p[0] == "rich" and len(p) > 2 else p[0]
        ver = p[-1]
        if ver and re.match(r"^\d+(\.\d+)*$", ver) and vt(ver) > vt(version):
            dropped.append(path + k + "   (for engine >= %s)" % ver)
            continue
        if IDENT.match(name) and name not in tokens:
            dropped.append(path + k + "   (not in the old engine)")
            continue
        out[k] = strip_unsupported(v, version, tokens, dropped, path + k + "/")
    return out


def _str_list(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def _norm(d):
    out = {}
    for k, v in d.items():
        if v in ([], {}):
            continue
        if _str_list(v):
            v = sorted(set(v))  # selector lists are sets to the engine
        out[k] = v
    return out


def page_rule(general, version, *rules):
    """What a page gets: rules merged at config time (from generalRule), then
    merged onto generalRule again when the page picks the rule."""
    return resolve(general, version, resolve(general, version, *rules))


def customised_general(general):
    """generalRule with typical changes a user makes in Options, used to check
    that generated rules keep them."""
    g = copy.deepcopy(general)
    user = {"subtitleRule.add": {"autoEnableSubtitle": True, "youtubeAutoEnableSubtitle": True},
            "injectedCss.add": [".imt-check-user-css{color:red}"],
            "imageRule.add": {"imt_check_user_setting": True},
            "excludeSelectors.add": [".imt-check-user-exclude"],
            "imt_check_user_scalar": "user value"}
    return merge_into(user, g, "999.0.0")


def user_markers(rule):
    sub = rule.get("subtitleRule") or {}
    marks = set()
    if sub.get("autoEnableSubtitle") is True:
        marks.add("subtitle switch")
    if sub.get("youtubeAutoEnableSubtitle") is True:
        marks.add("YouTube subtitle switch")
    if ".imt-check-user-css{color:red}" in (rule.get("injectedCss") or []):
        marks.add("Edit Injected CSS")
    if (rule.get("imageRule") or {}).get("imt_check_user_setting") is True:
        marks.add("image setting")
    if ".imt-check-user-exclude" in (rule.get("excludeSelectors") or []):
        marks.add("own exclusions")
    if rule.get("imt_check_user_scalar") == "user value":
        marks.add("plain setting")
    return marks


def clean_rule(new, version, tokens):
    """The newer rule with settings 1.18.1 can't read taken out, and our own
    fixes applied."""
    rid = new["id"]
    dropped = []
    clean = strip_unsupported(new, version, tokens, dropped, "")
    for k, drop in RULE_PATCHES.get(rid, {}).items():
        if isinstance(clean.get(k), list):
            clean[k] = [x for x in clean[k] if x not in drop]
    for k, extra in RULE_ADDITIONS.get(rid, {}).items():
        key = k if isinstance(clean.get(k), list) else k + ".add"
        clean[key] = list(clean.get(key) or []) + [x for x in extra if x not in (clean.get(key) or [])]
    return clean, dropped


def delta(general, cur, tgt, plain=()):
    """The smallest user rule (without id) that turns resolved rule `cur` into
    resolved rule `tgt`. Settings named in `plain` are written as full values."""
    user = {}
    for k in sorted(set(cur) | set(tgt)):
        if k == "id" or (k in tgt and cur.get(k) == tgt[k]):
            continue
        if k.startswith("rich.") or k in plain:
            user[k] = tgt.get(k, [] if isinstance(cur.get(k), list) else {})
            continue
        before, after = cur.get(k), tgt.get(k)
        # Write changes as .add/.remove deltas, never as full values, so
        # whatever you changed in your own generalRule (subtitle switches,
        # Edit Injected CSS, image settings ...) still applies.
        if k in general and after == general[k] and not isinstance(after, (list, dict)):
            user[k + ".remove"] = True          # back to inheriting your setting
        elif k not in tgt:                     # gone in the new rule
            user[k + ".remove"] = before if isinstance(before, list) else True
        elif _str_list(after) and _str_list(before):     # selector sets
            add = [x for x in after if x not in before]
            rem = [x for x in before if x not in after]
            if add:
                user[k + ".add"] = add
            if rem:
                user[k + ".remove"] = rem
        elif isinstance(after, dict) and isinstance(before, dict):
            add = {s: v for s, v in after.items() if before.get(s, _UNSET) != v}
            rem = {s: True for s in before if s not in after}
            if add:
                user[k + ".add"] = add
            if rem:
                user[k + ".remove"] = rem
        else:
            user[k] = after
    return user


def analyse(general, old_rules, new_rules, version, tokens, skip):
    """One entry per newer rule (in the newer file's order) that isn't skipped:
    what changed compared to 1.18.1."""
    old = {r["id"]: r for r in old_rules if isinstance(r, dict) and "id" in r}
    new_ids = {r.get("id") for r in new_rules if isinstance(r, dict)}
    out = []
    for new in new_rules:
        if not isinstance(new, dict) or "id" not in new:
            continue
        if skip and covers(new, skip):  # left out: its 1.18.1 built-in stays in effect
            continue
        rid = new["id"]
        clean, dropped = clean_rule(new, version, tokens)
        info = {"id": rid, "clean": clean, "dropped": dropped, "old": old.get(rid),
                "patterns": rule_patterns(resolve(general, version, clean))}
        if rid not in old:
            if rid in ID_FIXES and ID_FIXES[rid] not in old and ID_FIXES[rid] not in new_ids:
                rid = info["id"] = clean["id"] = ID_FIXES[rid]
            info["kind"] = "new rule"
        else:
            cur = resolve(general, version, old[rid])
            tgt = resolve(general, version, clean)
            info["kind"] = "updated" if delta(general, cur, tgt) else "unchanged"
        out.append(info)
    return out


def narrowed(general, version, info, pick):
    """The newer rule itself, narrowed to the patterns in `pick` (it then also
    stops matching by page content)."""
    clean, old = info["clean"], info["old"]
    tgt_rule = copy.deepcopy(clean)
    for k in list(tgt_rule):
        if split_key(k)[0] in PICK_KEYS:
            del tgt_rule[k]
    tgt_rule["matches"] = list(pick)
    if resolve(general, version, *([old] if old else []), clean).get("selectorMatches"):
        tgt_rule["selectorMatches"] = []
    return tgt_rule


def build(general, version, info, pick):
    """The user rule for one analysed rule, narrowed to the patterns in `pick`.
    Returns (rule, merge check ok)."""
    clean, old = info["clean"], info["old"]
    tgt_rule = narrowed(general, version, info, pick)
    if old is None:
        user = tgt_rule
        if user["matches"] == rule_patterns(clean):
            user["matches"] = clean["matches"]   # not narrowed: keep its own form
        actual = page_rule(general, version, user)
    else:
        user = {"id": info["id"]}
        user.update(delta(general, resolve(general, version, old),
                          resolve(general, version, tgt_rule), PICK_KEYS))
        actual = page_rule(general, version, old, user)
    expected = page_rule(general, version, tgt_rule)
    ok = _norm(actual) == _norm(expected) and \
        sorted(set(rule_patterns(actual))) == sorted(set(pick)) and \
        not actual.get("selectorMatches")
    if old is not None:
        # Your own Options settings: whatever stock 1.18.1 respects on this
        # site must still be respected.
        cg = customised_general(general)
        kept = user_markers(page_rule(cg, version, old, user))
        needed = user_markers(page_rule(cg, version, tgt_rule)) & \
            user_markers(page_rule(cg, version, old))
        ok = ok and needed <= kept
    return user, ok


def one_entry_per_setting(general, version, rule):
    """The same rule with several entries for one setting ("subtitleRule.add",
    "subtitleRule.add_v.[1.17.3]") folded into one where possible.

    When an Edit User Rules entry has the same id as a rule in the config,
    1.18.1 (function pC) merges each entry of the config's rule onto
    generalRule instead of onto the entries before it, so only the last one
    survives. X's rule lost subtitleRule.type that way."""
    groups = {}
    for k in rule:
        if split_key(k)[0] not in ("rich", "id"):
            groups.setdefault(split_key(k)[0], []).append(k)
    out = copy.deepcopy(rule)
    for name, keys in groups.items():
        if len(keys) < 2:
            continue
        cur = {name: general[name]} if name in general else {}
        folded = delta(general, cur, resolve(cur, version, {k: rule[k] for k in keys}))
        if len(folded) > 1:
            continue                                # needs both .add and .remove
        for k in keys:
            del out[k]
        out.update(folded)
    if page_rule(general, version, out) != page_rule(general, version, rule) and \
            _norm(page_rule(general, version, out)) != _norm(page_rule(general, version, rule)):
        raise AssertionError("folding changed rule %s" % rule["id"])
    return out


def build_feed(config, rules, updated_at):
    """The file 1.18.1 downloads: its own built-in config, with `rules` in front
    of the built-in list. The feed replaces the built-in config as a whole, so
    it has to be complete.

    A built-in rule that also has a newer version stays behind it, for the sites
    outside the whitelist, under the id "<id>@1.18.1". 1.18.1 merges an Edit
    User Rules entry onto the *last* rule with the same id, so with two rules
    called "twitter" your own X changes would land on the old one."""
    ids = {r["id"] for r in rules}
    feed = copy.deepcopy(config)
    for r in feed["rules"]:
        if r.get("id") in ids:
            r["id"] += "@1.18.1"
    feed["rules"] = copy.deepcopy(rules) + feed["rules"]
    feed["buildinConfigUpdatedAt"] = updated_at     # 1.18.1 only takes a newer date
    return feed


def is_manga(rule):
    """A manga / comic reader rule (translates text in the page's pictures)."""
    return any(split_key(k)[0] == "imageRule" and isinstance(v, dict) and v.get("type") == "manga"
               for k, v in rule.items())


def select(infos, old_rules, sites, skip, manga=False):
    """Whitelist mode: which rules to write. Returns {index: (role, patterns)},
    role being "changed" or "order guard". Manga reader rules are left out
    unless `manga` (they keep their 1.18.1 version)."""
    old_pos = {r["id"]: i for i, r in enumerate(old_rules) if isinstance(r, dict) and "id" in r}
    pick = {i: ([] if is_manga(f["clean"]) and not manga else narrow(f["patterns"], sites, skip))
            for i, f in enumerate(infos)}
    on_list = [i for i in range(len(infos)) if pick[i]]
    chosen = {i: "changed" for i in on_list if infos[i]["kind"] != "unchanged"}
    # Unchanged rules for the same pages whose order differs between versions.
    plain = [i for i in on_list if i not in chosen and infos[i]["id"] in old_pos]
    for a in plain:
        for b in plain:
            if a < b and old_pos[infos[a]["id"]] > old_pos[infos[b]["id"]] and \
                    patterns_overlap(pick[a], pick[b]):
                chosen[a] = chosen[b] = "order guard"
    # The engine uses the first rule that matches, and written rules go in front
    # of all built-in ones. A rule that comes before a written one in the newer
    # order, for the same pages, must come along to stay in front of it.
    grew = True
    while grew:
        grew = False
        for i in on_list:
            if i in chosen:
                continue
            if any(j > i and patterns_overlap(pick[i], pick[j]) for j in chosen):
                chosen[i] = "order guard"
                grew = True
    return {i: (role, pick[i]) for i, role in chosen.items()}


def still_in_old(infos, old_rules, sites, skip, written):
    """Whitelisted pages where a 1.18.1 built-in rule still applies but the
    newer version dropped that rule (or that site from it). A user rule can't
    switch a built-in rule off; one written for the same site goes in front of
    it, so those sites are left out here."""
    newer = {f["id"]: f["patterns"] for f in infos}
    notes = []
    for r in old_rules:
        if not isinstance(r, dict) or "id" not in r:
            continue
        mine = [p for p in narrow(rule_patterns(r), sites, skip)
                if not patterns_overlap([p], written)]
        if r["id"] not in newer:
            if mine:
                notes.append((r["id"], "rule removed upstream", mine))
            continue
        gone = [p for p in mine if p not in newer[r["id"]]]
        if gone:
            notes.append((r["id"], "pattern removed upstream", gone))
    return notes


def read_sites_file(path):
    out = []
    with open(os.path.expanduser(path), encoding="utf-8") as f:
        for line in f:
            line = line.split("#", 1)[0].strip().lower()
            if line:
                out.append(_bare_domain(line))
    return out


def _bare_domain(d):
    d = re.sub(r"^[a-z]+://", "", d.strip().lower()).split("/")[0].split(":")[0]
    return d[4:] if d.startswith("www.") else d


def _short(patterns, n=3):
    hosts = []
    for p in patterns:
        h = pattern_host(p)
        if h not in hosts:
            hosts.append(h)
    return ", ".join(hosts[:n]) + (" ... (%d)" % len(hosts) if len(hosts) > n else "")


def main():
    ap = argparse.ArgumentParser(
        description="Port newer Immersive Translate site rules to the 1.18.1 engine "
                    "as 'Edit User Rules' JSON, for the sites on a whitelist.",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("Examples", 1)[1])
    ap.add_argument("--ext-dir", required=True,
                    help="unpacked 1.18.1 extension folder (has manifest.json, content_script.js)")
    ap.add_argument("--userscript", default=DEFAULT_URL,
                    help="newer immersive-translate.user.js: local path or URL "
                         "(default: latest GitHub release)")
    ap.add_argument("--add", "--site", dest="add", action="append", metavar="DOMAIN",
                    help="add a site to the whitelist (repeat it); subdomains are included. "
                         "Nothing outside the whitelist is ever written")
    ap.add_argument("--sites-file", metavar="FILE",
                    help="use the domains in FILE (one per line, # comments) instead of the "
                         "built-in whitelist; --add and --skip still apply")
    ap.add_argument("--skip", action="append", metavar="DOMAIN",
                    help="take this site out (repeat it); it keeps its 1.18.1 rules. "
                         "Always left out: " + ", ".join(DEFAULT_SKIP))
    ap.add_argument("--manga", action="store_true",
                    help="also write manga / comic reader rules for whitelisted sites "
                         "(left out by default, e.g. comic.naver.com, manga.bilibili.com)")
    ap.add_argument("--list", action="store_true",
                    help="only show what would be written, per rule and per site; write no file")
    ap.add_argument("--show-sites", action="store_true",
                    help="print the whitelist in use and exit (needs no other input)")
    ap.add_argument("--keep", metavar="FILE",
                    help="JSON array of your own rules to put first in the output "
                         "(entries with an id the script generates are left out)")
    ap.add_argument("-o", "--output",
                    help="output file (default: rules-<date>_<time>.json)")
    ap.add_argument("--feed", metavar="FILE",
                    help="write a complete rule feed (default_config.json) for a 1.18.1 patched "
                         "with patch_feed_url.py, instead of the Edit User Rules array")
    ap.add_argument("-q", "--quiet", action="store_true", help="don't list dropped settings")
    a = ap.parse_args()
    if a.feed and (a.keep or a.output):
        ap.error("--feed can't be combined with --keep or -o: your own rules stay in Edit User "
                 "Rules, which still goes in front of the feed")

    skip_extra = [_bare_domain(d) for d in (a.skip or [])]
    skip = DEFAULT_SKIP + skip_extra
    base = read_sites_file(a.sites_file) if a.sites_file else list(SITES)
    sites = []
    for d in base + [_bare_domain(d) for d in (a.add or [])]:
        if d not in sites and d not in skip_extra:
            sites.append(d)
    if not sites:
        sys.exit("error: the whitelist is empty")
    if a.show_sites:
        print("%d sites (subdomains included):" % len(sites))
        for i in range(0, len(sites), 6):
            print("  " + "  ".join(sites[i:i + 6]))
        return

    if not a.output:
        a.output = datetime.datetime.now().strftime("rules-%Y-%m-%d_%H-%M-%S.json")
    version, general, old_rules, tokens = load_old_engine(a.ext_dir)
    general = merge_into(general, {}, version)
    new_version, new_rules = load_new_rules(a.userscript)
    print("old engine %s: %d built-in rules | new rules from %s: %d rules"
          % (version, len(old_rules), new_version, len(new_rules)))

    infos = analyse(general, old_rules, new_rules, version, tokens, skip)
    chosen = select(infos, old_rules, sites, skip, a.manga)
    print("whitelist: %d sites (--show-sites lists them)" % len(sites))

    out, feed_rules, report, failures = [], [], [], []
    for i in sorted(chosen):
        f = infos[i]
        role, pick = chosen[i]
        user, ok = build(general, version, f, pick)
        if not ok:
            failures.append(f["id"])
        out.append(user)
        feed_rules.append(one_entry_per_setting(general, version, narrowed(general, version, f, pick)))
        if role == "changed":
            role = f["kind"]
        report.append((f["id"], role, ok, f["dropped"], pick, len(f["patterns"]) - len(pick)))
    if not out:
        sys.exit("error: no rules to write: none of the whitelisted sites has a changed rule")

    counts = {}
    for r in report:
        counts[r[1]] = counts.get(r[1], 0) + 1
    summary = ", ".join("%d %s" % (n, k) for k, n in sorted(counts.items()))
    notes = still_in_old(infos, old_rules, sites, skip, [p for r in report for p in r[4]])
    big = len(report) > 60

    if a.list or not big:
        print("\n%-28s %-12s %-6s %s" % ("rule id", "result", "check", "sites it is written for"))
        for rid, kind, ok, _d, shown, others in report:
            extra = "  (+%d other patterns kept on 1.18.1)" % others if others else ""
            print("%-28s %-12s %-6s %s%s" % (rid, kind, "ok" if ok else "FAIL",
                                             _short(shown), extra))
    print("\n%d rules: %s | merge check: %d ok, %d mismatch"
          % (len(report), summary, len(report) - len(failures), len(failures)))

    if a.list:
        print("\nper site:")
        for d in sites:
            ids = [r[0] for r in report if any(site_of(pattern_host(p), [d]) for p in r[4])]
            has = [f["id"] for f in infos if narrow(f["patterns"], [d], skip)
                   and (a.manga or not is_manga(f["clean"]))]
            if ids:
                state = ", ".join(ids)
            elif has:
                state = "no change (keeps 1.18.1: %s)" % ", ".join(has[:3])
            else:
                state = "no site rule (general rule)"
            print("  %-22s %s" % (d, state))
    if notes:
        print("\n1.18.1 built-in rules that still apply on these sites although the newer "
              "version dropped them (a user rule can't switch them off):")
        for rid, why, pats in notes:
            print("  %-26s %s: %s" % (rid, why, _short(pats)))

    if not a.quiet:
        if big:
            agg = {}
            for _rid, _k, _ok, dropped, _s, _o in report:
                for d in dropped:
                    name = re.sub(r"\.(add|remove)(_v\.\[[^\]]*\])?", "", d.split("   (")[0])
                    agg[name.split("/")[-1]] = agg.get(name.split("/")[-1], 0) + 1
            print("\nsettings left out (the 1.18.1 engine cannot use them), by name:")
            for name, n in sorted(agg.items(), key=lambda x: (-x[1], x[0])):
                print("  %-45s x%d" % (name, n))
        else:
            print("\nsettings left out (the 1.18.1 engine cannot use them):")
            any_dropped = False
            for rid, kind, _ok, dropped, _s, _o in report:
                if kind == "order guard":
                    continue
                seen = []
                for d in dropped:
                    if d not in seen:
                        seen.append(d)
                for d in seen:
                    n = dropped.count(d)
                    print("  %s: %s%s" % (rid, d, "   x%d" % n if n > 1 else ""))
                    any_dropped = True
            if not any_dropped:
                print("  none")

    if a.list:
        print("\nNothing written (--list). Run without --list to write the file.")
        return

    if a.feed:
        if failures:
            sys.exit("error: merge check failed for: %s - feed not written" % ", ".join(failures))
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        feed = build_feed(load_old_config(a.ext_dir), feed_rules, now)
        with open(a.feed, "w", encoding="utf-8") as f:
            json.dump(feed, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print("\nwrote %s: %d rules (%d new in front, %d built in), %.0f KB, dated %s"
              % (os.path.abspath(a.feed), len(feed["rules"]), len(feed_rules),
                 len(feed["rules"]) - len(feed_rules), os.path.getsize(a.feed) / 1024, now))
        print("Publish it at the URL your patched 1.18.1 reads. It is picked up within about an hour.")
        return

    if a.keep:
        with open(os.path.expanduser(a.keep), encoding="utf-8") as f:
            kept = json.load(f)
        if not isinstance(kept, list):
            sys.exit("error: --keep file must hold a JSON array")
        ids = {r["id"] for r in out}
        kept = [r for r in kept if not (isinstance(r, dict) and r.get("id") in ids)]
        out = kept + out
        print("kept %d of your own rules (placed first)" % len(kept))

    with open(a.output, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")
    size = os.path.getsize(a.output)
    stored = len(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    print("\nwrote %s: %d rules, %.1f KB (about %.1f KB once saved by the extension)"
          % (os.path.abspath(a.output), len(out), size / 1024, stored / 1024))
    if stored > 4 * 1024 * 1024:
        print("WARNING: that is large for the extension's 10 MB local storage, which it shares "
              "with its other data. Consider leaving sites out with --skip.", file=sys.stderr)
    print("Paste its whole content into Options -> Developer -> Edit User Rules "
          "(it replaces what is there).")
    if failures:
        print("\nWARNING: merge check failed for: %s - review those entries before using them."
              % ", ".join(failures), file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
