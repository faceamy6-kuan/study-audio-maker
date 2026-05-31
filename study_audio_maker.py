#!/usr/bin/env python3
"""Turn study notes into clean review scripts and optional MP3 audio.

This tool is intentionally local-first: it reads files from an input directory
and writes all generated files to a separate output directory.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import html
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path


SUPPORTED_SUFFIXES = {".txt", ".md", ".csv", ".docx", ".xlsx", ".xlsm", ".pdf"}


@dataclass
class SourceInfo:
    name: str
    suffix: str
    size_bytes: int
    status: str
    notes: str


def safe_stem(path: Path) -> str:
    stem = re.sub(r'[\\/:"*?<>|]+', "_", path.stem).strip()
    return stem or "untitled"


def read_text_file(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(errors="replace")


def table_rows_to_text(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    header = [cell.strip() for cell in rows[0]]
    lines: list[str] = []
    for row in rows[1:]:
        values = [cell.strip() for cell in row]
        pairs: list[str] = []
        for key, value in zip(header, values):
            if key and value:
                pairs.append(f"{key}: {value}")
            elif value:
                pairs.append(value)
        if pairs:
            lines.append("; ".join(pairs) + ".")
    return "\n".join(lines)


def extract_csv(path: Path) -> str:
    rows: list[list[str]] = []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.reader(handle):
            if any(cell.strip() for cell in row):
                rows.append(row)
    return table_rows_to_text(rows)


def extract_docx(path: Path) -> str:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("Install python-docx to read .docx files.") from exc

    doc = Document(str(path))
    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for index, table in enumerate(doc.tables, 1):
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        if rows:
            parts.append(f"\nTable {index}\n{table_rows_to_text(rows)}")
    return "\n\n".join(parts)


def extract_xlsx(path: Path) -> str:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise RuntimeError("Install openpyxl to read spreadsheet files.") from exc

    workbook = load_workbook(str(path), read_only=True, data_only=True)
    parts: list[str] = []
    for worksheet in workbook.worksheets:
        rows: list[list[str]] = []
        for row in worksheet.iter_rows(values_only=True):
            values = ["" if value is None else str(value).strip() for value in row]
            if any(values):
                rows.append(values)
        if rows:
            parts.append(f"## {worksheet.title}\n\n{table_rows_to_text(rows)}")
    return "\n\n".join(parts)


def extract_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("Install pypdf to read PDF files.") from exc

    reader = PdfReader(str(path))
    return "\n\n".join((page.extract_text() or "").strip() for page in reader.pages)


def extract_source(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return read_text_file(path)
    if suffix == ".csv":
        return extract_csv(path)
    if suffix == ".docx":
        return extract_docx(path)
    if suffix in {".xlsx", ".xlsm"}:
        return extract_xlsx(path)
    if suffix == ".pdf":
        return extract_pdf(path)
    raise RuntimeError(f"Unsupported file type: {suffix}")


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_markdown(text: str) -> str:
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("|", ", ")
    return text


def sentence(line: str) -> str:
    line = line.strip()
    if not line:
        return ""
    if line[-1] in ".?!;:。？！；：":
        return line
    return line + "."


def make_review_script(title: str, source_text: str, language: str) -> str:
    clean = strip_markdown(normalize_text(source_text))
    lines = [line.strip() for line in clean.splitlines()]
    body = "\n".join(sentence(line) if line else "" for line in lines).strip()
    if language == "zh":
        intro = [
            f"现在开始复习：{title}。",
            "下面按资料顺序朗读。听的时候先抓标题，再抓关键词和行动线索。",
        ]
        outro = "本节复习结束。你可以稍后再听一遍。"
    else:
        intro = [
            f"Starting review: {title}.",
            "Listen for headings first, then keywords and action points.",
        ]
        outro = "This review section is complete. You can replay it later."
    return "\n\n".join([*intro, body, outro]).strip() + "\n"


async def synthesize_mp3(text: str, output_path: Path, voice: str, rate: str) -> None:
    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError("Install edge-tts to generate MP3 audio.") from exc

    output_path.parent.mkdir(parents=True, exist_ok=True)
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    await communicate.save(str(output_path))


def iter_sources(input_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in input_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_SUFFIXES
        and not path.name.startswith("~$")
    )


def write_inventory(infos: list[SourceInfo], output_dir: Path) -> None:
    lines = [
        "# Study Audio Maker Inventory",
        "",
        f"Files found: {len(infos)}",
        "",
        "| # | File | Type | Size | Status | Notes |",
        "|---:|---|---|---:|---|---|",
    ]
    for index, info in enumerate(infos, 1):
        lines.append(
            "| {index} | {name} | {suffix} | {size} | {status} | {notes} |".format(
                index=index,
                name=html.escape(info.name),
                suffix=info.suffix,
                size=info.size_bytes,
                status=info.status,
                notes=info.notes,
            )
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "01_inventory.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (output_dir / "01_inventory.json").write_text(
        json.dumps([asdict(info) for info in infos], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def build(args: argparse.Namespace) -> None:
    input_dir = Path(args.input_dir).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    text_dir = output_dir / "02_clean_text"
    script_dir = output_dir / "03_review_scripts"
    audio_dir = output_dir / "04_audio_mp3"
    for directory in (text_dir, script_dir, audio_dir):
        directory.mkdir(parents=True, exist_ok=True)

    sources = iter_sources(input_dir)
    infos: list[SourceInfo] = []

    for path in sources:
        try:
            extracted = normalize_text(extract_source(path))
            status = "ok" if extracted else "empty"
            notes = "Ready" if extracted else "No text extracted"
        except Exception as exc:  # Keep batch runs moving when one file fails.
            infos.append(SourceInfo(path.name, path.suffix.lower(), path.stat().st_size, "error", str(exc)))
            continue

        infos.append(SourceInfo(path.name, path.suffix.lower(), path.stat().st_size, status, notes))
        if args.mode == "inventory":
            continue

        stem = safe_stem(path)
        clean_path = text_dir / f"{stem}_clean_text.md"
        script_path = script_dir / f"{stem}_review_script.md"
        audio_path = audio_dir / f"{stem}_review_audio.mp3"
        clean_path.write_text(f"# {path.stem}\n\n{extracted}\n", encoding="utf-8")

        script = make_review_script(path.stem, extracted, args.language)
        script_path.write_text(script, encoding="utf-8")

        if args.mode == "audio":
            asyncio.run(synthesize_mp3(script, audio_path, args.voice, args.rate))

    write_inventory(infos, output_dir)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert study notes into review scripts and MP3 audio.")
    parser.add_argument("--input-dir", required=True, help="Directory containing notes or source files.")
    parser.add_argument("--output-dir", default="study_audio_output", help="Directory for generated files.")
    parser.add_argument("--mode", choices=["inventory", "drafts", "audio"], default="drafts")
    parser.add_argument("--language", choices=["en", "zh"], default="en")
    parser.add_argument("--voice", default="en-US-AriaNeural", help="Edge TTS voice name for audio mode.")
    parser.add_argument("--rate", default="+0%", help="Edge TTS rate, for example -10%% or +0%%.")
    return parser.parse_args()


def main() -> None:
    build(parse_args())


if __name__ == "__main__":
    main()

