# 长文图文笔记创作智能体 (agent-image-text-note-creator)

> **专职负责“YouTube 视频素材处理”与“长文图文笔记（微信公众号 / 飞书《CC的知识库》/ 知乎轻改复用）”全生命周期管理的标准化智能体。**  
> 按 2026-12-26 架构拆分决策，**小红书图文笔记**与**推文帖子（X / 朋友圈 / 即刻）**已分别独立拆出为 [`agent-xhs-note-creator`](file:///E:/BaiduSyncdisk/WorkSpace/ForAgent/SKILLS-自媒体/agent-xhs-note-creator) 与 [`agent-short-post-creator`](file:///E:/BaiduSyncdisk/WorkSpace/ForAgent/SKILLS-自媒体/agent-short-post-creator)；**长文发布后的配套微信群推荐配文**继续留在本智能体阶段七/八收尾。

---

## 核心特性

1. **双轨解耦**：
   - **职责一：YouTube 视频素材处理** —— 下载、语义断句转录、双语 mix 翻译、可选硬字幕与 16:9 封面、无损整理纯净 MD、飞书云文档归档与 B 站链接回写（独立闭环，完成即停步）。
   - **职责二：长文图文笔记与《CC的知识库》管理** —— 按 `3.0 v1.4` 实行“统一表达底座 + 按发布出口分级开关 + 本地定稿/推飞书/推公众号三段解耦”：纯飞书出口走轻门禁（`-Mode feishu` + `--skip-wechat`），公众号出口走完整重门禁（`-Mode wechat` + 手动网页 Gemini 外审 `PASS` + `3.2` 双比例封面 + `3.4` 真机预览 + 微信群配文 + 三合一归档）。
2. **动态规范与配图标准**：
   - `scripts/spec_resolver.py` 自动锁定最新 `3.0` / `3.1` / `3.2` / `3.4` / `3.5`；
   - 正文概念图统一调用 `skill-whiteboard-watercolor-illustrator` 输出暖棉纸手绘白板水彩高清 PNG；真实软件/网页截图调用 `scripts/beautify_screenshots.py` 套半宽冷灰卡片（严禁对手绘白板图/SVG/故事图/封面/图表套壳）。
3. **单一源主文档与 `backup/` 时间戳归档**：
   - 项目根目录始终仅留 **1 份**源编辑 `.md`，旧版与旧形检报告按 `<原文件名>_<YYYYMMDDHHmm>.<扩展名>` 归档至 `backup/`。

---

## 目录结构

```text
agent-image-text-note-creator/
├── AGENT.md                       # ★智能体定义总纲（双轨工作流、红线、技能矩阵、System Prompt）
├── README.md                      # 本手册
├── assets/templates/              # 16:9 白底对称科技卡牌视频封面母版
├── configs/                       # default_template.json / audience_personas.json
├── knowledge/                     # 8 张核心指针路由卡（08 已迁至小红书智能体，10 已迁至推文智能体）
│   ├── 01_YouTube视频下载转录与双语SOP.md
│   ├── 02_转录文本整理与飞书云文档归档SOP.md
│   ├── 03_图文笔记写作规范与三链贯通引用.md
│   ├── 04_图文笔记审阅优化与dbskill方法论.md
│   ├── 05_图文笔记配图与视觉规范引用.md
│   ├── 06_阶段流转与断点接替SOP.md
│   ├── 07_图文笔记全流程质量自检清单.md
│   └── 09_图文笔记群推配文与发布后归档SOP.md
└── scripts/                       # spec_resolver / audit_wechat_article / beautify_screenshots / pipeline_doctor 等
```

---

## 目录分工

- **视频素材专用库**：`F:\BaiduNetdiskDownload\youtube_videos`
- **统一草稿箱（不分平台子目录）**：`E:\BaiduSyncdisk\WorkSpace\社交媒体\草稿箱`
- **长文知识库归档库**：`E:\BaiduSyncdisk\WorkSpace\社交媒体\图文笔记\知识库`（对应飞书 `CC的知识库`，`sync_feishu_wiki.py --space knowledge_base`）
- **宣发文案库**：`E:\BaiduSyncdisk\WorkSpace\社交媒体\社群运营\宣发文案\图文笔记`
