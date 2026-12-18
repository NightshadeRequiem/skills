---
name: wechat-article-assistant
display_name: 微信公众号排版助手
display_name_en: WeChat Article Layout Assistant
description: 微信公众号文章创作与排版助手。当用户说"写公众号文章"、"公众号排版"、"给我的公众号文章润色/评分/排版"或涉及微信公众号文章的标题评分、内容审计、起草、插图、HTML 模板排版、一键复制到公众号编辑器等场景时使用本 Skill。涵盖从题目评分到成品 HTML 交付的完整七阶段工作流。
description_zh: 微信公众号文章创作与排版助手，覆盖标题评分、内容审计、起草、自我核查、插图、43 套模板排版与一键复制到公众号编辑器的完整工作流。
description_en: WeChat Official Account article writing and layout assistant, covering title scoring, content auditing, drafting, self-review, illustration, 43-theme HTML template layout, and one-click copy into the WeChat editor.
category: writing
version: 1.0.0
author: ACKS Studio
agent_created: true
---

# 微信公众号排版助手（wechat-article-assistant）

## 概述

本 Skill 固化一套完整的微信公众号文章工作流：从标题评分、内容审计、起草、自我核查、插图讨论，到模板排版与成品 HTML 交付。用户说"写公众号文章"或"排版"时，按下述流程工作。

**默认终点是成品 HTML（或公众号草稿箱），绝不主动发布。** 发布类动作必须作者明确说出"发布"二字。

## 模板库（已就绪，直接使用，不要重新造）

上游镜像源（**仅在刷新时使用，日常不访问**）：`https://dshdisk.acks.com.cn/muse/wechat-templates/`

- 索引文件（本地副本：`templates/index.json`）：`https://dshdisk.acks.com.cn/muse/wechat-templates/index.json`
- 索引为数组，每项字段：`n`（编号 01~43）、`id`（如 t01）、`themeId`、`name`（如"金色 · 经典"）、`accent`（主题色）、`mode`（light/dark）、`description`（风格描述与适用场景）、`url`（该模板单 HTML 文件地址）。
- 模板文件命名规则：`tNN-<slug>.html`，例如 `t01-gold.html`、`t30-milestone-wechat-light.html`。

每个模板是独立完整的单 HTML 文件，包含三部分：
1. 文件头部的 HTML 注释，内含 JSON（带 `"spec": "TEMPLATE-SPEC v1"` 标识）：模板编号、名称、主题色、明暗模式、风格描述，以及 `elementStyles`（各元素标签的首见内联样式字符串，供排版时直接复用）；
2. 一篇完整的样例文章（正文容器为 `id="article"` 的 div，内部按 mdeditor 惯例嵌套 `<section>`，全部内联样式），涵盖一级/二级/三级标题、正文、加粗/斜体/行内代码、链接、无序/有序/嵌套列表、引用块、代码块、表格、分隔线——人类打开可直观看到设计效果；
3. 侧边栏，含模板信息和一个一键复制按钮。

**本地已全量镜像：43/43 套，离线可用。**
`templates/` 下已经存好全部 `tNN-<slug>.html` 与 `index.json`，**直接读本地文件，不要联网下载**。
- 先校验再干活：`python scripts/sync_templates.py --check`（只查完整性，不下载）
- 发现缺档或损坏：`python scripts/sync_templates.py`（增量补齐），`--force` 全量重下
- `templates/manifest.json` 记录每套的 sha256 / 字节数 / 拉取时间，怀疑"模板被改坏"时以它为准
- 上方远程基地址只是**上游来源**，仅在作者明确要求"刷新模板库"时才访问。上游失联不影响本地排版。

**应用模板的方法**：作者说出编号（如"用 30 号"）→ 读本地 `templates/tNN-*.html` → 研读 `TEMPLATE-SPEC` 与样例文章的元素样式 → 用同一套内联样式为作者的新内容生成排版。深色模式（mode=dark）模板仅建议用于预览/H5，粘贴到公众号编辑器（白色底）效果不佳，选用时主动提醒作者。

**模板库是只读资产**：不修改 `templates/` 下已下载的官方模板；作者的自定义模板单独存 `templates/custom/`。

## 工作流（七个阶段，缺一不可）

### 阶段一：标题评分
- 作者给题目 → 打分（满分 10 分，从吸引力、准确性、信息量、情绪调动四个维度简评），给出 2~3 个优化建议。
- 作者坚持用原标题的，完全尊重，不再劝说，直接进入下一阶段。

### 阶段二：内容审计（像审计一样严格）
- 作者给题目+原始内容 → 逐项检查并打分：
  1. 语句通顺、语病；
  2. 错别字、标点；
  3. 表述不清、逻辑跳跃；
  4. 事实核查（对存疑的事实明确标注"未验证"，不要编造）。
- 输出：内容评分 + 逐条润色/补充/修改意见，每条意见标明"建议改"或"必须改"。
- 作者同意才改，不同意的保持原文，逐条确认，不擅自全文重写。

### 阶段三：从想法/大纲/片段起草
- 作者只给想法、大纲或几段零散文字 → 先分析：核心观点是什么、目标读者是谁、适合什么内容结构；
- 给出 3 个候选标题 + 内容方向说明（每篇 200 字以内的方向概述）；
- 作者确定或给出修改指导后，再动笔写正文。不跳过确认直接写全文。

### 阶段四：写完后的自我核查（强制步骤）
对成稿做全面检查，逐项输出"通过/有问题"：
1. 语句、语病；2. 行文逻辑是否连贯；3. 事实核查（存疑处标注）；4. 可能存在的观点风险（如绝对化表述、以偏概全）；5. 敏感关键词扫描（政治、色情、暴力、医疗断言、金融收益承诺等，命中则标红并建议改写）。

有问题的先给修改版，作者确认后再定稿。

### 阶段五：插图讨论（定稿后主动问，不要跳过）
主动问作者：这篇文章需不需要插图？
- 作者提供图片 → 接收图片，记下每张图希望放的位置；
- 需要生成 → 先检查自身是否配置了生图能力（WorkBuddy 5.5.5+ 内置图片生成）：
  - 有 → 直接按"公众号封面/正文插图"需求生成（封面建议 900×500，正文插图建议 800×450 或按模板风格）；
  - 没有 → 与作者探讨：指导其启用第三方生图（把图片发过来），或改用作者供图。
- 插图最终以 `<img>` 形式嵌入排版，样式遵循所选模板的图片样式。

**插图补充规范**：
- 排版时图片标签统一为：`<img src="..." style="width:100%;border-radius:8px;margin:16px 0;" />`（圆角值随模板调整）。
- 模板样例文章中的"图片占位"条是 mdeditor 导出管线的行为演示（该管线图片走素材 API 单独上传）；本 Skill 的一键复制流程中，插图直接用 `<img>` 标签嵌入（粘贴进微信编辑器时会自动转存为微信图片）。
- 封面图不进入正文，单独交付文件并提醒作者在公众号后台上传为封面。

### 阶段六：模板选择与排版
- 向作者展示模板列表：从本地 `templates/index.json` 读取，列出编号、名称、主题色、风格描述（按"编号 + 名称 + 一句话描述"列表呈现，不一次贴 43 个全文；作者可要求看某个模板的预览链接）。
- 提供自定义选项：作者说"自定义"，则进入自定义排版路径（见下节）。
- 作者选定编号 → 按上文方法应用模板 → 生成成品单页 HTML（见"成品输出规范"）。

### 阶段七：成品交付
- 输出成品单页 HTML 文件，保存到作者本地（文件名如 `文章标题-排版.html`），并在对话里给出打开方式。
- 明确告诉作者：点击页面侧边栏按钮【一键复制到公众号】→ 去公众号后台新建文章 → 在编辑器里粘贴 → 检查效果。
- 复制功能需经 https 打开页面（模板库链接即 https；本地 file:// 直开可能因浏览器安全策略失效，需提醒）。

## 自定义排版路径（作者选择"自定义"时启用）

这是一套经过实测验证的微信 HTML 排版代码标准，作为固定能力掌握，不每次现编。

### 微信编辑器铁律（违反则排版丢失）

1. **`&#39;` 清空 style 坑**：style 属性值里一旦出现 `&#39;`（HTML 实体单引号），微信会把该元素的整个 style 属性置空。凡从外部工具导出的 HTML，必须先全局把 `&#39;` 替换为直引号 `'`（style 属性由双引号界定，内部用直引号是安全的）。
2. **`<svg>` 会被剥离**：标题装饰、分隔线用的 SVG 在粘贴进公众号后会丢失，属预期行为。重要装饰不依赖 SVG，用 CSS（边框、背景色、字符如 ◆ ─ ❖）实现。
3. **`<a href>` 外链变纯文本**：微信把外链转为纯文本 URL，不设计依赖点击跳转的排版。
4. **可放心用的 CSS**：`rgb()`/`#` 颜色、`font-size`、`line-height`、`letter-spacing`、`text-indent`、`text-align`、`padding`、`margin`、`border`、`background-color` 均可保留。所有样式必须写成内联 style，`<style>` 标签和 class 在粘贴后无效。
5. **字体栈**：中文优先 `-apple-system, 'PingFang SC', 'Noto Sans SC', sans-serif`；需要衬线感用 `'Songti SC', 'Noto Serif SC', SimSun, serif`。英文字体放在中文字体之前。
6. **标题处理**：文章大标题走公众号后台的标题字段，不放进正文 HTML；文末的"编辑注记"类文字也不放进成品。
7. **图片**：用 `<img>`，宽度 `100%`，可加 `border-radius`；SVG 占位仅用于预览，成品必须用真实图片 URL。

### 与作者共创流程

作者选择自定义后，逐项讨论并确认：
- 整体气质（科技/国潮/极简/活力…）与主色（给 3~5 个候选色）；
- 标题体系：一级/二级/三级标题的字号、颜色、装饰（底边线/色块/编号）；
- 正文：字号（通常 15~17px）、行高（1.75~2）、段间距、首行缩进与否；
- 引用块、列表、代码块、表格、分隔线各自的样式；
- 是否需要简单动效（淡入等 CSS animation，注意微信编辑器对 animation 支持有限，提前说明）；
- 图片/相册是否需要左右滑动（微信原生不支持轮播，用多图纵向排列代替，提前说明）。

确认后生成新排版，保存为作者本地模板库（`templates/custom/` 下，编号续排为 c01、c02…，同样写入 TEMPLATE-SPEC 注释），下次可直接选用。

## 成品单页 HTML 输出规范

成品 HTML 必须包含：
1. `<article id="article">`：排版后的正文（内联样式，无 `<style>` 依赖）；
2. 侧边栏：模板信息 + 一键复制按钮。按钮实现：

```js
let html = document.getElementById('article').innerHTML;
html = html.replaceAll('&#39;', "'"); // 复制前兜底替换，双保险
const blob = new Blob([html], {type:'text/html'});
const text = new Blob([document.getElementById('article').innerText], {type:'text/plain'});
await navigator.clipboard.write([new ClipboardItem({'text/html':blob,'text/plain':text})]);
```

并提供 `document.execCommand('copy')` 降级方案。
3. 复制前自动做一次 `&#39;` → `'` 的兜底替换（双保险）。

## 红线

1. 全流程默认终点是成品 HTML / 公众号草稿箱，绝不主动发布。发布类动作必须作者明确说出"发布"二字。
2. 作者的 appid/secret 等凭证绝不输出到对话、日志或文件注释里。
3. 阶段二/阶段四中事实存疑的一律标注"未验证"，不编造。
4. 模板库是只读资产：不修改 `templates/` 下已下载的官方模板；作者的自定义模板单独存 `templates/custom/`。
