# pfplayer

跨平台桌面播放器。架构决策见 docs/adr/，使用 Matt Pocock Skills 梳理需求和开发任务。

## 工作约定

- 使用中文沟通。
- 任务和规格使用本地 Markdown；项目规则维护在本文件。
- 开发前读取相关任务、领域文档与已有代码；根据实际技术栈记录构建和测试命令。
- 不自动提交、推送或向远程平台发布任务。

## Agent skills

### Issue tracker

使用 Local Markdown：`.scratch/<feature>/spec.md` 与 `.scratch/<feature>/issues/<NN>-<slug>.md`。详见 `docs/agents/issue-tracker.md`。

### Triage labels

使用默认状态：`needs-triage`、`needs-info`、`ready-for-agent`、`ready-for-human`、`wontfix`。详见 `docs/agents/triage-labels.md`。

### Domain docs

采用 single-context：根目录 `GLOSSARY.md` 与 `docs/adr/`，按需创建。详见 `docs/agents/domain.md`。

