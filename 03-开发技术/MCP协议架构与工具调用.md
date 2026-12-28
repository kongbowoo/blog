---
title: "MCP 协议架构与工具调用生命周期"
category: "开发技术"
tags: ["MCP", "AI Agent", "JSON-RPC", "Tool Calling"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: mcp-architecture-tool-calling
---

# MCP 协议架构与工具调用生命周期

## 一、LLM、Agent 与 MCP 的关系

LLM 根据输入生成输出；Agent 则是将模型、状态、任务执行逻辑和工具编排组合起来的应用系统。并非每一个 Agent 都必须具备记忆、反思或多智能体协作能力。

Tool Calling 是模型给出结构化工具调用请求、宿主程序执行并反馈结果的机制。MCP（Model Context Protocol）是连接 AI 应用与外部能力的一种标准化协议，可提供工具、资源和提示模板，但它本身既不是模型，也不是完整的 Agent 框架。

![MCP Host、Client 与 Server 的职责边界](assets/mcp-architecture-tool-calling.svg)

## 二、Host、Client 与 Server

| 组件 | 职责 |
|---|---|
| Host | 管理模型交互、上下文、用户授权、MCP 客户端及整体生命周期 |
| Client | 与对应 MCP Server 建立会话，完成协议协商和消息交互 |
| Server | 提供约定的能力，例如查询资料、工具执行或资源访问 |
| LLM | 根据上下文决定是否建议调用工具，并利用工具结果生成后续输出 |

Host 可以管理多个 Client。Client 与 Server 的实际连接通常由应用程序建立，不是语言模型直接向网络发送 MCP 消息。MCP 可在本地进程间通信，也可通过网络远程部署。

## 三、协议与传输方式

本文以 MCP 2025-11-25 版公开规范为参考。协议使用 JSON-RPC 2.0 组织请求、响应及通知。标准传输方式包括 stdio 和 Streamable HTTP：前者适合宿主与本地进程交换消息，后者适合 HTTP 服务。历史 SSE 传输与 Streamable HTTP 不应混为一谈。

MCP 与 REST API 的关系并不是替代。MCP Server 可以通过 REST API 访问已有服务，并将其包装成可发现的工具。业务系统仍可保留原有 API、身份认证和授权机制。

## 四、生命周期与消息流

典型工具调用过程：

1. Host 启动或连接 MCP Server，由 Client 发送 initialize。
2. 双方协商协议版本、能力和实现信息，Client 发送 notifications/initialized。
3. 如果 Server 宣告 tools 能力，Client 可以通过 tools/list 获取工具描述及输入 schema。
4. Host 将经过筛选的工具描述交给模型。模型可能返回工具名及结构化参数。
5. Host 检查权限、参数及任务状态，再通过 Client 发出 tools/call。
6. Server 执行工具并返回结构化结果或错误。
7. Host 将允许进入上下文的工具结果交给模型。模型可继续处理或给出最终答案。
8. 工作结束时，Host 按传输定义结束会话并回收相关资源。

初始化、发现、调用、结果反馈并不是每次模型推理都必须重新执行的步骤。例如，已建立的 MCP 会话可承载后续多次工具调用。

## 五、最小 JSON-RPC 示例

下面是一个已初始化会话中的只读、无副作用数学工具示例。消息用于解释协议格式，不是可直接连接服务器的完整程序。

```json
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"add","arguments":{"a":2,"b":3}}}
```

工具返回的一个有效示例：

```json
{"jsonrpc":"2.0","id":5,"result":{"content":[{"type":"text","text":"5"}],"isError":false}}
```

请求 ID 用于对应响应；通知则不携带请求 ID。工具业务错误与 JSON-RPC 协议错误应分别处理。模型的工具调用格式可能因提供商而异，Host 负责把相应请求映射成 MCP 消息。

## 六、Agent 实现中的常见误区

- 模型选择工具不代表已经执行工具：真正的执行发生在受控程序中。
- 工具 schema 不是安全授权：输入验证、身份及资源权限仍需在服务端落实。
- 工具返回的文本是外部数据，应视为不可信内容，不能自动赋予其系统指令权限。
- 传输层连接已认证不代表所有工具操作都获准：需要结合业务权限。
- 模型输出合法 JSON 不代表任务成功：必须检查实际工具结果和状态。

## 七、如何验证一个最小 Agent

使用本地只读工具构建最小示例，分别验证协议初始化、工具列表、参数校验、正常成功、工具返回错误及超时行为。记录请求标识与明确的执行结果，为后续状态管理、日志和审计提供基础。

本文基于指定版本 MCP 的公开规范进行原理说明；未在本次整理中运行特定 SDK，不宣称完成集成测试。实际开发时应锁定 SDK 与协议版本，并核对最新版迁移文档。

## 参考资料

- [MCP Architecture (2025-11-25)](https://modelcontextprotocol.io/specification/2025-11-25/architecture/index)
- [MCP Lifecycle (2025-11-25)](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)
- [MCP Tools (2025-11-25)](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- [MCP Transports (2025-11-25)](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
