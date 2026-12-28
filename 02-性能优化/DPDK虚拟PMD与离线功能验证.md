---
title: "DPDK 虚拟 PMD：不依赖物理网卡的离线功能验证"
category: "性能优化"
tags: ["DPDK", "PMD", "PCAP", "软件测试"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: dpdk-virtual-pmd-offline-test
---

# DPDK 虚拟 PMD：不依赖物理网卡的离线功能验证

## 一、背景与适用范围

DPDK 应用通常通过以太网设备抽象接收、处理并发送报文。开发早期不一定拥有可供用户态驱动绑定的物理网卡。针对协议解析、报文转发、计数与回归测试，可以先使用纯软件的虚拟 PMD（Poll Mode Driver，轮询模式驱动）。本文以 DPDK 21.11 文档为基准，讨论在自有隔离环境中处理合法、脱敏的小型 PCAP 样本，不涉及向外部目标发送流量。

## 二、虚拟设备的原理

DPDK 以 EAL（Environment Abstraction Layer，环境抽象层）的 `--vdev` 参数构造虚拟设备。应用仍使用常规 ethdev 接口获取端口、配置队列并收发 mbuf，底层却可以是文件或软件队列。

![文件输入、软件 PMD、应用处理和输出文件的关系](assets/dpdk-virtual-pmd-offline-test.svg)

| 驱动 | 数据来源与去向 | 典型用途 |
| --- | --- | --- |
| net_pcap | PCAP 文件或 libpcap 支持的接口 | 固定输入、输出记录、离线回归 |
| net_ring | rte_ring 软件 FIFO | 进程内或显式配置的队列连接、模块测试 |
| 硬件 PMD | 实际网卡及其驱动 | 真实硬件卸载、时延和吞吐验证 |

net_pcap 的 `rx_pcap` 读取文件中的报文，`tx_pcap` 写入输出文件。不要将文件读取理解为按照抓包时刻精确重现线速时序。net_ring 则依赖软件队列，不能据此推断硬件 RSS 或 Flow Director 的支持情况。

## 三、最小验收流程

前提：Linux 上已构建 DPDK 21.11，包含 libpcap 开发依赖与 net_pcap 驱动，已有一份授权使用的短小脱敏输入 PCAP。CPU 编号、内存、权限按实际环境调整，输入与输出文件不得同名；输出文件若存在可能被覆盖。以下命令仅使用本地文件，禁用 PCI 扫描，不使用物理网卡。

```bash
dpdk-testpmd -l 0-1 --no-pci --no-huge \
  --vdev 'net_pcap0,rx_pcap=input.pcap,tx_pcap=output.pcap' \
  -- -i --nb-cores=1 --port-topology=loop
```

在交互控制台中选择 I/O 转发，启动后观察统计，输入文件读完再停止退出：

```text
set fwd io
start
show port stats all
stop
quit
```

该例用于验证最基本的文件输入和输出路径，不保证任意构建配置均可直接执行。对于业务程序，应在初始化 EAL 后调用设备配置、RX/TX 队列设置及端口启动接口，再循环调用 `rte_eth_rx_burst` / `rte_eth_tx_burst`。TX 返回值只表示接收了多少 mbuf，未被接收的 mbuf 应由应用根据所有权规则释放或有限重试。

## 四、如何设计可重复验证

不要只看“进程启动成功”。准备小规模、可审计的合法样本，并为每个样本预先写下预期：

- 输入文件报文数、输出文件报文数，以及应用按理由记录的处理计数。
- 在透传模式中，比较报文字节、长度和顺序；在有明确修改的模式中，核查指定字段及校验和，而不是要求完全相同。
- 检查空输入、截短输入及正常边界条件是否能够安全结束，不泄漏 mbuf 或崩溃。
- 在固定软件版本、输入哈希、参数条件下重复运行，记录退出状态和日志；为超时设置上限。

可用本地 `tcpdump -nn -r output.pcap` 等离线工具查看输出。输入样本应脱敏，实验产物不得随公开代码意外上传。

## 五、功能测试与性能测试的边界

PCAP PMD 的核心价值是缩短开发反馈周期。它的文件读取、内存拷贝、写盘及虚拟机调度路径和硬件 DMA 并不相同，不能直接推导物理网卡吞吐率、P99 线速时延、硬件 RSS、NUMA 跨节点代价、队列中断或真实双向连接行为。

建议分阶段验收：离线功能正确性 → 软件队列和生命周期测试 → 自有隔离环境中的真实接口测试 → 受控硬件基准。本文的命令已经按 21.11 文档核对参数语义，未在具体 DPDK 环境中实机执行；这里没有公布任何实测吞吐数据。

## 参考资料

- [DPDK 21.11 Libpcap and Ring Based Poll Mode Drivers](https://doc.dpdk.org/guides-21.11/nics/pcap_ring.html)
- [DPDK 21.11 Testpmd Application — Running the Application](https://doc.dpdk.org/guides-21.11/testpmd_app_ug/run_app.html)
