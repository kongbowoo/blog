---
title: Apache Traffic Server 缓存内部机制
date: 2026-12-22
---

# 02. Apache Traffic Server 缓存内部机制

## 1. 研究范围

本章重点解释 ATS 如何把 HTTP 对象映射到缓存标识，如何定位对象、读取对象、写入对象，以及 RAM Cache 和磁盘缓存如何协作。内部结构以 ATS 10.2.x 官方 Cache Architecture 文档和对应源码为准。

## 2. 缓存对象与 Cache Key

ATS 将缓存内容视为对象（Object）。对象由响应内容及相关 HTTP 元数据组成。缓存查找依赖 Cache Key；默认情况下 Cache Key 与请求 URL 相关，插件可以改变缓存键生成逻辑。

必须区分：
- **URL**：客户端请求资源的地址。
- **Cache Key**：缓存系统用于标识对象的键。
- **Cache ID**：由 Cache Key 派生、用于内部目录查找的标识。
- **Alternate**：同一主对象下因请求头协商等因素形成的不同响应变体。

不能简单认为“同 URL 一定只有一个缓存实体”。例如响应使用 Vary 区分 Accept-Encoding 或 Accept-Language 时，缓存可能需要保存并选择不同 alternate。

缓存键设计错误会产生两类典型问题：
1. 键区分不足：不同用户、租户、语言或编码的响应可能被错误复用，形成内容串用风险。
2. 键区分过度：无意义 Query 参数或随机参数使对象碎片化，导致命中率下降、缓存目录压力和回源增长。

## 3. 磁盘缓存的基本结构

ATS 的持久缓存不是简单地“每个 URL 对应一个普通文件”。官方实现文档描述了多个层次：

| 结构 | 作用 |
|---|---|
| Cache Span | 配置定义的一段持久化缓存存储空间 |
| Cache Volume | 管理员定义的缓存容量分区 |
| Cache Stripe | Span 与 Volume 交集形成的底层缓存单元 |
| Directory | 常驻内存的目录结构，用于从 Cache ID 定位对象片段 |
| Dir Entry | 目录项，保存片段位置和大小等紧凑信息 |
| Doc | 缓存片段头部结构，保存对象元数据等信息 |
| Fragment | 对象内容片段；较大对象可由多个片段组成 |

一个对象被分配到某个 Stripe，数据不会在多个 Stripe 之间任意拆分。目录结构驻留内存，目的是让大多数缓存未命中可以先在内存目录中判定，而不必为了确认对象不存在就读取磁盘。

## 4. Stripe 与循环写入区

ATS 缓存 Stripe 的内容区采用循环写入（Cyclone / circular buffer）思路。新的缓存内容从写入游标位置写入；空间不足时，较旧的缓存数据可能被覆盖回收。

这不是简单的“每次命中都把对象移动到磁盘头部”的 LRU 文件缓存。持久缓存的空间分配和回收机制与 RAM Cache 的淘汰策略是不同层次的问题。

## 5. 缓存读取路径

概念路径：

1. HTTP 状态机确认请求具备缓存处理资格。
2. 根据请求和插件配置计算 Cache Key。
3. Cache Key 转换为内部 Cache ID。
4. 根据 URI / Cache ID 对应的 Stripe 进行定位。
5. 在内存 Directory 中查找目录项。
6. 找到候选片段后读取 Doc 和对象元数据。
7. 结合请求头、alternate、对象新鲜度和验证条件判断能否使用。
8. 可用则读取对象内容并交付客户端；不可用则进入重新验证或回源流程。

需要注意：目录命中并不自动等于 HTTP Cache Hit。目录找到对象后，仍需验证对象版本、alternate、请求条件和缓存新鲜度。

## 6. 缓存写入路径

ATS 使用 CacheVC 处理缓存写入。典型事务中，HttpTunnel 可以把源站响应数据同时交给客户端和 CacheVC。缓存写入作为数据流消费者参与处理，而不是必然要求先完成整个磁盘写入再返回客户端。

磁盘写入由异步 I/O 路径完成。缓存逻辑组织数据，再交由 AIO 线程执行写入；完成后通过事件通知上层逻辑。

官方架构文档还描述了 Aggregation Buffer：
- 每个 Stripe 的写入路径有聚合缓冲。
- 小块写入先聚集，达到目标规模后批量提交。
- 通过聚合写入降低系统调用和小 I/O 开销。
- 缓冲中的对象数据在写入磁盘前也可能被缓存查找路径识别。

## 7. RAM Cache 与 Disk Cache

| 对比项 | RAM Cache | Disk Cache |
|---|---|---|
| 主要目标 | 加速热门对象访问 | 提供较大容量持久对象存储 |
| 介质 | 内存 | SSD / NVMe / 磁盘或文件/分区配置 |
| 容量 | 较小 | 通常远大于 RAM Cache |
| 管理重点 | 对象准入、淘汰、热点 | Stripe、Directory、对象片段和空间回收 |
| 典型算法/结构 | LRU、CLFUS、S3-FIFO（版本与构建能力相关） | Stripe 循环空间与目录管理 |

官方文档列出 RAM Cache 的 LRU、CLFUS 和 S3-FIFO 选项。S3-FIFO 通过小型准入队列和 ghost list 过滤一次性访问对象，降低扫描流量对热点缓存的污染。算法选择应通过真实工作负载测试，而不是凭名称判断优劣。

## 8. 重要配置文件

| 配置文件 | 作用 | 变更影响 |
|---|---|---|
| `storage.yaml` | 定义缓存存储 span | 存储布局变化通常需要重启 |
| `cache.config` | 按 URL、主机、方法等规则控制缓存行为 | 通常可 reload |
| `hosting.config` | 将主机/域名映射到缓存 volume | 影响对象落在哪个缓存卷 |
| `records.yaml` | 全局缓存、RAM Cache 等参数 | 依据具体参数的 reload/restart 属性 |
| `remap.config` / `remap.yaml` | URL 映射到源站 | 可通过配置 reload 应用 |

10.x 的配置文件以当前版本官方文档为准。旧版本常见的 `storage.config`、`volume.config` 与新版 `storage.yaml` 等配置形式不要混用。

## 9. 缓存机制实验矩阵

| 实验 | 变量 | 观测证据 | 结论 |
|---|---|---|---|
| 首次请求 | 空缓存 | 源站日志新增 | 初次 Miss |
| 重复请求 | 相同 URL | 源站日志不新增 | 验证 Hit |
| TTL 过期 | max-age | 过期后源站访问 | 验证新鲜度 |
| ETag | 条件验证 | If-None-Match / 304 | 验证再验证 |
| Vary | Accept-Encoding | 不同变体响应 | 验证 alternate |
| Query 参数 | 不同参数 | Cache Key 行为 | 验证键空间 |
| Range | Range 请求 | 206 / 缓存行为 | 验证部分对象 |
| 禁止缓存 | no-store/private | 重复回源 | 验证缓存约束 |

## 10. 源码追踪清单

在 10.2.2 checkout 中使用以下方法定位实际实现，不要只依赖文件名猜测：

```bash
git grep -n "CacheVC"
git grep -n "StripeSM"
git grep -n "CacheVol"
git grep -n "CacheProcessor"
git grep -n "DIR_DEPTH"
git grep -n "ram_cache.algorithm"
```

优先阅读 `src/iocore/cache/`，配合 `src/proxy/http/HttpSM.cc` 和 `src/proxy/http/HttpTunnel.cc` 理解上层调用关系。

## 11. 本章验收

- 能画出 Span、Volume、Stripe、Directory、Doc 的关系。
- 能解释 Cache Key、Cache ID 和 alternate 的差别。
- 能解释为什么 Directory 命中不等于 HTTP 缓存命中。
- 能说明 CacheVC、HttpTunnel 和 AIO 在写入路径中的职责。
- 能通过 Lab 01 的源站计数验证至少一次真实缓存命中。
- 能区分 RAM Cache 淘汰与 Disk Cache 空间回收。
