#!/usr/bin/env python3
"""
Add a shared Guitar Studio / Guitar Solo track link to tracks.html.

Usage:
  python3 tools/add_track.py "https://guitarists-collaboration.github.io/guitarstudio?mix=..." --section blues
  python3 tools/add_track.py "https://guitarists-collaboration.github.io/guitarsolo?mix=..." --section rock --name "My Rock Jam"

Sections: sample, blues, jazz, rock
"""
import argparse
import base64
import html
import json
import os
import re
import sys
import urllib.parse
import zlib

SECTION_MAP = {
    "sample": ("sample-tracks", "Sample Tracks"),
    "blues": ("blues-standards", "Blues Standards"),
    "jazz": ("jazz-standards", "Jazz Standards"),
    "rock": ("rock-standards", "Rock Standards"),
}


def extract_mix(raw: str) -> str:
    raw = raw.strip()
    parsed = urllib.parse.urlparse(raw)
    qs = urllib.parse.parse_qs(parsed.query)
    for key in ("mix", "data"):
        if key in qs and qs[key]:
            return qs[key][0].strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{20,}", raw):
        return raw
    raise ValueError("Could not find a ?mix= parameter in the provided URL.")


def decode_mix(mix: str) -> dict:
    pad = "=" * ((4 - len(mix) % 4) % 4)
    raw_bytes = base64.urlsafe_b64decode(mix + pad)
    for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
        try:
            return json.loads(zlib.decompress(raw_bytes, wbits).decode("utf-8"))
        except Exception:
            pass
    return json.loads(raw_bytes.decode("utf-8"))


def build_row(name: str, key: str, tempo: int, chords: str, mix: str) -> str:
    esc_name = html.escape(name)
    esc_key = html.escape(str(key))
    esc_chords = html.escape(chords)
    search_blob = html.escape(f"{name} {key} {chords}".lower())
    return (
        f'                <li class="track-row" data-search="{search_blob}">\n'
        f'                    <div class="track-main">\n'
        f'                        <div class="track-title-line">\n'
        f'                            <h3>{esc_name}</h3>\n'
        f'                            <span class="track-meta">{esc_key} &middot; {tempo} BPM</span>\n'
        f'                        </div>\n'
        f'                        <div class="track-chords">{esc_chords}</div>\n'
        f'                    </div>\n'
        f'                    <div class="track-actions">\n'
        f'                        <a href="guitarstudio/?mix={mix}">Guitar Studio</a>\n'
        f'                        <span class="sep">&middot;</span>\n'
        f'                        <a href="guitarsolo/?mix={mix}">Guitar Solo</a>\n'
        f'                    </div>\n'
        f'                </li>'
    )


def main():
    parser = argparse.ArgumentParser(description="Add a shared track link to tracks.html")
    parser.add_argument("url", help="Shared track URL (or raw mix payload)")
    parser.add_argument("--section", "-s", choices=list(SECTION_MAP.keys()), required=True, help="Target section")
    parser.add_argument("--name", "-n", help="Optional display name override")
    args = parser.parse_args()

    mix = extract_mix(args.url)
    obj = decode_mix(mix)

    name = args.name or obj.get("cn") or obj.get("n") or obj.get("name") or "Untitled Track"
    key = obj.get("k") or obj.get("key") or "C"
    tempo = int(obj.get("t") or obj.get("tempo") or 120)
    cs = [c for c in (obj.get("cs") or obj.get("chordScale") or []) if not c.get("ir") and c.get("c") != "MIX"]
    chord_names = [c.get("c") or c.get("chord") or "" for c in cs]
    chords = " | ".join(chord_names[:8]) + (" ..." if len(chord_names) > 8 else "")

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tracks_path = os.path.join(repo_root, "tracks.html")
    content = open(tracks_path, "r", encoding="utf-8").read()

    if f"?mix={mix}" in content:
        print("Track already exists in tracks.html — skipping.")
        return

    sec_id, sec_title = SECTION_MAP[args.section]
    row_html = build_row(name, key, tempo, chords, mix)

    section_pattern = re.compile(
        rf'(<section id="{re.escape(sec_id)}" class="track-section">[\s\S]*?<ul class="track-list">)([\s\S]*?)(\n            </ul>\n        </section>)'
    )
    m = section_pattern.search(content)
    if m:
        new_content = content[:m.start(3)] + "\n" + row_html + content[m.start(3):]
    else:
        # Create the new section (e.g. Rock Standards) right before the #submit section
        new_sec = (
            f'        <section id="{sec_id}" class="track-section">\n'
            f'            <h2>{sec_title}</h2>\n'
            f'            <ul class="track-list">\n'
            f'{row_html}\n'
            f'            </ul>\n'
            f'        </section>\n\n'
        )
        anchor = '        <section id="submit">'
        if anchor not in content:
            sys.exit("Could not find <section id=\"submit\"> anchor in tracks.html")
        new_content = content.replace(anchor, new_sec + anchor, 1)
        # Also add jump link if missing
        jump_anchor = '                    <a href="#jazz-standards">Jazz Standards</a>'
        if f'href="#{sec_id}"' not in new_content and jump_anchor in new_content:
            new_content = new_content.replace(
                jump_anchor,
                jump_anchor + f'\n                    <span class="sep">&middot;</span>\n                    <a href="#{sec_id}">{sec_title}</a>',
                1,
            )

    with open(tracks_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    print(f"Added '{name}' ({key}, {tempo} BPM) to {sec_title} in tracks.html")


if __name__ == "__main__":
    main()
