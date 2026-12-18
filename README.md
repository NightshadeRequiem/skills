# Skills

可复用的 AI Agent Skills 集合，遵循 Agent Skills 开放格式：每个 skill 一个目录，入口为 `SKILL.md`，可附带 `references/`、`scripts/`、`templates/`。适用于支持 `SKILL.md` 的代理（Claude Code、Codex、Cursor、CodeBuddy 等）。

## 安装与更新

安装全部 skill（用户级全局）：

```bash
npx skills add NightshadeRequiem/skills -g
```

只安装指定 skill：

```bash
npx skills add NightshadeRequiem/skills --skill weekly-report -g
```

查看仓库内可安装的 skill：

```bash
npx skills add NightshadeRequiem/skills --list
```

更新已安装的 skill：

```bash
npx skills update
```

也可以手动把对应目录复制到目标代理的技能目录。

## 技能表

| Skill | 用途 | 附带资源 |
| --- | --- | --- |
| [apple-product-ui](apple-product-ui/SKILL.md) | 苹果 iOS 系统应用风格的面向消费者产品 UI 设计规范，不适用于运维/管理后台 | `references/APPLE-PRODUCT-UI.md` |
| [article-writing-workflow](article-writing-workflow/SKILL.md) | 公众号长文写作流水线：抓素材、初稿、去 AI 化、标题优化到直推草稿箱 | `references/wechat-platform-notes.md`、`scripts/publish_to_wechat.py` |
| [commit-message](commit-message/SKILL.md) | 生成带明确 What/Why 的 Conventional Commits 提交消息，附可粘贴到自定义提示位的 prompt | 仅 `SKILL.md` |
| [emotion-driven-cinematic-colossal-prompt](emotion-driven-cinematic-colossal-prompt/SKILL.md) | 情绪驱动型电影感提示词（巨物、神明、神秘生物等），自动补全为写实电影级提示词 | 仅 `SKILL.md` |
| [equity-deep-dive](equity-deep-dive/SKILL.md) | 单只股票深度基本面研究与估值定价，十章流程加可执行目标价区间 | `references/chapter-playbook.md`、`references/valuation-math.md`、`scripts/eps_model.py` |
| [session-memory](session-memory/SKILL.md) | 从当前对话提取可长期复用的记忆，过滤敏感、推测、临时与重复信息 | 仅 `SKILL.md` |
| [wechat-article-assistant](wechat-article-assistant/SKILL.md) | 微信公众号文章创作与排版助手，含 43 套本地 HTML 模板与同步脚本 | `scripts/sync_templates.py`、`templates/`（43 套模板、`index.json`、`manifest.json`） |
| [weekly-report](weekly-report/SKILL.md) | 根据 Git/SVN 提交历史生成英文周报，补录并持久化工作意图台账，自动补查上周遗漏提交 | 仅 `SKILL.md` |

## 约定

- 新增 skill 时每个 skill 单独一个目录，入口文件名必须是 `SKILL.md`，目录名与 frontmatter `name` 一致。
- 不提交原始 zip 打包件，只保留展开后的 skill 目录。
- 含密钥的配置文件（如公众号发布脚本的 AppID/AppSecret、token 缓存 `.wechat_token.json`）不要提交。
