# Study Audio Maker

Study Audio Maker is a local-first command line tool that turns notes, study materials, and meeting records into clean review scripts and optional MP3 audio.

It is useful when you want to listen to dense materials while walking, commuting, or doing chores.

## What It Does

- Scans a folder of source files.
- Creates an inventory report.
- Extracts readable text from supported formats.
- Builds a listenable review script.
- Optionally generates MP3 audio with Edge TTS.

Supported input formats:

- `.txt`
- `.md`
- `.csv`
- `.docx`
- `.xlsx`
- `.xlsm`
- `.pdf`

## Privacy Model

The tool reads from one input folder and writes generated files to a separate output folder. It does not upload your source files. MP3 generation uses `edge-tts`, which may call an online text-to-speech service, so avoid audio mode for private or regulated material unless you understand that dependency.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python study_audio_maker.py \
  --input-dir examples \
  --output-dir study_audio_output \
  --mode drafts \
  --language en
```

Generated files:

```text
study_audio_output/
├── 01_inventory.md
├── 01_inventory.json
├── 02_clean_text/
├── 03_review_scripts/
└── 04_audio_mp3/
```

## Generate MP3

```bash
python study_audio_maker.py \
  --input-dir examples \
  --output-dir study_audio_output \
  --mode audio \
  --language en \
  --voice en-US-AriaNeural \
  --rate=-5%
```

Chinese example:

```bash
python study_audio_maker.py \
  --input-dir /path/to/notes \
  --output-dir study_audio_output \
  --mode audio \
  --language zh \
  --voice zh-CN-XiaoxiaoNeural \
  --rate=-10%
```

## Common Use Cases

- Exam review notes to MP3.
- Meeting notes to listenable summaries.
- Client onboarding docs to audio briefings.
- Parent or student study packs.
- Interview prep materials.

## Small Paid Service Idea

This repo can support a simple $15 service:

> I will turn one short set of notes, meeting records, or study material into a clean review script and MP3 audio.

Suggested boundaries:

- One source file or up to 3,000 words.
- One MP3 plus one editable script.
- One small revision.
- No legal, medical, financial, password, ID, or banking material.

## License

MIT

