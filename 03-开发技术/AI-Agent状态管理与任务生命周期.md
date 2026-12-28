---
title: "AI Agent 状态管理：任务生命周期、失败恢复与停止条件"
category: "开发技术"
tags: ["AI Agent", "状态机", "Workflow"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: agent-runtime-state-machine
---

# AI Agent 状态管理：任务生命周期、失败恢复与停止条件

## 一、为什么 Agent 需要状态

多步任务会经历模型决策、工具调用、结果等待和再次决策。只保存自然语言对话无法保证恢复、去重或一致性。状态数据应区分用户输入、任务 ID、计划版本、工具调用记录、等待确认、终止原因等，且由宿主控制可信状态转换。

![可信运行时维护任务状态及终止路径](assets/agent-runtime-state-machine.svg)

## 二、状态机与运行边界

| 状态 | 下一步示例 |
| --- | --- |
| Ready | 规划或等待任务 |
| Running | 执行受控步骤 |
| Waiting | 等待工具、用户或异步事件 |
| Succeeded | 成功终止并交付 |
| Failed/Cancelled | 保存失败原因，停止新调用 |

同一任务不能只因模型说“完成”就进入 Succeeded；宿主应验证期望成果、操作状态和必要的验收。

## 三、最小状态转换示例

```python
ALLOWED = {
    "ready": {"running", "cancelled"},
    "running": {"waiting", "succeeded", "failed", "cancelled"},
    "waiting": {"running", "failed", "cancelled"},
    "succeeded": set(), "failed": set(), "cancelled": set()
}

def transition(current, target):
    if target not in ALLOWED[current]:
        raise ValueError("illegal transition")
    return target

assert transition("running", "waiting") == "waiting"
```

持久化系统应使用原子更新或版本检查，并在工具具有副作用时使用独立操作 ID，避免执行结果丢失后重复执行。

## 四、验证与停止边界

必须测试取消、任务超时、停止后禁止新工具调用、恢复等待状态、结果丢失和失败重试。任务预算不是“多试几次直到成功”，而是受控的时间、步骤、工具范围及副作用限制。此示例是状态机入门，不实现完整持久化和分布式事务。

## 参考资料

- [OpenAI agent definitions](https://developers.openai.com/api/docs/guides/agents/define-agents?site_locale=en)
- [Python asyncio coroutines and tasks](https://docs.python.org/3.12/library/asyncio-task.html)
