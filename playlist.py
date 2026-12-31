#!/usr/bin/env python3
"""Look up songs on Apple Music, save links to <songs>.links.json, create playlist.

Creation needs APPLE_DEV_TOKEN and APPLE_USER_TOKEN (env or .env).
"""
import argparse, gzip, json, os, sys, urllib.parse, urllib.request


def load_env(path=".env"):  # KEY=value lines, optional quotes; real env vars win
    if os.path.exists(path):
        for line in open(path):
            k, sep, v = line.strip().partition("=")
            if sep and not k.startswith("#"):
                os.environ.setdefault(k.removeprefix("export ").strip(), v.strip().strip("\"'"))


def get(url, **kw):
    with urllib.request.urlopen(urllib.request.Request(url, **kw)) as r:
        raw = r.read()
    if raw[:2] == b"\x1f\x8b":  # Apple may gzip even without Accept-Encoding
        raw = gzip.decompress(raw)
    return json.loads(raw) if raw else {}


def lookup(query, country="us"):
    qs = urllib.parse.urlencode({"term": query, "entity": "song", "limit": 1, "country": country})
    hits = get(f"https://itunes.apple.com/search?{qs}")["results"]
    return hits[0] if hits else None  # ponytail: top hit only, no fuzzy match check


def main(name, path, skip_creation=False):
    load_env()
    cache_path = path + ".links.json"  # reused on later runs; delete it to re-fetch
    cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
    songs = [q for q in (l.strip() for l in open(path)) if q]
    for q in songs:
        if q in cache:
            tag = "CACHED"
        elif hit := lookup(q.replace(" - ", " ")):
            cache[q] = {"id": str(hit["trackId"]), "artist": hit["artistName"],
                        "title": hit["trackName"], "url": hit["trackViewUrl"]}
            tag = "OK"
        else:  # misses are not cached, so they are retried next run
            print(f"MISS   {q}")
            continue
        print(f"{tag:6} {q} -> {cache[q]['artist']} - {cache[q]['title']}\n       {cache[q]['url']}")
    json.dump(cache, open(cache_path, "w"), indent=2, ensure_ascii=False)
    print(f"\nLinks saved to {cache_path}")
    if skip_creation:
        return

    ids = [cache[q]["id"] for q in songs if q in cache]
    body = {"attributes": {"name": name},
            "relationships": {"tracks": {"data": [{"id": i, "type": "songs"} for i in ids]}}}
    dev, user = os.getenv("APPLE_DEV_TOKEN"), os.getenv("APPLE_USER_TOKEN")
    if not (dev and user):
        print("No tokens set; payload for POST https://api.music.apple.com/v1/me/library/playlists:")
        print(json.dumps(body, indent=2))
        return
    # ponytail: no duplicate-name check; Apple creates a second playlist with the same name
    res = get("https://api.music.apple.com/v1/me/library/playlists",
              data=json.dumps(body).encode(), method="POST",
              headers={"Authorization": f"Bearer {dev}", "Music-User-Token": user,
                       "Content-Type": "application/json"})
    print("Created playlist id:", res["data"][0]["id"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name", help="playlist name")
    p.add_argument("songs", help='text file, one "Artist - Title" per line')
    p.add_argument("--skip-creation", action="store_true", help="only fetch/save links")
    a = p.parse_args()
    main(a.name, a.songs, a.skip_creation)
