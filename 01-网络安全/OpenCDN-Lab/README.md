---
title: OpenCDN Lab：Apache Traffic Server 源码研究与 CDN 实验知识库
date: 2026-12-22
tags: [CDN, Apache Traffic Server, ATS, HTTP缓存, 源码分析, 实验]
---

# OpenCDN Lab

以 Apache Traffic Server（ATS）为核心，系统研究 CDN 缓存代理的架构、源码实现、缓存机制、性能与安全，并通过可重复实验验证结论。

## 研究基线

- **主线版本**：Apache Traffic Server 10.2.2（2026-12-15 发布的 10.x 最新稳定版）。
- **兼容观察**：9.2.17 为同期 9.x LTS 版本。
- **主要源码**：[apache/trafficserver](https://github.com/apache/trafficserver)
- **官方文档**：[Traffic Server Manual](https://docs.trafficserver.apache.org/)
- **实验环境**：优先 Windows 11 + WSL2 Ubuntu 24.04；也支持原生 Ubuntu。
- **实验原则**：先做单节点反向代理缓存，再逐步扩展到缓存算法、多级缓存、插件、性能与安全实验。

> 版本提示：源码路径和内部实现可能随小版本变化。文档中的源码定位以 10.2.x 为研究基线；执行源码分析时应切换到对应 release tag，不要把 master 分支的实现直接当作 10.2.2 的事实。

![ATS 请求处理与缓存子系统](images/ats-request-architecture.svg)

## 知识库结构

| 模块 | 内容 | 状态 |
|---|---|---|
| 00 研究路线与环境 | 研究方法、版本、开发环境、验收规范 | 已建立 |
| 01 ATS 架构与请求处理 | 事件模型、线程、Continuation、HttpSM、VIO/VC | 初版 |
| 02 缓存内部机制 | Cache Key、Directory、Stripe、Doc、CacheVC、AIO | 初版 |
| 03 HTTP 缓存语义 | RFC 9111、Cache-Control、Vary、验证与新鲜度 | 待展开 |
| 04 配置与运行机制 | records.yaml、remap、storage、cache 配置 | 待展开 |
| 05 插件开发 | Hook、Transaction、Remap Plugin、缓存扩展 | 待展开 |
| 06 性能与可观测性 | RAM Cache、磁盘 I/O、线程、日志、指标 | 待展开 |
| 07 多级缓存与 CDN 控制面 | Parent/NextHop、Origin Shield、调度和集群 | 待展开 |
| 08 CDN 安全研究 | Cache Key 攻击、缓存投毒、回源耗尽、DDoS | 待展开 |
| labs | 可运行配置、脚本、测试数据与实验报告 | Lab 01 文件已提交，待本地执行验收 |

## 学习顺序

1. 阅读 [研究路线与环境](00-研究路线与环境.md)。
2. 完成 [Lab 01：ATS 单节点反向代理缓存](labs/01-single-node-cache/README.md)。
3. 学习 [ATS 架构与请求处理](01-ATS架构与请求处理.md)。
4. 学习 [ATS 缓存内部机制](02-ATS缓存内部机制.md)。
5. 按照实验手册验证 Cache Hit/Miss、TTL、ETag、Vary、缓存键和回源行为。
6. 再进入插件开发、性能调优、多级缓存和安全专题。

## 每个实验的交付规范

每项实验必须包含：目标与假设、拓扑图、环境和版本、配置文件、执行命令、预期现象、实际结果、日志或指标证据、问题分析、清理步骤。没有实际运行的实验必须明确标注“待执行”，不能写成“已验证”。

## 官方资料

- [ATS 10.2.2 下载与版本信息](https://trafficserver.apache.org/downloads.html)
- [ATS 官方源码仓库](https://github.com/apache/trafficserver)
- [Cache Architecture（开发者指南）](https://docs.trafficserver.apache.org/en/latest/developer-guide/cache-architecture/architecture.en.html)
- [Cache Storage（管理员指南）](https://docs.trafficserver.apache.org/en/latest/admin-guide/storage/index.en.html)
- [HTTP Proxy Caching](https://docs.trafficserver.apache.org/en/latest/admin-guide/configuration/cache-basics.en.html)
- [Getting Started：Reverse Proxy](https://docs.trafficserver.apache.org/en/latest/getting-started/index.en.html)
- [Plugin Development](https://docs.trafficserver.apache.org/en/latest/developer-guide/plugins/index.en.html)

## 进度记录

- 2026-12-22：建立知识库目录、研究版本基线、源码阅读地图和 Lab 01 单节点缓存实验文件；尚未在用户本地环境执行。
- 后续每次提交更新本节，区分文档完成、实验执行和源码验证三种状态。
