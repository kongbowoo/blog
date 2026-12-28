---
title: "DPDK 多核多队列：CPU、RX Queue 与 NUMA 亲和性"
category: "性能优化"
tags: ["DPDK", "NUMA", "RSS", "性能"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: dpdk-numa-multiqueue
---

# DPDK 多核多队列：CPU、RX Queue 与 NUMA 亲和性

## 一、为什么需要 NUMA 感知

NUMA（非统一内存访问）系统中，CPU 访问本地内存与跨节点内存的代价可能不同。对于高速数据面，网卡所在 PCIe/NUMA 节点、轮询核心、mbuf 内存池与队列的关系会影响性能。

![本地队列、CPU核心和内存池的NUMA布局](assets/dpdk-numa-multiqueue.svg)

## 二、队列与核心分配

DPDK ethdev 设备可提供多个 RX/TX 队列，应用把队列分配给 worker，避免多个线程无规则地同时读同一 RX 队列。RSS 影响实际流量分布；空闲核心并不意味着其他队列的热点会自动转移。优先选网卡本地节点的核心和内存池，必要时用明确的软件队列跨核心传递。

## 三、工程步骤

1. 读取机器 NUMA 拓扑、网卡 NUMA 信息、可用 lcore、设备队列数量和 PMD 能力。
2. 创建独立节点的 mbuf 池，根据设备驱动配置 RX/TX 队列。
3. 建立 queue-to-worker 映射并在初始化阶段检查重复所有权。
4. 在固定流量样本和硬件条件下分别测量每队列计数、丢包、核心利用率、内存分配失败及 P99 延迟。

以 DPDK 21.11 为参考，相关接口包括 rte_eth_dev_socket_id、rte_lcore_to_socket_id、rte_pktmbuf_pool_create 以及 RX/TX queue setup。若查询结果为未知节点，按具体平台处理，不应硬编码 socket 0。

## 四、验收与限制

比较本地节点与跨节点配置时，固定队列、逻辑核、报文大小、流量分布、缓存、驱动和频率。虚拟机和容器暴露的拓扑可能不同；SMT 线程不能简单当成独立物理核心。本文未在真实网卡运行，不承诺任何性能数值。

## 参考资料

- [DPDK 21.11 Poll Mode Driver](https://doc.dpdk.org/guides-21.11/prog_guide/poll_mode_drv.html)
- [DPDK 21.11 Mempool Library](https://doc.dpdk.org/guides-21.11/prog_guide/mempool_lib.html)
