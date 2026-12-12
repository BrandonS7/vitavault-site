#!/usr/bin/env python3
"""Check the Astra 6.3 VitaVault site copy fixes (Design Review, Dec 12, 2026).

Usage: python3 scripts/check-astra63-vv-copy.py [SITE_DIR]
Exits 0 when every check passes, 1 otherwise, and prints each failure.
"""
import json
import pathlib
import re
import sys
from html.parser import HTMLParser

site = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
failures = []


def fail(msg):
    failures.append(msg)


def read(rel):
    p = site / rel
    if not p.is_file():
        fail(f"missing file: {rel}")
        return ""
    return p.read_text(encoding="utf-8")


# Files that ship with the site. scripts/ holds this checker, so it is left out.
# Markdown files must not exist at all (check 9).
def site_files():
    for p in sorted(site.rglob("*")):
        rel = p.relative_to(site)
        if not p.is_file() or rel.parts[0] in (".git", ".wrangler", "scripts", "assets"):
            continue
        if p.suffix in (".html", ".xml", ".webmanifest", ".txt") or p.name == "_redirects":
            yield rel


html_files = [r for r in site_files() if r.suffix == ".html"]

# 1. New strings present, replaced strings gone.
NEW = {
    "index.html": [
        "Track your meds with a reminder for each dose. Check your dashboard to see how your numbers are moving.",
        "VitaVault extracts the values, organizes by date, and flags anything outside the reference range.",
        "scan or upload, and each result can have a plain-English explanation.",
        "Tap a result and AI gives a general explanation of what it measures and suggests questions to ask your doctor. It is general information, not medical advice.",
        '<strong style="color:var(--purple);">AI Insight:</strong> Your LDL is above the reference range shown. Your Vitamin D is below it. These are good results to bring to your doctor.',
        "More Apple Health metrics with full history (up to a year back on your first export)",
        '<meta name="description" content="Send your Apple Health data to a server you run, or export a file for your AI tool. Scan lab results, track medications and prep for doctor visits. No VitaVault account needed.">',
        "<h1>Your Apple Health&nbsp;data,<br><strong>for the agent you&nbsp;choose.</strong></h1>",
        "keep your complete medication list ready to share with your doctor",
        "Premium adds HRV, blood oxygen, weight, and more. Trend charts across custom date ranges.</p>",
        '<p class="lead">Send your Apple Health data to a server you run, or export a file for your AI tool. Your iPhone sends straight to your server, not through VitaVault, and it syncs when you open the app. No&nbsp;VitaVault&nbsp;account&nbsp;needed.</p>',
        '<a class="btn ghost" href="#agent">See how it works</a>',
        "<h3>Connect to your AI agent</h3>",
        "<p>Pair VitaVault with your own server by QR code or link. When you open the app, your daily Apple Health totals and blood pressure readings go straight from your iPhone to your server, not through VitaVault. The app shows where your data will go before you connect, and when it was last delivered.</p>",
        ".btn.primary { color: #fff; background: #0F766E; box-shadow: 0 4px 14px rgba(15,118,110,0.3); }",
        ".btn.primary:hover { box-shadow: 0 6px 20px rgba(15,118,110,0.4); }",
        "behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'",
    ],
    "support/index.html": [
        "Premium unlocks more Apple Health metrics, your full history in exports, and Doctor Visit Prep.",
    ],
    "guide/index.html": [
        "and get the values extracted, organized, and explained.",
        "<strong>AI extracts the values</strong>",
        "pulls out the test names, values, units, and reference ranges",
        "with a reminder for each dose.",
        "We don't keep your health data on our server, with one exception: VitaVault Cloud, an older agent sync option that is now closed to new users.",
    ],
    "lab-results/index.html": [
        "see each value with its reference range",
        "get each value organized, flagged and explained",
    ],
    "developers/index.html": [
        "behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'",
    ],
}
OLD = {
    "index.html": [
        "Track your meds, and you'll never miss a dose. Check your dashboard, and you'll actually know how you're doing.",
        "VitaVault extracts every value, organizes by date, and flags anything abnormal.",
        "scan or upload, and every value gets a clear explanation.",
        "Tap any result and AI explains what it means, whether you should be concerned, and what questions to ask your doctor.",
        "Your LDL is slightly elevated.",
        "Every health metric with full history",
        "Scan lab results, track medications, and understand your health data with AI. Beautiful dashboard",
        "<strong>finally decoded.</strong>",
        "Scan your lab results and actually understand them.",
        '<a class="btn ghost" href="#labs">See how labs work</a>',
        "rgba(13,148,136,",
        "behavior: 'smooth'",
        "<h1>Your Apple Health data,<br>",
        # r3: the h1 without the &nbsp; before "choose.".
        "<h1>Your Apple Health&nbsp;data,<br><strong>for the agent you choose.</strong></h1>",
        "keep your complete medication list ready to share with any doctor",
        "trend charts that show where you're heading",
        # r2 duplicated phrases (fixed in r2b).
        "Custom date ranges with trend charts",
    ],
    "support/index.html": ["Premium unlocks every health metric"],
    "guide/index.html": [
        "and get every value extracted, organized, and explained.",
        "<strong>AI extracts everything</strong>",
        "pulls out every test name, value, unit, and reference range",
        "with smart reminders so you never miss a dose.",
        "We don't keep your health data on any server.",
        "The one exception is VitaVault Cloud",
    ],
    "lab-results/index.html": [
        "see every value with its reference range",
        "get every value organized, flagged and explained",
    ],
    "developers/index.html": ["behavior:'smooth'"],
}
for rel, items in NEW.items():
    text = read(rel)
    for s in items:
        if s not in text:
            fail(f"{rel}: new text missing: {s[:90]}")
for rel, items in OLD.items():
    text = read(rel)
    for s in items:
        if s in text:
            fail(f"{rel}: replaced text still present: {s[:90]}")

# 2. Banned phrases, case-insensitive, in every shipped file. "supplements" in the
# medication-tracker FAQ ("You can add supplements and vitamins the same way.") is allowed:
# only "supplementation" is banned, and that does not match "supplements".
BANNED = ["spot trends", "before they become problems", "explains every number", "48+",
          "every health metric", "never miss a dose", "extracts every", "every value",
          "extracts everything", "should be concerned", "supplementation",
          # r2 duplicated phrases (r2b).
          "custom date ranges across custom date ranges", "exception: the one exception"]
for rel in site_files():
    low = (site / rel).read_text(encoding="utf-8", errors="replace").lower()
    for b in BANNED:
        if b in low:
            fail(f"{rel}: banned phrase present: {b!r}")


# 3. Agent card is the first article in div.grid.features; ghost button links to #agent.
class FeaturesParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_features = False
        self.first_article = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if tag == "div" and "grid" in classes and "features" in classes:
            self.in_features = True
        elif tag == "article" and self.in_features and self.first_article is None:
            self.first_article = a


home = read("index.html")
fp = FeaturesParser()
fp.feed(home)
if not fp.first_article or fp.first_article.get("id") != "agent":
    fail(f"index.html: first article in the features grid is not id=agent (got {fp.first_article})")
m = re.search(r'<article class="card" id="agent">(.*?)</article>', home, re.S)
if not m or "<h3>Connect to your AI agent</h3>" not in m.group(1):
    fail("index.html: agent card does not hold the 'Connect to your AI agent' heading")
if not re.search(r'<a class="btn ghost" href="#agent">', home):
    fail("index.html: hero ghost button does not link to #agent")

# 4. Unchanged from 948c67d: Cloud sentence in the Privacy first card, title, keywords.
CLOUD = ("VitaVault Cloud, the older agent sync option that stored daily summaries on our server, "
         "is closed to new users. Summaries from iPhones already connected stay stored until deleted; "
         "see the Privacy Policy.")
pm = re.search(r"<h3>Privacy first</h3>\s*<p>(.*?)</p>", home, re.S)
if not pm or CLOUD not in pm.group(1):
    fail("index.html: Cloud sentence missing or changed in the Privacy first card")
if "<title>VitaVault | Your Health, Decoded</title>" not in home:
    fail("index.html: title tag changed")
KEYWORDS = ('<meta name="keywords" content="health tracker, lab results app, medication tracker, '
            'personal health record, PHR, AI health insights, doctor visit prep, Apple Health, sleep analysis">')
if KEYWORDS not in home:
    fail("index.html: keywords meta changed")

# 5. JSON-LD blocks parse; 6. no em or en dash in HTML.
for rel in html_files:
    text = (site / rel).read_text(encoding="utf-8")
    for i, block in enumerate(re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)):
        try:
            json.loads(block)
        except json.JSONDecodeError as e:
            fail(f"{rel}: JSON-LD block {i + 1} does not parse: {e}")
    for ch, name in (("—", "em dash"), ("–", "en dash"), ("&mdash;", "em dash entity"), ("&ndash;", "en dash entity")):
        if ch in text:
            fail(f"{rel}: contains {name}")

# 7. V15 on the six pages with the teal button.
GRADIENT = "linear-gradient(135deg, var(--teal-light), var(--teal))"
REDUCED = "@media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }"
for rel in ["index.html", "lab-results/index.html", "medication-tracker/index.html",
            "health-records/index.html", "guide/index.html", "developers/index.html"]:
    text = read(rel)
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        if ".btn" in sel and GRADIENT in body:
            fail(f"{rel}: button rule {sel.strip()} still uses the teal gradient")
    btn_rules = [(s, b) for s, b in re.findall(r"([^{}]+)\{([^{}]*)\}", text)
                 if re.search(r"\.btn(\.primary)?\s*$", s.strip()) and "color: #fff" in b]
    if not btn_rules or not all("background: #0F766E" in b for _, b in btn_rules):
        fail(f"{rel}: white-text teal button rule does not use background #0F766E")
    if "rgba(15,118,110,0.4)" not in text:
        fail(f"{rel}: hover shadow rgba(15,118,110,0.4) missing")
    if REDUCED not in text:
        fail(f"{rel}: reduced-motion rule missing")
if not re.search(r"\.badge \{[^}]*color: #0F766E;", home):
    fail("index.html: .badge text color is not #0F766E")

# 8. Design Review r1: RECOMMENDED pill is solid #0F766E, not the gradient.
pill = re.search(r"\.price-card\.pop::before \{([^{}]*)\}", home)
if not pill:
    fail("index.html: .price-card.pop::before rule missing")
else:
    if "background: #0F766E;" not in pill.group(1):
        fail("index.html: RECOMMENDED pill does not use background: #0F766E")
    if "linear-gradient" in pill.group(1):
        fail("index.html: RECOMMENDED pill still uses a gradient")

# 9. Internal docs are not served: SPEC.md, REDESIGN.md and every other *.md are gone.
for name in ("SPEC.md", "REDESIGN.md"):
    if (site / name).exists():
        fail(f"{name} is still present")
md_files = [str(p.relative_to(site)) for p in site.rglob("*.md") if ".git" not in p.relative_to(site).parts]
if md_files:
    fail(f"markdown files present: {', '.join(sorted(md_files))}")

# 10. No dot paths are served (Design Review r2): .wrangler/cache/pages.json was public.
# Only .well-known (apple-app-site-association), .gitignore and .nojekyll are allowed.
# The .git folder (or .git file in a worktree) at the top is left out.
ALLOWED_DOT = {".well-known", ".gitignore", ".nojekyll"}
dot_paths = []
for p in site.rglob("*"):
    parts = p.relative_to(site).parts
    if parts[0] == ".git":
        continue
    if any(x.startswith(".") and x not in ALLOWED_DOT for x in parts):
        dot_paths.append(str(p.relative_to(site)))
if dot_paths:
    fail(f"dot paths present: {', '.join(sorted(dot_paths))}")

if failures:
    print(f"FAIL: {len(failures)} problem(s) in {site}")
    for f in failures:
        print("  - " + f)
    sys.exit(1)
print(f"PASS: all Astra 6.3 VitaVault copy checks passed in {site} ({len(html_files)} HTML files)")
