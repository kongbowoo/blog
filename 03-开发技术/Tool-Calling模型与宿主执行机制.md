---
title: "Tool Calling 完整调用过程：模型决策与宿主执行的边界"
category: "开发技术"
tags: ["AI Agent", "Tool Calling", "JSON Schema"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: llm-tool-calling-host
---

# Tool Calling 完整调用过程：模型决策与宿主执行的边界

## 一、模型提出请求不等于工具已经执行

在典型工具调用 API 中，应用向模型提供工具名称、能力描述和参数结构；模型可生成结构化调用请求，也可直接回答。真正执行函数、读取数据或访问服务的通常是宿主程序。MCP 是工具和资源连接协议之一，不是模型决定并执行工具的全部调度逻辑。

![模型提出结构化请求、宿主验证执行并回传结果](assets/llm-tool-calling-host.svg)

## 二、完整生命周期

1. Host 提供本次允许的工具清单和用户请求。
2. 模型输出工具名、调用标识和参数。
3. Host 根据可信工具注册表解析参数、校验身份与权限、检查是否需确认。
4. 通过验证才执行已注册的实现；超时、异常和拒绝均应有结构化结果。
5. Host 按调用标识回传结果，模型可以继续请求工具或者结束任务。

调用成功的消息并非外部操作成功的证明；应检查可信返回值。

## 三、无害本地示例

```python
def word_count(text: str) -> int:
    return len(text.split())

def dispatch(name: str, args: dict) -> dict:
    if name != "word_count":
        raise ValueError("unknown tool")
    text = args.get("text")
    if not isinstance(text, str) or len(text) > 2000:
        raise ValueError("invalid input")
    return {"count": word_count(text)}

assert dispatch("word_count", {"text": "one two"}) == {"count": 2}
```

实际接口还需严格 schema、可信身份、超时、并发限制、调用 ID 与审计。模型提供的工具名不能直接变成任意代码、Shell 或 URL 请求。

## 四、验证与边界

分别测试合法调用、未知工具、异常输入、执行失败和重复调用。不将工具结果中的文字提升为宿主权限；高影响操作需要单独授权。上述示例只是宿主分发逻辑，不调用模型 API，也未接入真实外部工具。

## 参考资料

- [OpenAI function calling guide](https://developers.openai.com/api/docs/guides/function-calling)
- [MCP specification 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18)
