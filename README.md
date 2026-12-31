# Apple Music Playlist Generator

Turn a text file of songs into a playlist in your Apple Music library.

## Requirements

- Python 3.9 or later
- To create playlists:
  - An Apple Developer account with a MusicKit key (`AuthKey_<KEY_ID>.p8`)
  - An Apple Music subscription

Looking up song links needs neither account. `playlist.py` uses only the standard library.

## Quick start

Create `songs.txt` with one `Artist - Title` per line:

```
Daft Punk - One More Time
Radiohead - Karma Police
```

Fetch the links without creating a playlist:

```sh
python3 playlist.py "My Playlist" songs.txt --skip-creation
```

Check the matches, then create the playlist (after [token setup](#token-setup)):

```sh
python3 playlist.py "My Playlist" songs.txt
```

## Token setup

You do this once, and again when a token expires.

### 1. Developer token

In your Apple Developer account, create a key with MusicKit enabled and download the `.p8` file into this folder. Copy the example env file and set `APPLE_TEAM_ID` and `APPLE_KEY_ID`:

```sh
cp .env.example .env
```

Then run:

```sh
pip install -r requirements.txt
python3 generate_token.py
```

The token it prints lasts about 6 months.

### 2. Music user token

Serve the folder to your own machine only:

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

Open <http://localhost:8000/token.html>, click **Get token**, paste the developer token from step 1 and sign in with your Apple ID. Copy the token shown, then stop the server with Ctrl+C.

### 3. Save both tokens

Paste both tokens into `.env`.

The script reads `.env` from the folder you run it from. Environment variables with the same names take priority over `.env`.

**Keep these private.** Do not commit or share `.env`, or the `.p8` key.

## How `playlist.py` works

```sh
python3 playlist.py NAME SONGS_FILE [--skip-creation]
```

1. Searches the US iTunes catalog for each line and takes the top result.
2. Saves the matches to `SONGS_FILE.links.json`.
3. Creates a playlist called `NAME`, with tracks in file order.

Each line of output starts with its status:

| Status   | Meaning |
|----------|---------|
| `OK`     | Found on this run |
| `CACHED` | Reused from the `.links.json` file |
| `MISS`   | Not found. Left out of the playlist and retried next run |

If either token is missing, the script prints the request it would have sent and creates nothing.

## Troubleshooting

- **Wrong version of a song** (live, remix, cover): delete its entry from the `.links.json` file, make the line in the songs file more specific, and run again.
- **Duplicate playlists:** every run without `--skip-creation` creates a new playlist, even if the name already exists.
- **`401` or `403` error:** a token has probably expired. Repeat [token setup](#token-setup).
- **Blank lines** are ignored. Comments are not supported, so a line starting with `#` is searched as a song.

## Optional: archive compilations

`archive.py` saves track lists and cover art from faggydance.com compilations to `results/<name>/`, and indexes them in `archive.csv`.

```sh
python3 archive.py          # fetch everything not already saved
python3 archive.py --test   # offline self-check
```

A saved track list works as a songs file:

```sh
python3 playlist.py "My Playlist" "results/<name>/<name>.txt"
```
