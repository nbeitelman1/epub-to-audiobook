# epub-to-audiobook

Turn any EPUB into an audiobook — for free.

One Python script that reads an EPUB's table of contents, narrates it chapter by chapter with Microsoft Edge TTS, and stitches everything into a single `.m4b` file with real chapter markers, so your audiobook player can jump chapter to chapter like a store-bought audiobook.

## What it does

- Extracts chapters from the EPUB table of contents
- Splits each chapter into ~5,000-character chunks
- Narrates each chunk with Edge TTS (default voice: `en-US-GuyNeural`), with a slight random rate variation (-5% to +5%) so the delivery feels less robotic
- Adds 200 ms of real silence between chunks for natural pauses
- Concatenates everything with pydub and muxes chapter markers into a single `.m4b` using ffmpeg's FFMETADATA format

No API key. No paid TTS service. No account.

## How it works

```
EPUB TOC -> chapters -> ~5k-char chunks -> MP3 per chunk (edge-tts)
         -> +200ms silence -> pydub concat -> ffmpeg FFMETADATA -> one .m4b
```

## Requirements

- Python 3
- ffmpeg on your PATH
- Python packages:

```bash
pip install ebooklib beautifulsoup4 pydub edge-tts nest_asyncio
```

Or:

```bash
pip install -r requirements.txt
```

## Usage

```bash
python epub_to_audiobook.py book.epub
python epub_to_audiobook.py book.epub --output-dir ./audiobook-out
python epub_to_audiobook.py book.epub --voice en-US-GuyNeural
```

Arguments:

- `epub` — path to the input EPUB file (required)
- `--output-dir` — where chunks and the final `audiobook.m4b` go (default: `./audiobook-out`)
- `--voice` — any Edge TTS voice (default: `en-US-GuyNeural`)

Output: `audiobook.m4b` in your output directory, with chapter markers embedded.

## Notes

- The EPUB needs a table of contents — that's how chapters are found.
- Long books take a while: narration happens chunk by chunk.
- Only use EPUBs you have the right to convert for your own listening.

## License

MIT — see [LICENSE](LICENSE).

Copyright (c) 2025-2027 Nathan Beitelman
