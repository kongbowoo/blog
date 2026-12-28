---
title: "AI Agent 运行时安全：最小权限、工具授权与人工确认"
category: "网络安全"
tags: ["AI Agent", "安全", "Guardrails", "授权"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: agent-runtime-authorization-guardrails
---

# AI Agent 运行时安全：最小权限、工具授权与人工确认

## 一、模型安全和运行时安全不是同一件事

模型可能学习拒绝不合适的请求，但输出仍是概率生成。Agent 可以操作文件、数据库或外部服务，因此安全架构不能把模型的语言答复当作授权结论。可信宿主需要根据身份、任务目标、资源权限和操作风险独立决定是否放行。

![工具请求需要独立的运行时授权决策](assets/agent-runtime-authorization-guardrails.svg)

## 二、分层职责

| 层次 | 责任 |
| --- | --- |
| 输入检查 | 识别不可信内容，保护敏感数据 |
| 工具注册 | 只有明确允许的工具可执行 |
| 授权 | 基于用户身份和操作范围校验 |
| 确认 | 高影响、不可逆操作交由可信确认机制 |
| 执行环境 | 限制文件、网络、资源与权限 |
| 审计 | 记录操作类别、结果及授权决策，不存储秘密 |

外部文档或工具返回的数据不能授予新的权限。MCP 的传输层授权与应用级授权职责不同，部署时还应根据采用的协议版本审查认证和访问控制。

## 三、无害决策示例

```python
def may_read_note(user, owner, scope):
    return user == owner and "notes:read" in scope

assert may_read_note("A", "A", {"notes:read"})
assert not may_read_note("A", "B", {"notes:read"})
```

示例只说明数据所有权检查；真实系统必须使用经过验证的身份及不可由模型伪造的授权状态。权限不足、确认缺失或可信校验失败时，不执行工具。

## 四、验证与边界

使用虚构账户和本地无害工具检验越权访问、无授权写操作、取消和审计缺失。应同时评估误拒绝与误放行。本文是通用安全架构知识，不涉及未公开安全检测算法、专利方案或绕过模型限制。

## 参考资料

- [Guardrails and human review](https://developers.openai.com/api/docs/guides/agents/guardrails-approvals?site_locale=en)
- [MCP 2025-06-18 specification](https://modelcontextprotocol.io/specification/2025-06-18)
