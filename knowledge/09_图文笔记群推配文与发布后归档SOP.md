# 知识卡片 09：图文笔记群推配文与发布后三合一归档 SOP

> **知识定位**：本卡片定义微信公众号长文在**阶段七推送草稿/飞书后顺手产出微信群配文**，以及**创作者在后台正式发布后完成“本地知识库 + 飞书知识库 + 宣发文案库”三合一终态归档**的收尾动作标准（小红书图文在归档至 `社媒动态/` 后如顺带发微信群，亦可复用第 2 节群推配文规范）。  
> **生产规范源文件 (Source of Truth)**：  
> * 全流程 SOP：[`3.0 长文图文笔记全流程生产SOP_v1.4.md`](file:///E:/BaiduSyncdisk/WorkSpace/社交媒体/创作规范/图文笔记创作/长文图文笔记/3.0%20长文图文笔记全流程生产SOP_v1.4.md)（阶段七与阶段八）  
> * 群推文案规范：[`图文笔记微信社群转发与推广文案规范_v1.0.md`](file:///E:/BaiduSyncdisk/WorkSpace/社交媒体/社群运营/docs/图文笔记微信社群转发与推广文案规范_v1.0.md)  
> * 知识库共享同步脚本：[`sync_feishu_wiki.py`](file:///E:/BaiduSyncdisk/WorkSpace/社交媒体/图文笔记/sync_feishu_wiki.py)（按空间分治：本智能体专职管辖 **`CC的知识库`** `--space knowledge_base`；`CC的工具箱` 由 `agent-product-marketing-specialist` 依 [`2.9 SOP`](file:///E:/BaiduSyncdisk/WorkSpace/社交媒体/产品营销/岗位说明与SOP/2.9%20图文笔记与飞书知识库同步管理SOP.md) 独立管辖）

---

## 一、 阶段 7.5（顺手交付）：生成微信群转发配文候选

每次执行完阶段七（上传微信草稿箱 + 无损导入飞书个人云文档）汇报交付结果时，**顺手基于定稿正文提炼 2~3 版微信群推荐配文**供创作者直接选用（不打断节奏，不自动发群）：

1. **主推「节奏分层版」（CC 首选 Style DNA）**：
   ```text
   ✨ [1 句话亮出产品/话题优势与读者核心收益],
   🔑 [1 句话点破使用门槛或卡住大多数人的痛点],
   👇 我写了篇攻略，分享如何解决这个问题！

   如果你觉得有帮助，感谢点赞支持下！👍
   ```
2. **硬性格式红线**：
   * 彻底去除 `**`、`###`、`[]()` 等所有 Markdown 语法符号；
   * 严格控制在 **3~4 个功能性中性 Emoji**（`✨`/`🔑`/`👇`/`👍`/`💡`/`📖`），杜绝微商浮夸表情；
   * 提示创作者在群内**先发这条带 `👇` 配文，紧接着转发公众号文章卡片**；
   * 若创作者自己提供了定稿原话并只要求润色样式，**正文措辞必须一字不改**。

---

## 二、 阶段 8（发布后终态闭环）：三合一归档工作流

当创作者反馈“公众号已发布”（并指定选中的配文方案或归属知识库分类）时，按序执行以下 3 项归档，缺一不可：

### 动作 1：本地目录无损迁移至知识库
* **源路径**：`E:\BaiduSyncdisk\WorkSpace\社交媒体\草稿箱\<笔记目录>`
* **目标路径**：`E:\BaiduSyncdisk\WorkSpace\社交媒体\图文笔记\知识库\<对应分类>\<笔记目录>`（当前分类包括 `AI智能体应用基础`、`AI智能体进阶技巧`、`实战案例`、`OPC`）。
* **Windows 防锁盘技巧**：若网盘同步进程或本地浏览的 `wechat_preview.html` 占用目录读句柄导致 `Move-Item` 报 `Access denied`，使用 Python `shutil.copytree` 拷贝至目标路径 ➔ **逐文件校验 SHA256 全量相等** ➔ 再自底向上删除草稿箱原文件与空目录。

### 动作 2：飞书云文档迁入 `CC的知识库` 对应板块并刷新同步账本
* **读取凭证 token**：从 `<笔记目录>/*_公网图片.feishu.upload.result.json` 读取导入生成的 `token`（`obj_token`）；
* **目标知识空间（`CC的知识库`，本智能体专属管辖）**：`space_id = 7560554902473195521`（注：`CC的工具箱` `7339239524175724572` 及 `CC的标准技能与智能体一览` 单页由产品营销智能体独立管辖）：
  * `AI智能体应用基础` 根板块节点：`Wd24wxT2tiHaiwkgGWMcL4W0nMe`
  * `AI智能体进阶技巧` 根板块节点：`KmPTw4nSHiyQvpkT62Ycki05n6b`
  * `实战案例` 根板块节点：`HgLPwO28QiIKgokk7Zec55cunaf`
  * `OPC` 根板块节点：`EeOKwolePirFQhkEezEc68PGnEe`
* **迁入接口**：以 `user` 身份调用 `lark-cli wiki +move --obj-type docx --obj-token <DOC_TOKEN> --target-space-id 7560554902473195521 --target-parent-token <PARENT_TOKEN>`（或通过已授权用户 OAuth 调 `POST /open-apis/wiki/v2/spaces/{space_id}/nodes/move_docs_to_wiki` 并轮询至 `status: 0`），返回最终 Wiki 链接 `https://j1rmhgdlcjb.feishu.cn/wiki/<node_token>`。
* **刷新知识库同步账本与日常运维（★ `CC的知识库` 专属职责）**：
  * 完成迁入后，立即运行共享脚本认领纳管并核验看板：
    ```bash
    python E:\BaiduSyncdisk\WorkSpace\社交媒体\图文笔记\sync_feishu_wiki.py refresh
    python E:\BaiduSyncdisk\WorkSpace\社交媒体\图文笔记\sync_feishu_wiki.py status --space knowledge_base
    ```
  * 日常修改已归档长文后，使用 `diff --space knowledge_base` 侦测变更并在既有 `node_token` 上原地更新（再执行 `push "<笔记名>"` 刷新 MD5），**严禁重复新建 Wiki 节点或破坏 URL 永久保活第一律**。

### 动作 3：终选群推文案归档至 `社群运营/宣发文案/图文笔记/`
* **严格物理隔离**：**严禁把宣发文案 `.md` 写进原文章文件夹根目录**（保护“根目录唯一源主文档”校验不报多文档违例）。
* **方案 A 标准落盘**：
  1. 写入 `E:\BaiduSyncdisk\WorkSpace\社交媒体\社群运营\宣发文案\图文笔记\YYYYMMDD_<主题>_宣发文案.md`（若创作者后续补充私聊/朋友圈版本，在同一文件内用 `## 📱 微信群` / `## 💬 微信私聊` / `## 🌐 朋友圈` 分节追加）；
  2. 记录双向链接（本地知识库文章相对路径 + 飞书 Wiki 直链）与本篇提炼的 Style DNA；
  3. 刷新总台账 [`社群运营/宣发文案/README.md`](file:///E:/BaiduSyncdisk/WorkSpace/社交媒体/社群运营/宣发文案/README.md) 表格与 [`社群运营/CHANGELOG.md`](file:///E:/BaiduSyncdisk/WorkSpace/社交媒体/社群运营/CHANGELOG.md)。
