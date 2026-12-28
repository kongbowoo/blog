---
title: "Python 装饰器：函数包装、元数据和异步边界"
category: "开发技术"
tags: ["Python", "装饰器", "异步"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: python-decorators-async
---

# Python 装饰器：函数包装、元数据和异步边界

## 一、装饰器是什么

装饰器接收可调用对象并返回新的可调用对象。@decorator 写法通常相当于定义函数后执行 f = decorator(f)。它适合计时、日志、缓存和统一校验，不意味着被包装函数的功能被替换为另一套业务。

![函数定义包装为带前后置逻辑的可调用对象](assets/python-decorators-async.svg)

## 二、参数与元数据

包装函数应明确如何转发位置参数和关键字参数，保留返回值与异常。functools.wraps 保留名称、文档等元数据，并建立 __wrapped__ 关系，便于调试和框架检查。带参数装饰器多一层工厂；多个装饰器自下而上应用，自外向内调用。

## 三、同步示例

```python
from functools import wraps
from time import perf_counter

def timed(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            elapsed = perf_counter() - start
            assert elapsed >= 0
    return wrapper

@timed
def add(a, b):
    return a + b

assert add(2, 3) == 5
assert add.__name__ == "add"
```

异步函数应使用 async def 包装并 await 原函数；普通同步包装只会返回 coroutine，计时可能仅覆盖创建对象而不是执行。取消异常需要按协程生命周期处理，不能用无条件吞异常隐藏取消。

## 四、工程边界与验证

测试正常返回、原异常传播、参数透传、__wrapped__ 与异步取消。日志装饰器只采集必要的类型、耗时和状态，不能直接打印敏感参数。重试只适用于明确可安全重试的操作；对写数据库等副作用必须先设计幂等性。装饰器适合横切逻辑，不替代权限检查的独立可信边界。

## 参考资料

- [Python 3.12 functools](https://docs.python.org/3.12/library/functools.html)
- [Python asyncio Tasks](https://docs.python.org/3.12/library/asyncio-task.html)
