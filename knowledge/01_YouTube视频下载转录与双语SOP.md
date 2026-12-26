# 知识卡片 01：YouTube 视频下载转录与双语翻译 SOP

> **定位**：指导智能体按标准化参数调度外部成熟技能，实现从 YouTube 播放链接到本地无损视频、全文字级与语义时间戳字幕提取、以及双语混合字幕翻译的确定性全流程。

---

## 一、关联技能与物理路径

| 环节 | 调度技能 | 技能物理路径 | 核心产物 |
| :--- | :--- | :--- | :--- |
| **视频下载** | `skill-video-download` | `E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\skill-video-download` | `<视频名>.mp4` (1080P DASH 混流) |
| **双模转录** | `skill-audio-transcriber` | `E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\skill-audio-transcriber` | `<视频名>.txt` 全文 + `<视频名>.srt` (语义断句) |
| **字幕翻译** | `skill-srt-translate` | `E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\skill-srt-translate` | `<视频名>_mix.srt` (英中双语对照) |
| **硬字幕压制** | `burn_hardsub.py` (NVENC 硬件加速) | `agent-image-text-note-creator/scripts` | `<视频名>_硬字幕.mp4` (双语画面成片，65% 黑色微透胶囊底板) |
| **视频封面设计** | 视频封面设计母版与脚本 (`generate_video_cover.py`) | `agent-image-text-note-creator/scripts` | `<视频名>_封面.png` (16:9 1080P 白底科技牌封面) |
| **发布链接回写** | 智能体规范回写 / `format_transcript_md.py` | 本地回写契约 | 正文 MD 与 `README.md` 补齐 B 站转发链接 (全流程最终闭环 🏁) |

---

## 二、标准执行流程 (SOP)

> [!IMPORTANT]
> **【目录职责分工与解耦原则 (Directory Responsibility Separation)】**：
> 下载并处理的 YouTube 视频**不一定要写成图文笔记**。因此，自媒体资产的存储路径必须严格按职责解耦：
> 1. **YouTube 视频素材库 (`F:\BaiduNetdiskDownload\youtube_videos`)**：专职存放所有下载并处理的视频原片、ASR纯文本、语义断句SRT、双语mix.srt、硬字幕成片、16:9发布封面、整理后MD及飞书归档README索引卡。所有视频素材在此独立闭环，不污染图文草稿空间。
> 2. **图文笔记草稿发布箱 (`E:\BaiduSyncdisk\WorkSpace\社交媒体\草稿箱`)**：仅存放处于草稿状态的图文笔记（长文笔记MD、正文SVG插图、伴生JSON及发布配图），等待后续审阅与全网分发。仅当创作者明确要求将某个视频素材转写为深度图文笔记时，才在草稿箱中独立新建图文项目，跨目录引用视频库中的转录文稿。

### 步骤 1：创建项目专属目录并下载视频
1. 在 YouTube 视频专用存储根目录 `F:\BaiduNetdiskDownload\youtube_videos` 下新建专属子文件夹。文件夹命名规范：`[博主名 - 频道] 视频英文/中文标题 [视频ID]`（例如 `[Theo - t3.gg] Your prompts kinda suck [m-B3jIMMmUE]`）。
2. 调用 `skill-video-download` 执行下载：
   ```bash
   python "E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\skill-video-download\scripts\download_video.py" "<YOUTUBE_URL>" --quality 1080p --format mp4 --output-dir "F:\BaiduNetdiskDownload\youtube_videos\<项目文件夹>"
   ```
3. 检查确认生成 `.mp4` 文件且体积非空。

### 步骤 2：声学提取与语义组句转录
1. 智能体必须采用 **语义模式 (`--srt-mode semantic`)** 进行转录，先通过 FunASR 提取毫秒级基准，再由 MiniMax 语义模型大分块断句，保证字幕符合阅读自然停顿：
   ```bash
   python "E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\skill-audio-transcriber\scripts\chunked_transcribe.py" "F:\BaiduNetdiskDownload\youtube_videos\<项目文件夹>\<视频名>.mp4" --format all --srt-mode semantic
   ```
2. 校验同名同路径下生成 `<视频名>.txt`（全文文本）和 `<视频名>.srt`（语义时间戳字幕）。

### 步骤 3：字幕翻译（强制双语混合 mix 模式）
1. 依循用户要求与规范，翻译字幕必须使用 **`mix` 模式（保留源语言 + 追加中文翻译）**，严禁使用 `replace` 单语替换模式，确保后续对照核验与精读对照：
   ```bash
   # 加载 skill-srt-translate，解析 SRT 并由智能体上下文高质量翻译
   python "E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\skill-srt-translate\scripts\parse_srt.py" "<源srt路径>" "$env:TEMP\srt_entries.json"
   # 翻译完成后写回：
   python "E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\skill-srt-translate\scripts\write_srt.py" "$env:TEMP\translated_entries.json" "F:\BaiduNetdiskDownload\youtube_videos\<项目文件夹>\<视频名>_mix.srt" --mode mix
   ```
2. 确认生成 `<视频名>_mix.srt`。

### 步骤 4：双语画面硬字幕压制（按需调用，GPU 硬件加速）
若用户需要将双语混合字幕直接烧录到视频画面中（便于外部全平台分发、微信直接预览或跨播放器无缝播放），必须采用 **RTX GPU NVENC 硬件压制**，并应用经严格视觉校准的标准字幕样式（65% 黑色深度半透明胶囊底板，亮暗场景全适配，避免亮景字迹辨识度下降或暗景突兀）：
1. **标准字幕样式参数**：
   - 字体：`Fontname=Arial`（英文紧凑优雅，中文自动平滑回退至微软雅黑）
   - 字号：`Fontsize=16`（大小克制适中，匹配 1080P 视野）
   - 边框与底板：`BorderStyle=3`（Opaque Box 黑色半透明胶囊底板模式）
   - 胶囊边距 (Padding)：`Outline=4`（向外扩展 4px 呼吸边距，圆润包裹两行双语字幕）
   - 底板颜色与透光度：`OutlineColour=&H55000000, BackColour=&H55000000`（纯黑 65% 深度半透明，35% 透光率，暗景融洽、亮景白字极度清晰）
   - 阴影：`Shadow=0`（彻底剔除模糊投影，保持纯粹胶囊轮廓）
   - 位置：`MarginV=18, Alignment=2`（底部居中，贴近底沿，杜绝遮挡主体手部与关键画面）
2. **标准压制命令（一键脚本执行）**：
   智能体与创作者可直接调用专属自动化压制脚本（自动探查原片与双语 `_mix.srt`，免除复杂路径转义）：
   ```bash
   python "E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\agent-image-text-note-creator\scripts\burn_hardsub.py" "F:\BaiduNetdiskDownload\youtube_videos\<项目文件夹>"
   ```
3. **底层 FFmpeg 命令行模板**：
   ```bash
   ffmpeg -y -i "<原视频名>.mp4" -vf "subtitles='temp_sub.srt':force_style='Fontname=Arial,Fontsize=16,PrimaryColour=&H00FFFFFF,BorderStyle=3,Outline=4,OutlineColour=&H55000000,BackColour=&H55000000,Shadow=0,Alignment=2,MarginV=18'" -c:v h264_nvenc -preset p4 -cq 23 -c:a copy "<原视频名>_硬字幕.mp4"
   ```
4. **安全规范**：严禁覆盖原无损视频，输出产物统一命名为 `<原视频名>_硬字幕.mp4`。

### 步骤 5：视频发布封面设计（按需调用，视觉物料就绪）
> **定位**：紧接在双语硬字幕成片压制完成之后，为用户手动在各大视频平台发布提供高质感 16:9 标准视觉物料。

1. **视觉设计规范（确定性母版）**：
   - **画幅比例**：16:9 标准横版视频封面（`1920x1080`）；
   - **白底科技卡牌**：顶部采用高对比纯白科技牌，两侧带对称浅灰科技电路走线（彻底剔除第三方图标），底部带柔和景深微阴影；
   - **原片纯净背景**：从无损原视频中抽取代表性表情手势帧（1080P 无字幕），人物适度下沉，留出自然呼吸间距；
   - **黑体高对比排版**：第一行主标题（英文大标，建议 Arial Black，字号 68），第二行副标题（中文解析，建议微软雅黑粗体，字号 60），水平垂直居中。
2. **专属执行工具与资产**：
   - 模版底图：`agent-image-text-note-creator/assets/templates/clean_tech_banner_1920.png`
   - 生成脚本：`agent-image-text-note-creator/scripts/generate_video_cover.py`
3. **标准调用命令**：
   ```bash
   python "E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\agent-image-text-note-creator\scripts\generate_video_cover.py" \
     -v "<项目文件夹>\<视频名>.mp4" \
     --ts "00:00:18.5" \
     --line1 "Your Prompts Kinda Suck" \
     --line2 "为什么你写的提示词都不太行？" \
     -o "<项目文件夹>\<视频名>_封面.png"
   ```
4. **产物契约**：在视频项目文件夹下输出 `<视频名>_封面.png`。

> [!IMPORTANT]
> **【用户自主发布边界原则 (Manual Publishing Boundary)】**：
> 考虑到哔哩哔哩等视频平台发布涉及真实账号登录、发布后修改成本高、标题/标签/分区/简介需创作者依实时热点精细把控，且发布频次不高，**视频发布不纳入智能体自动化管线，完全交由用户手动登录平台操作**。
> 智能体在视频成片侧的交付到生成 `<视频名>_硬字幕.mp4` 与 `<视频名>_封面.png` 即告完毕；用户直接取用这两大成品物料即可在 B 站创作者中心手动投稿。

### 步骤 6：平台转发链接回写与终态归档（职责一最终环节 🏁）
> **定位**：创作者手动将成片与封面发布至哔哩哔哩后，将平台生成的公开播放链接（如 `https://www.bilibili.com/video/BV...`）发送给智能体。智能体将其作为“转发链接”精准回写至本地转录 MD 与 `README.md` 索引卡，作为整个 YouTube 视频素材处理全流程的**最终闭环标志**。后续所有 YouTube 视频素材处理均严格遵循此流程闭环。

1. **回写位置与格式契约**：
   - **转录正文 MD 头部**：在 `- 视频链接：https://www.youtube.com/...` 下方紧随追加一行 `- 转发链接：https://www.bilibili.com/video/...`。
   - **项目索引卡 `README.md`**：在核心元数据表格中，在 `**YouTube 原片**` 行下方追加 `**B站转发链接**` 表格行，并将状态更新为已发布。
2. **执行指令与自动化支持**：
   - 当创作者发送 B 站链接时（例如：`这是B站发布的链接：https://www.bilibili.com/video/BV...，请回写`），智能体自动执行上述两处回写；
   - 若由脚本重新生成 MD 时，通过 `--forward-url` 参数直接传入：
     ```bash
     python "E:\BaiduSyncdisk\WorkSpace\ForAgent\SKILLS-自媒体\agent-image-text-note-creator\scripts\format_transcript_md.py" "<TXT路径>" --date "<发布日期>" --url "<原片URL>" --forward-url "<B站URL>"
     ```
3. **闭环汇报**：
   - 确认回写完成，向创作者汇报：“原片信源、本地成片、飞书云归档与 B 站转发链接已全部沉淀闭环”。
