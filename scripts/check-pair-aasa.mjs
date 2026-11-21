#!/usr/bin/env node
// Checks the pairing universal-link files (item 256): the AASA file, its _headers rule and the
// static /pair fallback page. No dependencies. Run from anywhere: node scripts/check-pair-aasa.mjs
// The app branch's copy of the AASA is read from APP_AASA, or the default path below.
import { readFileSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const appAasaPath = process.env.APP_AASA ||
  "/data/projects/vv-wt-pairing220/docs/universal-links/apple-app-site-association";
const aasaPath = join(root, ".well-known/apple-app-site-association");
const headersPath = join(root, "_headers");
const pagePath = join(root, "pair/index.html");
const added = [aasaPath, headersPath, pagePath, fileURLToPath(import.meta.url)];

const failures = [];
const check = (ok, msg) => { console.log(`${ok ? "PASS" : "FAIL"}  ${msg}`); if (!ok) failures.push(msg); };
const read = (p) => (existsSync(p) ? readFileSync(p) : null);

// AASA
const aasa = read(aasaPath);
check(aasa !== null, ".well-known/apple-app-site-association exists");
let doc = null;
try { doc = JSON.parse(aasa.toString("utf8")); } catch { /* reported below */ }
check(doc !== null, "AASA parses as JSON");
const appAasa = read(appAasaPath);
check(appAasa !== null, `app branch AASA found at ${appAasaPath}`);
check(aasa !== null && appAasa !== null && aasa.equals(appAasa), "AASA is byte-identical to the app branch document");
const details = doc?.applinks?.details ?? [];
const entry = details.find((d) => (d.appIDs ?? []).includes("4RX772R5N9.com.starboard.healthexport"));
check(!!entry, "AASA lists appID 4RX772R5N9.com.starboard.healthexport");
const paths = (entry?.components ?? []).map((c) => c["/"]);
check(paths.includes("/pair") && paths.includes("/pair/"), "AASA components include /pair and /pair/");

// _headers: the exact path line, followed by an indented Content-Type: application/json line
const headers = read(headersPath)?.toString("utf8") ?? "";
const blocks = headers.split(/\n(?=\S)/);
const aasaBlock = blocks.find((b) => b.split("\n")[0].trim() === "/.well-known/apple-app-site-association");
check(!!aasaBlock && /^\s+Content-Type:\s*application\/json\s*$/im.test(aasaBlock),
  "_headers sets Content-Type: application/json for /.well-known/apple-app-site-association");

// /pair page
const page = read(pagePath)?.toString("utf8");
check(page != null, "pair/index.html exists");
const p = page ?? "";
check(/<meta\s+name="robots"\s+content="[^"]*noindex/i.test(p), "pair/index.html has meta robots noindex");
check(!/<script/i.test(p), "pair/index.html has no <script");
check(!/location/i.test(p), 'pair/index.html does not contain "location"');
// App Store URL: same host, path, app id, pt and mt as the home Download buttons, but ct=web_pair.
// Parsed with URL so the check compares fields rather than one exact string.
const storeUrls = (html) => [...html.matchAll(/https:\/\/apps\.apple\.com\/[^"']+/g)]
  .map((m) => new URL(m[0].replace(/&amp;/g, "&")));
const index = read(join(root, "index.html"))?.toString("utf8") ?? "";
const homeUrl = storeUrls(index)[0];
check(!!homeUrl && homeUrl.searchParams.get("ct") === "web_home", `index.html App Store URL keeps ct=web_home (${homeUrl?.href})`);
const pairUrls = storeUrls(p);
check(pairUrls.length === 1, `pair/index.html has exactly one App Store URL (found ${pairUrls.length})`);
const pairUrl = pairUrls[0];
check(!!homeUrl && !!pairUrl && pairUrl.host === homeUrl.host && pairUrl.pathname === homeUrl.pathname,
  `pair App Store URL has the same host and path as index.html (${pairUrl?.host}${pairUrl?.pathname})`);
check(pairUrl?.pathname === "/app/apple-store/id6759207298", "pair App Store URL uses app id 6759207298");
check(pairUrl?.searchParams.get("pt") === "128444210", "pair App Store URL has pt=128444210");
check(pairUrl?.searchParams.get("mt") === "8", "pair App Store URL has mt=8");
check(pairUrl?.searchParams.get("ct") === "web_pair", "pair App Store URL has ct=web_pair (not web_home)");
check(p.includes("ct=web_pair") && !p.includes("ct=web_home"), "pair/index.html contains ct=web_pair and no ct=web_home");

// Design Review r2 requirements
const css = (p.match(/<style>([\s\S]*?)<\/style>/) ?? [])[1] ?? "";
const rule = (sel) => (css.match(new RegExp(`(?:^|[}\\s])${sel}\\s*\\{([^}]*)\\}`)) ?? [])[1] ?? "";
const h1 = rule("h1");
check(/(?:^|;)\s*line-height\s*:\s*1\.15\s*(?:;|$)/.test(h1), "h1 has line-height 1.15");
check(/(?:^|;)\s*margin-bottom\s*:\s*0\.75rem\s*(?:;|$)/.test(h1), "h1 has margin-bottom 0.75rem");
check(/#0F766E/i.test(p), "pair/index.html uses #0F766E");
check(!/#0D9488/i.test(p), "pair/index.html has no #0D9488");
const storeTag = (p.match(/<a\b[^>]*href="https:\/\/apps\.apple\.com\/[^"]*"[^>]*>[\s\S]*?<\/a>/) ?? [])[0] ?? "";
const storeClass = (storeTag.match(/class="([^"]+)"/) ?? [])[1]?.split(/\s+/)[0] ?? "";
check(!!storeClass, `App Store control is an <a> with a class (${storeClass})`);
const storeRule = storeClass ? rule(`\\.${storeClass}`) : "";
check(/min-height\s*:\s*48px/.test(storeRule), "App Store control has min-height 48px");
check(/background(?:-color)?\s*:\s*#0F766E/i.test(storeRule), "App Store control background is #0F766E");
check(/(?:^|;)\s*color\s*:\s*#(?:fff|ffffff)\b/i.test(storeRule), "App Store control text is white");
check(/border-radius\s*:\s*12px/.test(storeRule), "App Store control has 12px radius");
check(/>\s*Get VitaVault on the App Store\s*<\/a>/.test(storeTag), 'App Store control label is "Get VitaVault on the App Store"');
check(!/>\s*App Store\s*<\/a>/.test(p), 'no plain inline "App Store" text link');
check(/<img\b[^>]*src="\/assets\/favicons\/logo-64\.png"/.test(p), "pair/index.html shows /assets/favicons/logo-64.png");
check(existsSync(join(root, "assets/favicons/logo-64.png")), "assets/favicons/logo-64.png exists");

// AASA and _headers must stay byte-identical to the committed item 256 base (a2d0004).
const BASE = "a2d0004";
for (const rel of [".well-known/apple-app-site-association", "_headers"]) {
  let committed = null;
  try { committed = execFileSync("git", ["-C", root, "show", `${BASE}:${rel}`]); } catch { /* reported below */ }
  const now = read(join(root, rel));
  check(committed !== null && now !== null && committed.equals(now), `${rel} is byte-identical to ${BASE}`);
}

// sitemap
const sitemap = read(join(root, "sitemap.xml"))?.toString("utf8") ?? "";
check(!/\/pair/.test(sitemap), "sitemap.xml has no /pair");

// No em dash in any added file
for (const f of added) {
  const t = read(f)?.toString("utf8") ?? "";
  check(!t.includes(String.fromCharCode(0x2014)), `no U+2014 in ${f.slice(root.length + 1)}`);
}

if (failures.length) { console.log(`\n${failures.length} check(s) failed`); process.exit(1); }
console.log("\nAll checks passed");
