#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
Pipeline Doctor for Image-Text Note Creator Agent (agent-image-text-note-creator).
Decoupled Dual-Track Architecture & Directory Responsibilities:
  Track A: 视频素材处理全流程 (Video Asset Pipeline: Steps 1.1 -> 1.2 -> 1.3 独立闭环)
    - 专用根目录: F:\BaiduNetdiskDownload\youtube_videos
    - V0: 仅有 URL / 未开始
    - V1: 视频已下载，待 ASR 语义转录与 mix 双语翻译
    - V2: 音视频与字幕就绪，待整理纯净 MD
    - V3: 纯净 MD 已整理，待执行步骤 1.3 上传飞书个人云文档完成素材归档闭环 🏁
    - V3-CLOSED: 飞书归档与索引卡齐备，已回写 B 站转发链接 (全流程终态闭环 🏁)
  Track B: 图文笔记创制全流程 (Note Creation Pipeline: Steps 1.4 -> 1.5 -> 1.6 独立按需启动)
    - 专用根目录: E:\BaiduSyncdisk\WorkSpace\社交媒体\草稿箱
    - N0: 未启动 (按需独立启动：并非所有视频都需要转写为图文笔记)
    - N1: 图文笔记已起草 (核验 Canonical 头部契约与唯一源主文档)
    - N2 / N2-REVIEWED: 本地查形 (audit_wechat_article.ps1) + 创作者手动网页 Gemini 外审 (《3.5 v1.1》单代码块, 存档 reviews/, 旧版入 backup/)
    - N3: 视觉配图与伴生 JSON / 本地预览 wechat_preview.html 就绪
    - N4: 公众号草稿与飞书已推送（附微信群配文候选）
    - N4-ARCHIVED: 发布后三合一归档闭环（本地知识库/社媒动态 + 飞书Wiki + 宣发文案库）🏁

Usage:
  python pipeline_doctor.py <project_dir_or_md_file>
"""

import os
import sys
import re
import json
import argparse
from pathlib import Path

try:
    from spec_resolver import resolve_all_specs, parse_version_tuple
except ImportError:
    try:
        from .spec_resolver import resolve_all_specs, parse_version_tuple
    except Exception:
        resolve_all_specs = None
        parse_version_tuple = None


def diagnose_note_project(target: Path) -> dict:
    if target.is_file():
        project_dir = target.parent
        designated_file = target
    else:
        project_dir = target
        designated_file = None

    if not project_dir.exists():
        return {
            "error": f"Path does not exist: {project_dir}",
            "status": "UNKNOWN",
        }

    all_files = list(project_dir.iterdir()) if project_dir.is_dir() else [target]
    
    videos = [f for f in all_files if f.suffix.lower() in (".mp4", ".mkv", ".webm", ".avi", ".mov")]
    txt_files = [f for f in all_files if f.suffix.lower() == ".txt" and not re.search(r"形检报告|audit", f.name, re.IGNORECASE)]
    srts = [f for f in all_files if f.suffix.lower() == ".srt"]
    mix_srts = [f for f in srts if "_mix" in f.name.lower()]
    standard_srts = [f for f in srts if "_mix" not in f.name.lower()]
    # Filter valid markdown files (ignoring temp feishu-import files and backups)
    md_files = [f for f in all_files if f.suffix.lower() == ".md" and not re.search(r"副本|backup|飞书导入", f.name, re.IGNORECASE)]

    # Distinguish Transcript MD from Note MD (excluding README.md, stage-7 _公网图片.md derived files, and helper notes)
    transcript_mds = []
    note_mds = []
    public_url_mds = []
    for md in md_files:
        low_name = md.name.lower()
        if low_name == "readme.md" or low_name == "诊断报告.md" or re.match(r"^(00|01|02)_", low_name):
            continue
        if md.stem.endswith("_公网图片"):
            public_url_mds.append(md)
            continue
        try:
            head_sample = md.read_text(encoding="utf-8", errors="ignore")[:1200]
            if ("视频链接：" in head_sample or "发布日期：" in head_sample) and ("核心受众" not in head_sample and "一句话价值" not in head_sample):
                transcript_mds.append(md)
            else:
                note_mds.append(md)
        except Exception:
            note_mds.append(md)

    reviews_dir = project_dir / "reviews"
    review_files = sorted(reviews_dir.glob("*.md")) if reviews_dir.exists() else []
    review_passed = False
    for rf in review_files:
        try:
            if re.search(r"PASS|复审通过|建议通过", rf.read_text(encoding="utf-8", errors="ignore")):
                review_passed = True
                break
        except Exception:
            pass

    backup_dir = project_dir / "backup"
    backup_files = [f for f in backup_dir.iterdir() if f.is_file()] if backup_dir.exists() else []

    attachments_dir = project_dir / "attachments"
    if not attachments_dir.exists():
        fallback = project_dir / "Attachments"
        if fallback.exists():
            attachments_dir = fallback

    attachment_files = list(attachments_dir.iterdir()) if attachments_dir.exists() else []
    svgs = [f for f in attachment_files if f.suffix.lower() == ".svg"]
    pngs = [f for f in attachment_files if f.suffix.lower() == ".png"]
    cover_imgs = [f for f in attachment_files if "cover" in f.name.lower() and f.suffix.lower() in (".png", ".jpg", ".jpeg")]
    has_preview_html = any(f.name.lower() == "wechat_preview.html" for f in all_files)
    audit_reports = [f for f in all_files if "形检报告" in f.name]
    companion_jsons = [f for f in all_files if f.suffix.lower() == ".json" and not f.name.startswith("package") and "feishu" not in f.name.lower()]
    feishu_results = [f for f in all_files if "feishu.upload.result.json" in f.name.lower()]

    # Check Track A: Video Processing Pipeline (1.1 -> 1.2 -> 1.3)
    track_a_status = "V0"
    track_a_desc = "未开始"
    track_a_next = ""

    if videos or standard_srts or txt_files:
        if not standard_srts or not txt_files:
            track_a_status = "V1-A"
            track_a_desc = "视频已下载，待进行声学与语义转录 (步骤 1.1)"
            track_a_next = f"调度 skill-audio-transcriber 提取 TXT 与语义 SRT"
        elif not mix_srts:
            track_a_status = "V1-B"
            track_a_desc = "ASR转录完成，待翻译双语混合字幕 (步骤 1.1)"
            track_a_next = f"调度 skill-srt-translate: 翻译生成英中对照 mix 字幕"
        elif not transcript_mds:
            track_a_status = "V2"
            track_a_desc = "音视频与字幕齐全，待整理纯净 MD (步骤 1.2)"
            track_a_next = f"运行 scripts/format_transcript_md.py 整理同名纯净 MD 文档（带发布日期与源URL）"
        elif feishu_results:
            feishu_url = ""
            try:
                res_data = json.loads(feishu_results[0].read_text(encoding="utf-8"))
                feishu_url = res_data.get("import_result", {}).get("url", "")
            except Exception:
                pass
            has_readme = (project_dir / "README.md").exists()
            has_bili = False
            bili_url = ""
            if has_readme:
                readme_text = (project_dir / "README.md").read_text(encoding="utf-8", errors="ignore")
                m_bili = re.search(r"https?://(?:www\.)?bilibili\.com/video/[a-zA-Z0-9]+", readme_text)
                if m_bili:
                    has_bili = True
                    bili_url = m_bili.group(0)
            if not has_bili and transcript_mds:
                t_text = transcript_mds[0].read_text(encoding="utf-8", errors="ignore")[:1000]
                m_bili = re.search(r"转发链接：\s*(https?://(?:www\.)?bilibili\.com/video/[a-zA-Z0-9/]+)", t_text)
                if m_bili:
                    has_bili = True
                    bili_url = m_bili.group(1).strip()

            readme_str = "已建立 README.md 索引卡" if has_readme else "待建立 README.md 索引卡"
            bili_str = f"已回写B站转发链接" if has_bili else "待回写B站转发链接"
            
            if has_bili:
                track_a_status = "V3-CLOSED"
                track_a_desc = f"飞书归档与索引卡齐备，{bili_str} (职责一全流程终态闭环 🏁)"
                track_a_next = f"全链路终态交付。飞书: {feishu_url} | B站: {bili_url}"
            else:
                track_a_status = "V3-DONE"
                track_a_desc = f"已完成飞书云文档归档，{readme_str}，待创作者手动发布后回写B站链接"
                track_a_next = f"素材已沉淀入库。待创作者在B站手动发布后，将播放链接发给智能体回写完成终态闭环。"
        else:
            track_a_status = "V3"
            track_a_desc = "本地转录文本整理完毕，待执行飞书云文档备份 (步骤 1.3 完成闭环)"
            track_a_next = f"调度 skill-md-publish-wechat-feishu 将 '{transcript_mds[0].name}' 导入飞书个人云文档归档（完成素材处理闭环）"

    # Check Track B: Note Writing & Review Pipeline (1.4 -> 1.5 -> 1.6)
    track_b_status = "N0"
    track_b_desc = "未启动 (按需独立职责：非所有视频都需要转写为图文笔记)"
    track_b_next = "若需要将此素材开发为图文笔记，可发起步骤 1.4 撰写深度长文。"
    header_check_warnings = []

    primary_note_md = note_mds[0] if note_mds else (designated_file if designated_file and designated_file.suffix.lower() == ".md" and designated_file not in transcript_mds else None)

    if len(note_mds) > 1:
        extra_names = ", ".join(f.name for f in sorted(note_mds))
        header_check_warnings.append(
            f"多主文档违例: 根目录存在 {len(note_mds)} 份源编辑主文档 ({extra_names}) -> 根目录仅允许保留 1 份，请将历史版本移入 backup/<原文件名>_<YYYYMMDDHHmm>.<扩展名>"
        )

    if primary_note_md and primary_note_md.exists():
        try:
            content = primary_note_md.read_text(encoding="utf-8", errors="ignore")
            lines = [line.strip() for line in content.splitlines() if line.strip()]
            
            has_cover = any("![" in l and "cover" in l.lower() for l in lines[:10])
            h1_lines = [l for l in lines if l.startswith("# ") and not l.startswith("##")]
            has_meta = "核心受众" in content and "一句话价值" in content
            has_div = "---" in content

            if not has_cover:
                header_check_warnings.append("头部缺少 ![[attachments/cover.png]] 封面占位")
            if len(h1_lines) != 1:
                header_check_warnings.append(f"H1 主标题数量异常 ({len(h1_lines)} 个)，必须唯一")
            if not has_meta:
                header_check_warnings.append("头部 metadata 缺少 '核心受众' 或 '一句话价值'")
            if not has_div:
                header_check_warnings.append("缺少 '---' 头部与正文隔离分割线")

            if header_check_warnings:
                track_b_status = "N1-WARN"
                track_b_desc = "图文笔记存在根目录多主文档或 Canonical MD 头部违规"
                track_b_next = "先清零上述规范预警（唯一源主文档留根目录，旧版入 backup/<原名>_<YYYYMMDDHHmm>.<ext>；修正 Cover -> H1 -> Metadata -> ---）"
            elif feishu_results or public_url_mds:
                in_kb = any(part in ("知识库", "社媒动态") for part in project_dir.resolve().parts)
                if in_kb:
                    track_b_status = "N4-ARCHIVED"
                    track_b_desc = "已完成全网发布与三合一归档闭环 (本地已归位知识库/社媒动态 🏁)"
                    track_b_next = "核验飞书节点已迁入 CC的知识库 对应板块、终选群推文案已入 社群运营/宣发文案/图文笔记/"
                else:
                    track_b_status = "N4"
                    track_b_desc = "草稿箱与飞书云文档已推送就绪 (待顺手交付群推配文并在发布后归档)"
                    track_b_next = "顺手生成 2~3 版微信群推荐配文；创作者在后台发布并选定文案后执行阶段八三合一归档"
            elif not cover_imgs and not svgs and not companion_jsons:
                if review_passed:
                    track_b_status = "N2-REVIEWED"
                    track_b_desc = "外审已签署 PASS，待进入阶段五视觉配图工程 (步骤 1.6)"
                    track_b_next = "依据 3.2 规范设计 2.35:1/1:1 双比例封面与 SVG 图表，并对实操截图完成隐私脱敏"
                elif review_files:
                    track_b_status = "N2-REVISING"
                    track_b_desc = f"已有 {len(review_files)} 轮外审记录 (待收敛至 PASS)"
                    track_b_next = "按最新 reviews/ 意见改稿（先将旧版移入 backup/ ➔ 改稿 ➔ 重跑 audit_wechat_article.ps1 ➔ 输出复审提示词 D 交创作者手动复审）"
                else:
                    track_b_status = "N2"
                    track_b_desc = "图文笔记初稿就绪，待执行形义分离查形与创作者手动 Gemini 外审 (步骤 1.5)"
                    track_b_next = "1. 运行 scripts/audit_wechat_article.ps1 查形（🔴==0）；2. 输出上传文件清单（3.5 v1.1 + 唯一源主文档）与单代码块固化提示词 C 交创作者手动外审"
            elif not has_preview_html:
                track_b_status = "N3-WAIT-PREVIEW"
                track_b_desc = "配图已备齐，待生成本地近真机预览 wechat_preview.html 进行第四轮门禁验收"
                track_b_next = "运行发布技能 --preview-only 生成 wechat_preview.html，对照 3.4 规范终审 Go 后方可发布"
            else:
                track_b_status = "N3"
                track_b_desc = "配图与本地真机预览 wechat_preview.html 已就绪 (待全网分发)"
                track_b_next = "在浏览器核验 wechat_preview.html 无误后，调度发布技能推送公众号与飞书"
        except Exception as e:
            header_check_warnings.append(f"读取笔记 Markdown 失败: {e}")

    return {
        "project_dir": str(project_dir),
        "track_a": {
            "status": track_a_status,
            "desc": track_a_desc,
            "next": track_a_next,
            "assets": {
                "videos": [f.name for f in videos],
                "txt": [f.name for f in txt_files],
                "srt": [f.name for f in standard_srts],
                "mix_srt": [f.name for f in mix_srts],
                "transcript_md": [f.name for f in transcript_mds],
            }
        },
        "track_b": {
            "status": track_b_status,
            "desc": track_b_desc,
            "next": track_b_next,
            "assets": {
                "note_md": [f.name for f in note_mds],
                "public_url_md": [f.name for f in public_url_mds],
                "svg_count": len(svgs),
                "png_count": len(pngs),
                "companion_json": [f.name for f in companion_jsons],
                "reviews_count": len(review_files),
                "review_passed": review_passed,
                "backup_count": len(backup_files),
            },
            "warnings": header_check_warnings
        }
    }


def main():
    parser = argparse.ArgumentParser(description="Pipeline Doctor for Dual-Track Note Creator Agent")
    parser.add_argument("target", help="Project directory or markdown file path")
    parser.add_argument("--json", action="store_true", help="Output raw JSON format")
    args = parser.parse_args()

    target_path = Path(args.target)
    diag = diagnose_note_project(target_path)

    if args.json:
        print(json.dumps(diag, ensure_ascii=False, indent=2))
        return 0

    print("=" * 76)
    print("🩺 图文笔记创制专家 · 双轨资产诊断 (Pipeline Doctor)")
    print(f"📁 项目路径: {diag['project_dir']}")
    print("=" * 76)

    ta = diag["track_a"]
    print(f"🎥 职责一：YouTube 视频素材处理流水线 (Steps 1.1 -> 1.2 -> 1.3 独立闭环)")
    print(f"   ▶ 当前阶段: [{ta['status']}] {ta['desc']}")
    print(f"   ▶ 视频文件: {ta['assets']['videos'] or '无'}")
    print(f"   ▶ 文本字幕: TXT: {len(ta['assets']['txt'])} | 语义SRT: {len(ta['assets']['srt'])} | 双语mix: {len(ta['assets']['mix_srt'])}")
    print(f"   ▶ 整理文稿: {ta['assets']['transcript_md'] or '无'}")
    if ta["next"]:
        print(f"   👉 建议动作: {ta['next']}")

    print("-" * 76)

    tb = diag["track_b"]
    print(f"📰 职责二：图文笔记撰写与审阅把关 (Steps 1.4 -> 1.5 -> 1.6 独立按需启动)")
    print(f"   ▶ 当前状态: [{tb['status']}] {tb['desc']}")
    print(f"   ▶ 源主文档: {tb['assets']['note_md'] or '未创建'} (衍生公网版: {tb['assets']['public_url_md'] or '无'} | backup归档: {tb['assets']['backup_count']} 份)")
    print(f"   ▶ 外审留痕: {tb['assets']['reviews_count']} 轮 ({'已PASS' if tb['assets']['review_passed'] else '未PASS/未外审'})")
    print(f"   ▶ 视觉资产: SVG {tb['assets']['svg_count']} 张 | PNG {tb['assets']['png_count']} 张 | 元数据 JSON: {len(tb['assets']['companion_json'])}")
    if tb["warnings"]:
        for w in tb["warnings"]:
            print(f"   ⚠️ 规范预警: 🔴 {w}")
    print(f"   👉 说明与建议: {tb['next']}")

    print("=" * 76)
    return 0


if __name__ == "__main__":
    sys.exit(main())
