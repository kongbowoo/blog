---
title: "本地知识库：Markdown、SQLite FTS5 与 Obsidian 的职责分层"
category: "开发技术"
tags: ["知识管理", "SQLite", "Markdown", "Obsidian"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: local-knowledge-markdown-sqlite
---

# 本地知识库：Markdown、SQLite FTS5 与 Obsidian 的职责分层

## 一、原始资料不是知识资产

对话存档保留上下文，但可能含重复问题、无效讨论及敏感内容；结构化知识笔记提炼结论、来源、限制和待验证事项。个人知识库可采用本地优先的文件与索引架构，避免直接把原始对话写入公开博客。

![原始材料分离、笔记保存和索引检索](assets/local-knowledge-markdown-sqlite.svg)

## 二、职责分离

Markdown 作为可读、可版本管理的内容源；Obsidian 使用文件与双链组织主题；SQLite 保存稳定笔记 ID、来源版本、更新时间和全文索引。FTS5 是 SQLite 全文检索扩展，可以对文本建立倒排索引；它不等价于向量语义检索，中文分词效果依赖 tokenizer 和处理方式。

## 三、一个无敏感数据示例

```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("CREATE VIRTUAL TABLE notes USING fts5(title, body)")
db.execute("INSERT INTO notes VALUES (?, ?)", ("DPDK notes", "queue ownership"))
matches = db.execute("SELECT title FROM notes WHERE notes MATCH ?", ("queue",)).fetchall()
assert matches == [("DPDK notes",)]
```

需使用包含 FTS5 的 SQLite 构建。本示例只使用内存数据库和合成文本，不读取聊天或云服务。生产索引可以重建，原始 Markdown 与其版本才是内容来源。

## 四、采集及隐私边界

只从用户明确授权的导出文件或正式接口导入。不要假定所有平台都有完整的实时历史 API，也不要读取登录 Cookie 或私有通信。先脱敏、确认公开性，再由清单控制同步范围；私人资料与公开文档保持分离。验收应包括删除更新后的索引一致性、备份恢复和权限检查。

## 参考资料

- [SQLite FTS5](https://www.sqlite.org/fts5.html)
- [Obsidian internal links](https://help.obsidian.md/links)
- [Python sqlite3](https://docs.python.org/3.12/library/sqlite3.html)
