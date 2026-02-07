#!/usr/bin/env python3
"""
Sync wiki pages between local files and a MediaWiki site (e.g. wiki.resonite.com).

Sync commands: pull (download), push (upload), sync (pull then push).
Page list: add/remove/list target pages and push-forbidden entries in wiki_pages.json.

Configuration: .env (WIKI_HOST, WIKI_USER, WIKI_PASSWORD, WIKI_ROOT, WIKI_PAGES_FILE).
Page list: wiki_pages.json (target_pages, push_forbidden).
"""

import argparse
import difflib
import json
import os
import sys

import mwclient
from dotenv import load_dotenv

load_dotenv()

# --- Config (from .env) ---
WIKI_HOST = os.environ.get("WIKI_HOST", "wiki.resonite.com")
WIKI_PATH = os.environ.get("WIKI_PATH", "/")
WIKI_USER = os.environ.get("WIKI_USER", "")
WIKI_PASSWORD = os.environ.get("WIKI_PASSWORD", "")
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PAGES_FILE = os.path.join(
    _SCRIPT_DIR,
    os.environ.get("WIKI_PAGES_FILE", "wiki_pages.json"),
)
ROOT = os.path.join(_SCRIPT_DIR, os.environ.get("WIKI_ROOT", "wiki"))


# --- Config file (wiki_pages.json) ---


def load_config() -> dict:
    """Load wiki_pages.json. Raises if file missing or invalid."""
    if not os.path.isfile(PAGES_FILE):
        sys.exit(f"Config not found: {PAGES_FILE}")
    with open(PAGES_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    if "target_pages" not in data:
        sys.exit(f"Config must contain 'target_pages': {PAGES_FILE}")
    data.setdefault("push_forbidden", [])
    return data


def save_config(data: dict) -> None:
    """Write wiki_pages.json, keeping list order and default keys."""
    with open(PAGES_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {
                "target_pages": data["target_pages"],
                "push_forbidden": data.get("push_forbidden", []),
            },
            f,
            indent=2,
        )
    print(f"Updated {PAGES_FILE}")


def get_target_pages() -> list[str]:
    return load_config()["target_pages"]


def get_push_forbidden() -> frozenset[str]:
    return frozenset(load_config().get("push_forbidden", []))


# --- Page list commands ---


def cmd_pages_list() -> None:
    """List all target pages."""
    pages = load_config()["target_pages"]
    if not pages:
        print("No target pages.")
        return
    for p in pages:
        print(p)


def cmd_pages_add(title: str) -> None:
    """Add a page to target_pages if not already present."""
    data = load_config()
    if title in data["target_pages"]:
        print(f"Already in target_pages: {title}")
        return
    data["target_pages"].append(title)
    save_config(data)
    print(f"Added to target_pages: {title}")


def cmd_pages_remove(title: str) -> None:
    """Remove a page from target_pages."""
    data = load_config()
    if title not in data["target_pages"]:
        print(f"Not in target_pages: {title}")
        return
    data["target_pages"].remove(title)
    save_config(data)
    print(f"Removed from target_pages: {title}")


def cmd_forbidden_list() -> None:
    """List all push-forbidden pages."""
    forbidden = load_config().get("push_forbidden", [])
    if not forbidden:
        print("No push-forbidden pages.")
        return
    for p in forbidden:
        print(p)


def cmd_forbidden_add(title: str) -> None:
    """Add a page to push_forbidden (pull-only, never push)."""
    data = load_config()
    data.setdefault("push_forbidden", [])
    if title in data["push_forbidden"]:
        print(f"Already push-forbidden: {title}")
        return
    data["push_forbidden"].append(title)
    save_config(data)
    print(f"Added to push_forbidden: {title}")


def cmd_forbidden_remove(title: str) -> None:
    """Remove a page from push_forbidden."""
    data = load_config()
    forbidden = data.get("push_forbidden", [])
    if title not in forbidden:
        print(f"Not in push_forbidden: {title}")
        return
    data["push_forbidden"].remove(title)
    save_config(data)
    print(f"Removed from push_forbidden: {title}")


def cmd_discover(dry_run: bool = False) -> None:
    """Scan the local wiki directory for .mediawiki and .css files; add any new pages to target_pages."""
    data = load_config()
    current = set(data["target_pages"])
    found = discover_local_pages()
    to_add = [t for t in found if t not in current]
    if not to_add:
        print("No new local pages to add. All discovered pages are already in target_pages.")
        return
    if dry_run:
        print(f"[dry run] Would add {len(to_add)} page(s) to target_pages:")
        for t in to_add:
            print(f"  {t}")
        return
    data["target_pages"] = list(data["target_pages"]) + sorted(to_add)
    save_config(data)
    print(f"Added {len(to_add)} page(s) to target_pages:")
    for t in sorted(to_add):
        print(f"  {t}")


# --- Sync helpers ---


def normalize_content(text: str) -> str:
    """Normalize for comparison so wiki vs local don't differ only by newlines."""
    if not text:
        return ""
    return text.replace("\r\n", "\n").replace("\r", "\n").rstrip() + "\n"


def title_to_local_path(title: str) -> str:
    """Convert wiki page title to local file path."""
    path = title.replace(":", os.sep, 1)
    if title.endswith(".css"):
        return os.path.join(ROOT, path)
    return os.path.join(ROOT, path + ".mediawiki")


# First path segment = known namespace name (then we use ":" in title). Main/other use "/".
_NAMESPACE_FIRST_SEGMENTS = frozenset(
    {"Template", "Category", "MediaWiki", "File", "Image", "User", "User_talk", "Help", "Project", "Talk", "Wikipedia"}
)


def local_path_to_title(full_path: str) -> str | None:
    """Convert a local file path under ROOT to a wiki page title, or None if not a synced file."""
    try:
        rel = os.path.relpath(full_path, ROOT)
    except ValueError:
        return None
    if rel.startswith("..") or os.path.isabs(rel):
        return None
    parts = rel.split(os.sep)
    if not parts:
        return None
    if rel.endswith(".mediawiki"):
        title_path = rel[:-10]  # strip .mediawiki
    elif rel.endswith(".css"):
        title_path = rel
    else:
        return None
    # First segment namespace? Then "Namespace:Rest"
    segs = title_path.split(os.sep)
    if segs[0] in _NAMESPACE_FIRST_SEGMENTS and len(segs) > 1:
        title = segs[0] + ":" + os.sep.join(segs[1:]).replace(os.sep, "/")
    else:
        title = title_path.replace(os.sep, "/")
    return title


def discover_local_pages() -> list[str]:
    """Walk ROOT for .mediawiki and .css files; return list of corresponding wiki titles."""
    titles: list[str] = []
    if not os.path.isdir(ROOT):
        return titles
    for dirpath, _dirnames, filenames in os.walk(ROOT, topdown=True):
        for name in filenames:
            if name.endswith(".mediawiki") or name.endswith(".css"):
                full = os.path.join(dirpath, name)
                t = local_path_to_title(full)
                if t is not None:
                    titles.append(t)
    return sorted(titles)


def read_local(path: str) -> str | None:
    """Read local file; return None if missing or unreadable."""
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def write_local(path: str, text: str) -> bool:
    """Write text to local file; create parent dirs if needed. Return True on success."""
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return True
    except OSError as e:
        print(f"  !! Error writing {path}: {e}", file=sys.stderr)
        return False


def print_diff(
    old_text: str,
    new_text: str,
    old_label: str,
    new_label: str,
) -> None:
    """Print a unified diff (git-style) between old_text and new_text."""
    old_lines = (old_text or "").splitlines(keepends=True)
    new_lines = (new_text or "").splitlines(keepends=True)
    if not old_lines and not new_lines:
        return
    if not old_lines:
        old_lines = [""]
    if not new_lines:
        new_lines = [""]
    for line in difflib.unified_diff(
        old_lines, new_lines, fromfile=old_label, tofile=new_label
    ):
        print(line, end="")


def confirm(message: str, default_no: bool = True) -> bool:
    """Ask user y/n; default_no=True means default is N."""
    suffix = " [y/N]: " if default_no else " [Y/n]: "
    try:
        answer = input(message + suffix).strip().lower()
        if default_no:
            return answer in ("y", "yes")
        return answer not in ("n", "no")
    except (EOFError, KeyboardInterrupt):
        return False


def get_titles_to_push(site: mwclient.Site, target_pages: list[str], push_forbidden: frozenset[str]) -> set[str]:
    """Return titles that would be pushed (local exists and would upload)."""
    out: set[str] = set()
    for title in target_pages:
        if title in push_forbidden:
            continue
        path = title_to_local_path(title)
        local = read_local(path)
        if local is None:
            continue
        page = site.pages[title]
        remote = page.text() if page.exists else ""
        if not page.exists or normalize_content(remote) != normalize_content(local):
            out.add(title)
    return out


def pull(
    site: mwclient.Site,
    target_pages: list[str],
    push_forbidden: frozenset[str],
    dry_run: bool = False,
    skip_titles: set[str] | None = None,
    verbose: bool = False,
) -> int:
    """Download pages from wiki to local files."""
    n = 0
    skip = skip_titles or set()
    for title in target_pages:
        if title in skip:
            continue
        path = title_to_local_path(title)
        page = site.pages[title]
        if not page.exists:
            print(f"Pull: {title} -> {path}...")
            print("  !! Page not found on wiki, skipping.")
            continue
        remote = page.text()
        local = read_local(path)
        if local is not None and normalize_content(local) != normalize_content(remote):
            if verbose:
                print_diff(local or "", remote or "", path, f"{title} (wiki)")
            if dry_run:
                print(f"Pull: {title} -> {path}...")
                print("  [dry run] would overwrite local file")
                n += 1
                continue
            if not confirm("  Local file differs from wiki. Overwrite local with remote?"):
                print("  Skipped (kept local).")
                continue
        if dry_run:
            if normalize_content(local or "") == normalize_content(remote or ""):
                continue
            if verbose and (local is None or normalize_content(local) != normalize_content(remote)):
                print_diff("", remote or "", "/dev/null", path)
            print(f"Pull: {title} -> {path}...")
            print("  [dry run] would write local file")
            n += 1
            continue
        if local is None and verbose:
            print_diff("", remote or "", "/dev/null", path)
        print(f"Pull: {title} -> {path}...")
        if write_local(path, remote):
            print("  Written.")
        else:
            print("  Failed.")
    return n


def push(
    site: mwclient.Site,
    target_pages: list[str],
    push_forbidden: frozenset[str],
    dry_run: bool = False,
    verbose: bool = False,
) -> int:
    """Upload local files to wiki."""
    n = 0
    for title in target_pages:
        if title in push_forbidden:
            continue
        path = title_to_local_path(title)
        local = read_local(path)
        if local is None:
            print(f"Push: {path} -> {title}...")
            print("  !! Local file not found, skipping.")
            continue
        page = site.pages[title]
        remote = page.text() if page.exists else ""
        if page.exists and normalize_content(remote) != normalize_content(local):
            if verbose:
                print_diff(remote or "", local or "", f"{title} (wiki)", path)
            if dry_run:
                print(f"Push: {path} -> {title}...")
                print("  [dry run] would upload (overwrite)")
                n += 1
                continue
            if not confirm("  Remote content differs. Overwrite remote with your local version?"):
                print("  Skipped (remote unchanged).")
                continue
        if dry_run:
            if page.exists and normalize_content(remote) == normalize_content(local):
                continue
            if verbose and not page.exists:
                print_diff("", local or "", "/dev/null", path)
            print(f"Push: {path} -> {title}...")
            print("  [dry run] would upload to wiki")
            n += 1
            continue
        if page.exists and normalize_content(remote) == normalize_content(local):
            continue
        if not page.exists and verbose:
            print_diff("", local or "", "/dev/null", path)
        print(f"Push: {path} -> {title}...")
        try:
            page.edit(local, "Sync from local wiki_sync.py - wiki-bot@stefanocoding.me")
            print("  Uploaded.")
        except mwclient.errors.InsufficientPermission as e:
            print(f"  !! Permission denied: {e}", file=sys.stderr)
        except Exception as e:
            print(f"  !! Error: {e}", file=sys.stderr)
    return n


# --- CLI ---

HELP_EPILOG = """
Configuration:
  .env (or environment):
    WIKI_HOST, WIKI_PATH, WIKI_USER, WIKI_PASSWORD
    WIKI_ROOT      Local wiki directory (default: wiki)
    WIKI_PAGES_FILE  Path to page list JSON (default: wiki_pages.json)

  wiki_pages.json:
    target_pages   List of wiki page titles to sync
    push_forbidden List of titles that are pull-only (never pushed)

Examples:
  wiki_sync sync pull
  wiki_sync sync push -n
  wiki_sync sync sync
  wiki_sync page --add "DYK fact/New fact"
  wiki_sync page --remove "Some/Page"
  wiki_sync page
  wiki_sync forbidden --add "MediaWiki:Common.css"
  wiki_sync forbidden
  wiki_sync discover
  wiki_sync discover -n
"""


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="wiki_sync",
        description="Sync wiki pages with a MediaWiki site. Manage target pages and push-forbidden list in wiki_pages.json.",
        epilog=HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)

    # --- sync: pull, push, sync ---
    sync_parser = subparsers.add_parser("sync", help="Sync with wiki (pull, push, or both)")
    sync_parser.add_argument(
        "action",
        choices=["pull", "push", "sync"],
        help="pull: download from wiki; push: upload to wiki; sync: pull then push",
    )
    sync_parser.add_argument("-n", "--dry-run", action="store_true", help="Do not write files or edit wiki")
    sync_parser.add_argument("-v", "--verbose", action="store_true", help="Show diff when content differs")

    # --- page: --add, --remove, or list (default) ---
    page_parser = subparsers.add_parser("page", help="Manage target_pages in wiki_pages.json")
    page_parser.add_argument("--add", metavar="TITLE", help="Add a page to target_pages")
    page_parser.add_argument("--remove", metavar="TITLE", help="Remove a page from target_pages")

    # --- forbidden: --add, --remove, or list (default) ---
    forb_parser = subparsers.add_parser("forbidden", help="Manage push_forbidden (pull-only) list in wiki_pages.json")
    forb_parser.add_argument("--add", metavar="TITLE", help="Add a page to push_forbidden (will never be pushed)")
    forb_parser.add_argument("--remove", metavar="TITLE", help="Remove a page from push_forbidden")

    # --- discover: add local-only pages to target_pages ---
    discover_parser = subparsers.add_parser(
        "discover",
        help="Scan local wiki directory for .mediawiki/.css files and add any new pages to target_pages",
    )
    discover_parser.add_argument("-n", "--dry-run", action="store_true", help="Only list what would be added")

    args = parser.parse_args()

    if args.command == "page":
        if args.add is not None:
            cmd_pages_add(args.add)
        elif args.remove is not None:
            cmd_pages_remove(args.remove)
        else:
            cmd_pages_list()
        return

    if args.command == "forbidden":
        if args.add is not None:
            cmd_forbidden_add(args.add)
        elif args.remove is not None:
            cmd_forbidden_remove(args.remove)
        else:
            cmd_forbidden_list()
        return

    if args.command == "discover":
        cmd_discover(dry_run=args.dry_run)
        return

    # --- sync: need wiki connection ---
    assert args.command == "sync"
    target_pages = get_target_pages()
    push_forbidden = get_push_forbidden()

    print(f"Connecting to {WIKI_HOST}...")
    site = mwclient.Site(WIKI_HOST, path=WIKI_PATH)

    if args.action in ("push", "sync") and WIKI_USER and WIKI_PASSWORD:
        print("Logging in...")
        try:
            site.login(WIKI_USER, WIKI_PASSWORD)
        except mwclient.errors.LoginError as e:
            print(f"!! Login failed: {e}", file=sys.stderr)
            sys.exit(1)

    if args.action == "pull":
        np = pull(site, target_pages, push_forbidden, dry_run=args.dry_run, verbose=args.verbose)
        if args.dry_run and np == 0:
            print("Dry run: no pulls (all in sync or page missing).")
    elif args.action == "push":
        nu = push(site, target_pages, push_forbidden, dry_run=args.dry_run, verbose=args.verbose)
        if args.dry_run and nu == 0:
            print("Dry run: no pushes (all in sync or local missing).")
    else:
        push_set = get_titles_to_push(site, target_pages, push_forbidden)
        np = pull(site, target_pages, push_forbidden, dry_run=args.dry_run, skip_titles=push_set, verbose=args.verbose)
        nu = push(site, target_pages, push_forbidden, dry_run=args.dry_run, verbose=args.verbose)
        if args.dry_run and np == 0 and nu == 0:
            print("Dry run: no changes (all in sync).")


if __name__ == "__main__":
    main()
