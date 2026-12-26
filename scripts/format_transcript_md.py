#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Format Transcript TXT to MD for Image-Text Note Creator Agent.
Converts raw transcription TXT into a clean, readable MD document in the same path.

Constraints (Strict):
1. Must NOT rewrite the original TXT content.
2. Must NOT add unsaid external sections or fabricated chapter titles (e.g. ## Chapter 1).
3. Cleans formatting, normalizes paragraph wraps and obvious punctuation spacing for readability.
4. Prepends video publish date and video URL at the document head.

Usage:
  python format_transcript_md.py <txt_file_path> [--date 2026-10-18] [--url "https://..."] [--title "Video Title"]
"""

import sys
import re
import argparse
from pathlib import Path


def clean_paragraph_text(text: str) -> str:
    """Normalize paragraph whitespace without altering words or inserting headers."""
    # Normalize CRLF to LF
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    
    # Split into raw paragraphs (delimited by two or more newlines)
    raw_paras = re.split(r"\n\s*\n+", text)
    cleaned_paras = []

    for para in raw_paras:
        para_clean = para.strip()
        if not para_clean:
            continue
        
        # Collapse soft line breaks within a single speech block into space
        lines = [line.strip() for line in para_clean.split("\n") if line.strip()]
        combined = " ".join(lines)
        
        # Clean multi-spaces
        combined = re.sub(r"[ \t]+", " ", combined)
        
        # Clean spacing between Chinese characters if any
        combined = re.sub(r"([\u4e00-\u9fa5])\s+([\u4e00-\u9fa5])", r"\1\2", combined)
        
        cleaned_paras.append(combined)

    return "\n\n".join(cleaned_paras)


def format_transcript(txt_path: Path, publish_date: str = "", video_url: str = "", forward_url: str = "", title: str = "") -> Path:
    if not txt_path.exists():
        raise FileNotFoundError(f"Transcript TXT file not found: {txt_path}")

    content = txt_path.read_text(encoding="utf-8", errors="ignore")
    cleaned_body = clean_paragraph_text(content)

    doc_title = title.strip() if title.strip() else txt_path.stem
    # Remove leading channel tags like [Theo - t3.gg] or brackets from doc title if desired, or keep as is
    # Clean doc_title if it has redundant brackets for the H1 header
    h1_title = re.sub(r"^\[.*?\]\s*", "", doc_title)
    h1_title = re.sub(r"\s*\[[a-zA-Z0-9_-]+\]$", "", h1_title).strip()
    if not h1_title:
        h1_title = doc_title

    date_line = f"- 发布日期：{publish_date.strip()}" if publish_date.strip() else "- 发布日期：未指定"
    url_line = f"- 视频链接：{video_url.strip()}" if video_url.strip() else "- 视频链接：未指定"
    forward_line = f"\n- 转发链接：{forward_url.strip()}" if forward_url.strip() else ""

    md_content = f"# {h1_title}\n\n{date_line}\n{url_line}{forward_line}\n\n---\n\n{cleaned_body}\n"

    output_md_path = txt_path.with_suffix(".md")
    output_md_path.write_text(md_content, encoding="utf-8")
    return output_md_path


def main():
    parser = argparse.ArgumentParser(description="Format raw transcript TXT to readable MD")
    parser.add_argument("txt_path", help="Path to transcript .txt file")
    parser.add_argument("--date", default="", help="Video publish date (e.g. 2026-10-18)")
    parser.add_argument("--url", default="", help="Original video URL")
    parser.add_argument("--forward-url", default="", help="Optional forwarded video URL (e.g. Bilibili URL)")
    parser.add_argument("--title", default="", help="Optional video title (defaults to filename stem)")
    args = parser.parse_args()

    txt_file = Path(args.txt_path)
    if not txt_file.is_file():
        # If a directory was provided, try to find a .txt file
        if txt_file.is_dir():
            candidates = list(txt_file.glob("*.txt"))
            if not candidates:
                print(f"Error: No .txt files found in directory {txt_file}", file=sys.stderr)
                return 1
            txt_file = candidates[0]
        else:
            print(f"Error: File not found: {txt_file}", file=sys.stderr)
            return 1

    try:
        out_path = format_transcript(txt_file, publish_date=args.date, video_url=args.url, forward_url=args.forward_url, title=args.title)
        print("=" * 64)
        print("✅ 转录文本整理成功 (Transcript MD Formatted)")
        print(f"📄 原源文件: {txt_file}")
        print(f"📝 生成文档: {out_path}")
        print("=" * 64)
        return 0
    except Exception as e:
        print(f"Error formatting transcript: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
