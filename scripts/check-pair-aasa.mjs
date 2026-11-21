#!/usr/bin/env node
// Checks the pairing universal-link files (item 256): the AASA file, its _headers rule and the
// static /pair fallback page. No dependencies. Run from anywhere: node scripts/check-pair-aasa.mjs
// The app branch's copy of the AASA is read from APP_AASA, or the default path below.
import { readFileSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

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
const index = read(join(root, "index.html"))?.toString("utf8") ?? "";
const storeUrl = (index.match(/https:\/\/apps\.apple\.com\/[^"']+/) ?? [])[0];
check(!!storeUrl, `index.html has an App Store URL (${storeUrl})`);
check(!!storeUrl && p.includes(storeUrl), "pair/index.html uses the same App Store URL as index.html");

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
