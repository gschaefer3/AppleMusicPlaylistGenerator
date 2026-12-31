#!/usr/bin/env python3
"""Archive faggydance.com compilations to results/{name}/{name}.jpg and .txt, indexed in archive.csv.

Usage: python3 archive.py          fetch everything not already saved
       python3 archive.py --test   offline self-check

Reads Blogger's JSON feed (same posts as the "Older Posts" pages, easier to parse).
"""
import csv
import html
import io
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

FEED = "http://www.faggydance.com/feeds/posts/default?alt=json&max-results=150&start-index={}"
RESULTS = Path(__file__).resolve().parent / "results"
CSV_FILE = RESULTS.parent / "archive.csv"
COLUMNS = ["compilation name", "URL", "cover art", "txt file", "date archived"]
BLOCK_TAGS = {"br", "div", "p", "li", "ol", "ul", "tr", "table", "h1", "h2", "h3", "h4"}


class Post(HTMLParser):
    """Collects text lines and the first image of a post body."""

    def __init__(self, body):
        super().__init__()
        self.text, self.image = [], None
        self.feed(body)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in BLOCK_TAGS:
            self.text.append("\n")
        elif tag == "img" and not self.image:
            self.image = dict(attrs).get("src")

    def handle_endtag(self, tag):
        if tag in BLOCK_TAGS:
            self.text.append("\n")

    def handle_data(self, data):
        self.text.append(data.replace("\n", " "))

    def tracks(self):
        # ponytail: any line with a spaced dash counts as a track; tighten if prose sneaks in
        found = []
        for line in "".join(self.text).split("\n"):
            line = " ".join(line.split())
            line = re.sub(r"^\d{1,3}\s*[.)]\s*", "", line)
            if re.search(r" [-–—] ", line):
                found.append(line)
        return found


def full_size(url):
    """Blogger URLs carry a size segment (/s320/); /s0/ is the original."""
    url = re.sub(r"/(s\d+|w\d+-h\d+)(-[a-z0-9-]+)?/(?=[^/]+$)", "/s0/", url)
    return "https:" + url if url.startswith("//") else url


def safe_name(title):
    """Post titles are untrusted: no path separators, no leading dots."""
    return re.sub(r'[/\\:*?"<>|\x00-\x1f]', "-", title).strip(" .")[:150] or "untitled"


def download(url):
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"not a web URL: {url[:80]}")
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def download_art(url):
    """Original size first. Old bp.blogspot images 404 on /s0/ but serve /s1600/."""
    best = full_size(url)
    for candidate in (best, best.replace("/s0/", "/s1600/")):
        try:
            return download(candidate)
        except urllib.error.HTTPError:
            pass
    return download("https:" + url if url.startswith("//") else url)


def write(path, data):
    """All or nothing, so an interrupted run never leaves a partial file that gets skipped."""
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    part.replace(path)


def cell(value):
    """Titles are untrusted: stop spreadsheets running one as a formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def write_csv(found):
    """Rows are keyed by post URL. Existing rows survive, so posts removed from the site stay listed."""
    rows = {}
    if CSV_FILE.exists():
        with CSV_FILE.open(newline="", encoding="utf-8") as handle:
            rows = {row["URL"]: row for row in csv.DictReader(handle)}
    for url, name, art, listing in found:
        if not listing.exists():
            continue
        archived = rows.get(url, {}).get("date archived") or date.fromtimestamp(listing.stat().st_mtime).isoformat()
        link = lambda path: path.relative_to(CSV_FILE.parent).as_posix() if path.exists() else ""
        rows[url] = dict(zip(COLUMNS, [cell(name), url, link(art), link(listing), archived]))
    out = io.StringIO()
    table = csv.DictWriter(out, COLUMNS)
    table.writeheader()
    table.writerows(sorted(rows.values(), key=lambda row: row["URL"], reverse=True))  # URLs start /year/month/
    write(CSV_FILE, out.getvalue().encode("utf-8"))


def all_posts():
    posts, start = [], 1
    while True:
        try:
            page = json.loads(download(FEED.format(start)))["feed"].get("entry", [])
        except urllib.error.HTTPError as error:
            sys.exit(f"Feed returned HTTP {error.code}. A network security filter may be blocking the site.")
        except (urllib.error.URLError, TimeoutError) as error:
            sys.exit(f"Cannot reach the site: {error}")
        except (ValueError, KeyError):
            sys.exit("Feed did not return JSON. Blocked, moved, or feed disabled.")
        if not page:
            return posts
        posts += page
        start += len(page)


def main():
    posts = all_posts()
    print(f"{len(posts)} posts found")
    used, saved, problems, found = set(), 0, [], []
    for entry in reversed(posts):  # oldest first, so duplicate titles get stable names
        title = html.unescape(entry["title"]["$t"])
        name = safe_name(title)
        if name.lower() in used:
            name = f"{name} ({entry['published']['$t'][:10]})"
        used.add(name.lower())

        folder = RESULTS / name
        art, listing = folder / f"{name}.jpg", folder / f"{name}.txt"
        url = next(link["href"] for link in entry["link"] if link["rel"] == "alternate")
        found.append((url, name, art, listing))
        post = Post(entry.get("content", entry.get("summary", {})).get("$t", ""))
        dead = folder / ".art-missing"  # art 404s at source; delete this file to retry
        if listing.exists() and (art.exists() or dead.exists() or not post.image):
            print(f"{name} - SKIPPED")
            continue

        tracks = post.tracks()
        if not tracks:
            print(f"{name} - NO TRACK LIST")
            problems.append(f"{title}: no track list, skipped")
            continue

        print(f"{name} - ARCHIVING", flush=True)
        folder.mkdir(parents=True, exist_ok=True)
        write(listing, ("\n".join(tracks) + "\n").encode("utf-8"))
        if not post.image:
            problems.append(f"{title}: no album art")
        elif not art.exists():
            try:
                write(art, download_art(post.image))
            except (OSError, ValueError) as error:
                if getattr(error, "code", None) == 404:
                    dead.touch()
                problems.append(f"{title}: art failed ({error})")
        saved += 1

    write_csv(found)
    print(f"\n{saved} saved, {len(problems)} problems")
    for problem in problems:
        print(" ", problem)


def self_test():
    post = Post(
        '<div><a href="x"><img src="https://h/img/a/s320/c(1).jpg"></a></div>'
        "<div>Out now!</div>1. Millie Turner - I Can't Imagine<br />Sugababes &#8211; Ghost<br/>"
        "<ol><li><span>Madonna &amp; Charli XCX</span> - Danceteria (Afterhours)</li></ol>"
    )
    assert post.tracks() == [
        "Millie Turner - I Can't Imagine",
        "Sugababes – Ghost",
        "Madonna & Charli XCX - Danceteria (Afterhours)",
    ], post.tracks()
    assert full_size(post.image) == "https://h/img/a/s0/c(1).jpg"
    assert safe_name("../AC/DC") == "-AC-DC"
    print("ok")


if __name__ == "__main__":
    self_test() if "--test" in sys.argv else main()
