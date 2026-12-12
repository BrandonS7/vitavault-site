#!/usr/bin/env python3
"""Stage ONLY the public VitaVault website into a clean directory for Cloudflare Pages.

Why: the Pages project builds from the repo root and publishes every file it is
handed. After a push to main, /.gitignore and /scripts/*.py were downloadable.
The Pages build now runs this script and publishes dist/ instead.

Rules:
  * Source is the committed tree (git HEAD). Untracked and uncommitted files
    can never be published.
  * A file ships only if it matches the allowlist below. Everything else is
    skipped and listed, so a new kind of file has to be allowed on purpose.
  * After staging, the destination is checked again with the same allowlist,
    and index.html must be present.

Usage:  python3 scripts/stage-public.py [DEST_DIR]
        DEST_DIR defaults to dist/ at the repo root. That default folder is
        cleared and recreated if it has files. Any other DEST_DIR must be
        empty or absent (exit 2 otherwise).
"""
import io
import os
import shutil
import subprocess
import sys
import tarfile

PUBLIC_EXT = {".html", ".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".gif",
              ".svg", ".ico", ".avif", ".woff", ".woff2", ".ttf", ".otf"}
# Exact root-level files that are public on purpose.
PUBLIC_ROOT_FILES = {
    "robots.txt", "sitemap.xml", "site.webmanifest",
    "_headers", "_redirects",  # Cloudflare Pages config
}
# Never public, whatever folder they are in (checked before everything else).
PRIVATE_EXT = {".md", ".markdown", ".log", ".py", ".sh", ".yml", ".yaml"}
PRIVATE_DIRS = {"scripts"}
# The only dot folder that is public: it holds apple-app-site-association,
# which has no extension, so any file in it is allowed.
WELL_KNOWN = ".well-known"


def allowed(path):
    parts = path.split("/")
    if parts[0] in PRIVATE_DIRS:
        return False
    if os.path.splitext(path)[1].lower() in PRIVATE_EXT:
        return False
    if parts[0] == WELL_KNOWN:
        return len(parts) > 1 and not any(p.startswith(".") for p in parts[1:])
    if any(p.startswith(".") for p in parts):
        return False
    if len(parts) == 1 and path in PUBLIC_ROOT_FILES:
        return True
    return os.path.splitext(path)[1].lower() in PUBLIC_EXT


def verify(dest):
    """Walk the staged folder and return a list of problems (empty when clean)."""
    problems = []
    for root, dirs, files in os.walk(dest):
        dirs.sort()
        for name in sorted(files):
            rel = os.path.relpath(os.path.join(root, name), dest).replace(os.sep, "/")
            if not allowed(rel):
                problems.append(f"not allowed: {rel}")
    if not os.path.isfile(os.path.join(dest, "index.html")):
        problems.append("index.html is missing")
    return problems


def main(argv):
    if len(argv) > 1:
        print(__doc__, file=sys.stderr)
        return 2
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    default_dest = os.path.join(repo, "dist")
    dest = os.path.abspath(argv[0]) if argv else default_dest
    if os.path.exists(dest):
        if not os.path.isdir(dest):
            print(f"stage-public: {dest} exists and is not a folder", file=sys.stderr)
            return 2
        if os.listdir(dest):
            if os.path.realpath(dest) == os.path.realpath(default_dest) and not os.path.islink(dest):
                shutil.rmtree(dest)  # only ever the repo's own dist/
            else:
                print(f"stage-public: {dest} is not empty", file=sys.stderr)
                return 2
    files = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "--name-only", "-z", "HEAD"],
                           check=True, capture_output=True).stdout.decode().split("\0")
    files = [f for f in files if f]
    keep = [f for f in files if allowed(f)]
    skip = sorted(set(files) - set(keep))
    os.makedirs(dest, exist_ok=True)
    if keep:
        tar = subprocess.run(["git", "-C", repo, "archive", "--format=tar", "HEAD", "--"] + keep,
                             check=True, capture_output=True).stdout
        with tarfile.open(fileobj=io.BytesIO(tar)) as tf:
            try:
                tf.extractall(dest, filter="data")
            except TypeError:  # Python without tarfile filters
                tf.extractall(dest)
    print(f"stage-public: staged {len(keep)} public files from HEAD into {dest}")
    print(f"stage-public: kept private ({len(skip)}): " + ", ".join(skip))
    problems = verify(dest)
    if problems:
        for p in problems:
            print(f"stage-public: FATAL: {p}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
