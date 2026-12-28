---
title: "Python 类型注解：静态检查与运行时验证的区别"
category: "开发技术"
tags: ["Python", "typing", "Pydantic"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: python-typing-runtime-validation
---

# Python 类型注解：静态检查与运行时验证的区别

## 一、为什么需要类型注解

Python 的动态类型允许函数接收不同对象。类型注解把预期输入、输出和结构写入程序接口，有助于 IDE 补全、重构与静态检查。注解本身不会普遍强制运行时类型：一个带 int 注解的函数通常依然能接收字符串，直到实际操作失败或显式验证。

![类型契约、静态检查和运行时入口的职责](assets/python-typing-runtime-validation.svg)

## 二、常用类型与选择

| 表达 | 用途 |
| --- | --- |
| list[str] | 元素为字符串的列表 |
| str &#124; None | 可能为空的字符串（Python 3.10+） |
| TypedDict | 静态描述具有特定键的字典 |
| Protocol | 结构化接口约束 |
| Any | 允许任意类型，会弱化静态检查 |

Optional[T] 等价于 T 或 None，不代表调用者可以省略参数；是否可省略由默认值决定。TypedDict 在运行时仍是普通字典。Protocol 不能替代真正的数据验证；需要动态检查接口时也要理解 runtime_checkable 的限制。

## 三、最小示例

```python
from typing import TypedDict

class Query(TypedDict):
    text: str
    limit: int

def validate(raw: dict) -> Query:
    text, limit = raw.get("text"), raw.get("limit")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("invalid text")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("invalid limit")
    return {"text": text, "limit": limit}

assert validate({"text": "hello", "limit": 3})["limit"] == 3
try:
    validate({"text": "hello", "limit": True})
except ValueError:
    pass
else:
    raise AssertionError("invalid input accepted")
```

这里故意拒绝 bool 值，因为 Python 的 bool 是 int 的子类。真实 API 可使用 Pydantic 等运行时验证库；例如显式选择严格类型和长度范围，并测试 coercion（类型转换）是否符合业务预期。

## 四、验证与边界

在 CI 运行静态检查，在外部输入边界做运行时验证，再对业务约束单独编写测试。静态检查不能证明数据库授权、输入来源可信或类型转换安全。示例为 Python 3.10+ 标准库代码，适用于无依赖的本地练习。

## 参考资料

- [Python 3.12 typing](https://docs.python.org/3.12/library/typing.html)
- [Pydantic Models](https://docs.pydantic.dev/latest/concepts/models/)
