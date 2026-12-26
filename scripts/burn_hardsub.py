#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Burn Hardsub Script for Image-Text Note Creator Agent (agent-image-text-note-creator).
Burns bilingual subtitles into 1080P video using GPU NVENC hardware acceleration,
applying the solidified Plan B style (65% translucent black capsule background).

Style Specifications (Solidified Standard):
- Font: Arial (Chinese smoothly falls back to Microsoft YaHei)
- Font Size: 16pt (for 1080P resolution)
- Subtitle BorderStyle: 3 (Opaque Box capsule background mode)
- Capsule Padding: Outline=4 (4px breathing margin around text)
- Background Color & Opacity: OutlineColour=&H55000000, BackColour=&H55000000 (65% opacity black, 35% transmittance)
- Shadow: 0 (pure clean contour)
- Position: Alignment=2 (bottom center), MarginV=18 (bottom sunk to prevent obscuring hands/screen)
- Hardware Acceleration: NVIDIA NVENC (h264_nvenc, preset p4, cq 23)
- Audio: Stream copy (-c:a copy, lossless)

Usage:
  python burn_hardsub.py <project_dir_or_video_path> [--srt <srt_path>] [--output <out_mp4>] [--cpu]
"""

import sys
import os
import re
import time
import argparse
import subprocess
from pathlib import Path


DEFAULT_STYLE = (
    "Fontname=Arial,"
    "Fontsize=16,"
    "PrimaryColour=&H00FFFFFF,"
    "BorderStyle=3,"
    "Outline=4,"
    "OutlineColour=&H55000000,"
    "BackColour=&H55000000,"
    "Shadow=0,"
    "Alignment=2,"
    "MarginV=18"
)


def find_project_files(target_path: Path):
    """Automatically resolve input video and subtitle from directory or file path."""
    if target_path.is_file():
        if target_path.suffix.lower() in (".mp4", ".mkv", ".webm", ".avi", ".mov"):
            video_file = target_path
            project_dir = target_path.parent
        else:
            raise ValueError(f"Target file is not a supported video format: {target_path}")
    elif target_path.is_dir():
        project_dir = target_path
        # Look for primary non-hardsub video
        candidates = [
            f for f in project_dir.iterdir()
            if f.suffix.lower() == ".mp4" and "_硬字幕" not in f.name and "_软字幕" not in f.name
        ]
        if not candidates:
            candidates = [
                f for f in project_dir.iterdir()
                if f.suffix.lower() in (".mp4", ".mkv", ".webm") and "_硬字幕" not in f.name
            ]
        if not candidates:
            raise FileNotFoundError(f"No source video found in project directory: {project_dir}")
        video_file = candidates[0]
    else:
        raise FileNotFoundError(f"Path does not exist: {target_path}")

    # Find subtitle: prioritize _mix.srt, then standard .srt
    mix_srts = list(project_dir.glob("*_mix.srt"))
    if mix_srts:
        srt_file = mix_srts[0]
    else:
        all_srts = [f for f in project_dir.glob("*.srt") if "_mix" not in f.name]
        if all_srts:
            srt_file = all_srts[0]
        else:
            raise FileNotFoundError(f"No subtitle (.srt) found in project directory: {project_dir}")

    # Output file path
    base_name = re.sub(r"(_硬字幕|_软字幕)$", "", video_file.stem)
    output_file = project_dir / f"{base_name}_硬字幕.mp4"

    return video_file, srt_file, output_file


def burn_hardsub(video_path: Path, srt_path: Path, output_path: Path, use_gpu: bool = True):
    if not video_path.exists():
        raise FileNotFoundError(f"Input video does not exist: {video_path}")
    if not srt_path.exists():
        raise FileNotFoundError(f"Subtitle file does not exist: {srt_path}")

    # Escape path for FFmpeg subtitles filter on Windows
    srt_escaped = str(srt_path).replace("\\", "/").replace(":", r"\:")
    vf_arg = f"subtitles='{srt_escaped}':force_style='{DEFAULT_STYLE}'"

    temp_output = output_path.with_name(f"{output_path.stem}_temp.mp4")

    if use_gpu:
        codec_args = ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "23"]
    else:
        codec_args = ["-c:v", "libx264", "-crf", "20", "-preset", "medium"]

    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-vf", vf_arg,
        *codec_args,
        "-c:a", "copy",
        str(temp_output)
    ]

    print("=" * 72)
    print("🎬 硬字幕视频压制 (Burn Hardsub Pipeline)")
    print(f"📹 输入视频: {video_path.name}")
    print(f"📝 挂载字幕: {srt_path.name}")
    print(f"🎨 字幕样式: 65% 黑色半透明胶囊底板 (BorderStyle=3, Outline=4, 65% Black)")
    print(f"⚡ 硬件加速: {'NVIDIA NVENC (GPU)' if use_gpu else 'CPU (libx264)'}")
    print(f"🎯 输出目标: {output_path.name}")
    print("=" * 72)
    print("压制处理中，请稍候...")

    t0 = time.time()
    res = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = time.time() - t0

    if res.returncode != 0 or not temp_output.exists() or temp_output.stat().st_size < 100000:
        if temp_output.exists():
            temp_output.unlink()
        err_msg = res.stderr[-800:] if res.stderr else "Unknown FFmpeg error"
        raise RuntimeError(f"FFmpeg encoding failed with return code {res.returncode}:\n{err_msg}")

    # Overwrite final output safely
    if output_path.exists():
        output_path.unlink()
    temp_output.rename(output_path)

    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"✅ 压制完成！成片大小: {size_mb:.2f} MB | 总耗时: {elapsed:.1f} 秒 ({elapsed/60:.2f} 分钟)")
    print(f"📁 最终成片: {output_path}")
    print("=" * 72)
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Burn bilingual hard subtitles into 1080P video with GPU acceleration")
    parser.add_argument("target", help="Project directory or source video path")
    parser.add_argument("--srt", default="", help="Optional explicit SRT subtitle path")
    parser.add_argument("--output", default="", help="Optional explicit output MP4 path")
    parser.add_argument("--cpu", action="store_true", help="Force CPU libx264 encoding instead of GPU NVENC")
    args = parser.parse_args()

    target = Path(args.target)
    try:
        video_file, srt_file, output_file = find_project_files(target)
        if args.srt:
            srt_file = Path(args.srt)
        if args.output:
            output_file = Path(args.output)

        burn_hardsub(video_file, srt_file, output_file, use_gpu=not args.cpu)
        return 0
    except Exception as e:
        print(f"❌ 压制失败: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
