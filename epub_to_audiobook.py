#!/usr/bin/env python3
"""
EPUB -> Single M4B with Chapter Markers & Natural Pauses

This script:
  1) Extracts chapters safely from your EPUB's TOC
  2) Splits + cleans into ~5,000-char chunks
  3) For each chunk:
       - Picks a random speaking rate between -5% and +5% (formatted '+3%'/'-2%')
       - Synthesizes with Microsoft Edge TTS via edge-tts (no SSML tags)
       - Appends 200 ms of real silence
  4) Concatenates audio and embeds chapter markers in one .m4b
     via ffmpeg FFMETADATA muxing

Dependencies:
    pip install ebooklib beautifulsoup4 pydub edge-tts nest_asyncio
    ffmpeg must be on your PATH

Usage:
    python epub_to_audiobook.py book.epub
    python epub_to_audiobook.py book.epub --output-dir ./audiobook-out
    python epub_to_audiobook.py book.epub --voice en-US-GuyNeural
"""

import argparse
import asyncio
import os
import random
import subprocess
import sys

import nest_asyncio
nest_asyncio.apply()

from ebooklib import epub
from bs4 import BeautifulSoup
from pydub import AudioSegment
import edge_tts

DEFAULT_VOICE = "en-US-GuyNeural"
SILENCE_MS = 200  # 200 ms of real silence between chunks


def extract_chapters(epub_path):
    book = epub.read_epub(epub_path)
    chapters = []

    def recurse(items):
        for it in items:
            if isinstance(it, epub.Section):
                children = getattr(
                    it, "subitems",
                    getattr(it, "subsections", getattr(it, "children", [])),
                )
                recurse(children or [])
            elif isinstance(it, epub.Link):
                item = book.get_item_with_href(it.href)
                if not item:
                    continue
                html = item.get_content()
                text = BeautifulSoup(html, "html.parser").get_text().strip()
                if text:
                    title = it.title or it.href
                    chapters.append((title, text))
            elif isinstance(it, (list, tuple)):
                recurse(it)

    recurse(book.toc or [])
    if not chapters:
        sys.exit("ERROR: No chapters found in EPUB TOC.")
    return chapters


def split_and_clean(text, max_len=5000, min_len=20):
    paras = text.split("\n\n")
    chunks, cur = [], ""
    for p in paras:
        blk = p.strip() + "\n\n"
        if len(cur) + len(blk) <= max_len:
            cur += blk
        else:
            chunks.append(cur.strip())
            cur = blk
    if cur.strip():
        chunks.append(cur.strip())
    cleaned = []
    for c in chunks:
        if len(c) < min_len and cleaned:
            cleaned[-1] += "\n\n" + c
        else:
            cleaned.append(c)
    return cleaned


async def synthesize_chunk(text, out_path, voice):
    rate = f"{random.randint(-5, 5):+d}%"
    await edge_tts.Communicate(text, voice, rate=rate).save(out_path)


def run_synthesizer(chunks, folder, voice):
    os.makedirs(folder, exist_ok=True)
    loop = asyncio.get_event_loop()
    for i, chunk in enumerate(chunks):
        mp3_path = os.path.join(folder, f"chunk_{i:04d}.mp3")
        loop.run_until_complete(synthesize_chunk(chunk, mp3_path, voice))
        print(f"  - Wrote {mp3_path}")
        audio = AudioSegment.from_mp3(mp3_path)
        silent = AudioSegment.silent(duration=SILENCE_MS)
        audio += silent
        audio.export(mp3_path, format="mp3")


def build_and_mux(chapters, project_folder, voice):
    tmp_folder = os.path.join(project_folder, "chunks_mp3")
    final_mp4 = os.path.join(project_folder, "audiobook.mp4")
    final_m4b = os.path.join(project_folder, "audiobook.m4b")
    metadata_txt = os.path.join(project_folder, "chapters.txt")

    times = []
    offset = 0
    final = AudioSegment.empty()

    for idx, (title, txt) in enumerate(chapters, 1):
        print(f"\nChapter {idx}: {title}")
        chks = split_and_clean(txt)
        folder = os.path.join(tmp_folder, f"chap_{idx:02d}")
        run_synthesizer(chks, folder, voice)

        seg = AudioSegment.empty()
        files = sorted(f for f in os.listdir(folder) if f.endswith(".mp3"))
        for f in files:
            seg += AudioSegment.from_mp3(os.path.join(folder, f))

        start_ms = offset
        end_ms = offset + len(seg)
        times.append((idx, title, start_ms, end_ms))
        offset = end_ms
        final += seg

    final.export(final_mp4, format="mp4")

    with open(metadata_txt, "w", encoding="utf-8") as m:
        m.write(";FFMETADATA1\n")
        for num, title, start, end in times:
            m.write("[CHAPTER]\n")
            m.write("TIMEBASE=1/1000\n")
            m.write(f"START={start}\nEND={end}\n")
            m.write(f"title=Chapter {num:02d}: {title}\n\n")

    cmd = [
        "ffmpeg", "-y",
        "-i", final_mp4,
        "-i", metadata_txt,
        "-map", "0", "-map_metadata", "1",
        "-c", "copy", final_m4b,
    ]
    print("\nEmbedding chapters...")
    subprocess.run(cmd, check=True)
    print(f"\nSaved final audiobook -> {final_m4b}")
    return final_m4b


def main():
    parser = argparse.ArgumentParser(
        description="Turn an EPUB into a single .m4b audiobook with chapter markers."
    )
    parser.add_argument("epub", help="Path to the input EPUB file")
    parser.add_argument(
        "--output-dir",
        default="./audiobook-out",
        help="Output directory for chunks and the final .m4b (default: ./audiobook-out)",
    )
    parser.add_argument(
        "--voice",
        default=DEFAULT_VOICE,
        help=f"Edge TTS voice (default: {DEFAULT_VOICE})",
    )
    args = parser.parse_args()

    if not os.path.isfile(args.epub):
        sys.exit(f"ERROR: EPUB not found: {args.epub}")

    os.makedirs(args.output_dir, exist_ok=True)
    chapters = extract_chapters(args.epub)
    build_and_mux(chapters, args.output_dir, args.voice)


if __name__ == "__main__":
    main()
