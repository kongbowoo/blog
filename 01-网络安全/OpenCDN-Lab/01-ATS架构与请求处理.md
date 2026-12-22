---
title: Apache Traffic Server 架构与请求处理
date: 2026-12-22
---

# 01. Apache Traffic Server 架构与请求处理

## 1. ATS 的定位

Apache Traffic Server 是高性能 HTTP 代理缓存。它既可以作为反向代理接入站点，也可以作为正向代理服务客户端请求。其核心职责是接收请求、解析 HTTP、执行 URL remap、判断缓存资格、查找缓存、必要时连接源站、向客户端交付响应，并在符合条件时保存对象。

ATS 不是简单的“请求到来后开一个线程处理到底”的模型。它采用事件驱动与多线程结合的架构，大量 I/O 通过异步事件完成。

## 2. 核心架构分层

![ATS 核心请求处理架构](images/ats-request-architecture.svg)

*图 1：HTTP 状态机、缓存子系统、网络连接与异步 I/O 的概念关系。*

![ATS 核心请求处理架构](images/ats-request-architecture.svg)

| 层 | 主要职责 | 关注对象 |
|---|---|---|
| Network I/O | 接收客户端连接、收发数据 | NetProcessor、VConnection |
| Event System | 调度事件和回调 | Event、Continuation、EThread |
| HTTP Proxy | 解析请求、状态机、路由和响应 | HttpSM、HttpTxn、HttpTunnel |
| Cache | 查找、读取、写入缓存对象 | CacheProcessor、CacheVC、StripeSM |
| AIO | 异步磁盘读写 | AIO Processor / AIO 线程 |
| Management | 配置、统计、管理接口 | traffic_ctl、records、JSONRPC |
| Plugin API | 扩展请求处理逻辑 | Hook、Continuation、TS API |

## 3. 事件驱动模型

### 3.1 Continuation

Continuation 是 ATS 异步编程模型的重要抽象。它保存回调处理所需的上下文，并在指定事件发生时调用处理函数。

典型逻辑：

```text
发起异步操作
    |
注册 Continuation / callback
    |
当前处理函数返回（不阻塞等待）
    |
网络或磁盘操作完成
    |
Event System 投递事件
    |
Continuation 回调恢复后续处理
```

Continuation 不是“一个请求专属操作系统线程”。它更接近带有回调入口和上下文的事件处理对象。

### 3.2 EThread 与 Processor

- **EThread**：执行事件循环的线程。
- **Processor**：封装某类异步服务，例如网络、缓存、DNS 或 AIO。
- **Event**：表示某个异步操作完成、超时或状态变化。
- **VConnection（VC）**：抽象数据流连接。
- **VIO**：描述 VC 上的异步读写操作及其进度。

研究时要分清“请求逻辑状态”和“事件执行线程”：HttpSM 负责事务状态推进，但网络读写、缓存 I/O 等操作可能在不同线程或事件处理路径中完成。

### 3.3 VConnection 与 VIO

VConnection 抽象数据生产者或消费者，例如客户端连接、源站连接、缓存读写连接。VIO（Virtual I/O）描述异步 I/O 的目标字节数、已完成字节数、缓冲区和完成回调。

这套抽象使 HTTP 状态机不必直接管理每一种底层 socket 或磁盘 I/O 细节。

## 4. HttpSM：HTTP 事务状态机

HttpSM（HTTP State Machine）负责推进一个 HTTP 事务的处理过程。理解它是阅读 ATS HTTP 代理主流程的关键。

概念性处理步骤：

1. 接收客户端请求并完成 HTTP 头解析。
2. 执行全局与 remap 插件 Hook。
3. 根据 remap 规则确定目标源站。
4. 判断请求是否具备缓存处理资格。
5. 发起缓存查找。
6. 根据查找结果选择缓存读取、源站请求或其他处理路径。
7. 解析源站响应头，判断响应能否存储及新鲜度。
8. 向客户端发送响应，并在适当情况下并行写入缓存。
9. 完成事务，释放连接与事务资源。

这是概念路径，不是对每个请求都固定执行的线性状态列表。方法、请求头、插件、隧道、缓存策略、连接复用和错误情况都会改变实际状态转换。

## 5. HttpTunnel：数据流如何分发

在典型的缓存回源事务中，源站响应可能同时流向客户端和缓存写入端：

- 源站 VC 作为数据生产者。
- 客户端 VC 作为一个消费者。
- CacheVC 作为另一个消费者。
- HttpTunnel 管理生产者和消费者之间的数据传递、缓冲与事件。

因此，缓存写入并不意味着必须先把完整对象落盘，再开始向客户端发送。常见实现可以在响应交付过程中并行缓存数据。实际是否缓存成功，还取决于响应是否完整、缓存策略、事务状态和写入结果。

## 6. 从请求到缓存的关键分支

| 分支 | 行为 | 需要观测的证据 |
|---|---|---|
| Cache Hit | 找到可用对象并读取 | Via、缓存统计、源站访问日志无新增 |
| Cache Miss | 未找到对象，发起源站请求 | 源站访问日志新增 |
| Stale | 对象存在但需要重新验证 | 条件请求头、源站 304/200 |
| Bypass | 请求或策略不进入缓存 | cache.config、请求方法/头、插件日志 |
| Pass-through | 代理转发但不保存对象 | 源站请求存在、缓存对象不产生 |
| Error | 网络、解析、源站或缓存 I/O 错误 | error.log、diags.log、状态码 |

## 7. 推荐源码追踪路径

以 ATS 10.2.2 源码为基准：

1. 从 `src/proxy/http/HttpSM.cc` 识别主状态机、事件入口和关键状态函数。
2. 搜索缓存相关调用，确认 HttpSM 如何向 CacheProcessor 发起查找。
3. 阅读 `src/iocore/cache/` 中缓存处理对象，跟踪异步回调。
4. 阅读 `src/proxy/http/HttpTunnel.cc`，理解源站响应如何分发给客户端和缓存。
5. 阅读 `src/iocore/eventsystem/`，确认 Continuation 和线程调度机制。
6. 结合 `diags.log`、`traffic_ctl` 和源站访问日志验证调用路径。

不要仅凭类名推断职责；应结合调用关系、事件类型和实际运行日志。

## 8. 本章验收

- 能说明 Continuation、Event、EThread、Processor 的关系。
- 能区分 HttpSM、VConnection、VIO 和 HttpTunnel 的职责。
- 能画出 Cache Hit 与 Cache Miss 的分支。
- 能用 Lab 01 的源站访问日志证明第二次请求是否命中缓存。
- 能在 10.2.2 源码中定位至少一个状态机入口和一个缓存调用点。

## 9. 官方资料

- [Developer Guide：Event System](https://docs.trafficserver.apache.org/en/latest/developer-guide/event-system/index.en.html)
- [Developer Guide：Core Architecture](https://docs.trafficserver.apache.org/en/latest/developer-guide/core-architecture/index.en.html)
- [Getting Started](https://docs.trafficserver.apache.org/en/latest/getting-started/index.en.html)
- [ATS 源码仓库](https://github.com/apache/trafficserver)
