---
title: "DPDK RSS 与 Flow Director：硬件分流原理与编程"
category: "性能优化"
tags: ["DPDK", "RSS", "Flow Director", "rte_flow"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: dpdk-rss-flow-director
---

# DPDK RSS 与 Flow Director：硬件分流原理与编程

## 一、为什么需要两种分流机制

在多核数据面中，网卡将接收报文放入 RX 队列，由绑定 CPU 核的轮询线程消费。如果所有流量集中到一个队列，多核并行很难发挥作用；如果同一个有状态会话被任意分发到多个核，还可能增加共享状态同步成本。

RSS（Receive Side Scaling）解决的是基于流特征的分布问题；Flow Director 是部分网卡提供的硬件流分类/导向机制，适合把符合指定条件的报文导向特定队列。两者可以协同工作，但具体能力取决于网卡及其 PMD。

![端口级 RSS 与匹配规则的队列分配](assets/dpdk-rss-flow-director.svg)

## 二、RSS 的基本原理

典型实现从报文首部选取可配置字段（例如源/目的 IP、端口和传输层协议），计算哈希值，再通过重定向表 RETA 映射到接收队列。哈希字段选择、密钥、RETA 容量及哈希算法均有硬件限制。

相同哈希输入通常获得相同的队列映射，但不能直接假设正反向会话天然落在同一队列。若要求双向会话亲和，需要验证对称哈希能力或实施软件层的重新分发。单个大流也可能造成单队列热点，RSS 不等同于按瞬时负载均匀调度。

## 三、Flow Director 与 rte_flow

Flow Director 是硬件或驱动特定术语，不是所有网卡上的统一接口。DPDK 推荐通过通用流规则 API rte_flow 描述匹配条件和处理动作，由 PMD 决定如何实现。

| 对比维度 | 端口级 RSS | 匹配规则导向 |
|---|---|---|
| 匹配方式 | 哈希分配 | 显式协议或字段匹配 |
| 队列选择 | RETA 或设备配置 | QUEUE 或 RSS action |
| 典型场景 | 普通业务多核均衡 | 特定业务分类、专用核 |
| 状态开销 | 哈希与重定向表 | 硬件规则表容量 |
| 可移植性 | 受 PMD 能力约束 | rte_flow 统一描述，实际支持有差异 |

## 四、DPDK 21.11：端口级 RSS 配置

以下为初始化流程中的代码片段，假设 EAL、端口、mempool 和队列数已经准备好。队列创建、端口启动、错误清理应由调用方完成；不是独立可运行程序。

```c
struct rte_eth_dev_info info;
struct rte_eth_conf conf = {0};
int rc = rte_eth_dev_info_get(port_id, &info);
if (rc != 0)
    return rc;

uint64_t wanted = RTE_ETH_RSS_NONFRAG_IPV4_TCP |
                  RTE_ETH_RSS_NONFRAG_IPV4_UDP;
uint64_t supported = wanted & info.flow_type_rss_offloads;
if (supported != wanted || nr_rx > info.max_rx_queues)
    return -ENOTSUP;

conf.rxmode.mq_mode = RTE_ETH_MQ_RX_RSS;
conf.rx_adv_conf.rss_conf.rss_hf = supported;
rc = rte_eth_dev_configure(port_id, nr_rx, nr_tx, &conf);
if (rc != 0)
    return rc;
/* Next: configure RX/TX queues, then start the port. */
```

如需调整 RETA，应使用设备报告的 reta_size，并根据每个目标队列的可用性设置，不能写死网卡表长度。

## 五、使用 rte_flow 指定队列

下面示例描述匹配 IPv4/UDP 业务并导向已创建的队列 2。它演示的是通用流规则语义，而不是保证所有设备必然使用某一种 Flow Director 硬件实现。

```c
struct rte_flow_attr attr = {.ingress = 1};
struct rte_flow_item pattern[] = {
    {.type = RTE_FLOW_ITEM_TYPE_ETH},
    {.type = RTE_FLOW_ITEM_TYPE_IPV4},
    {.type = RTE_FLOW_ITEM_TYPE_UDP},
    {.type = RTE_FLOW_ITEM_TYPE_END}
};
struct rte_flow_action_queue queue = {.index = 2};
struct rte_flow_action actions[] = {
    {.type = RTE_FLOW_ACTION_TYPE_QUEUE, .conf = &queue},
    {.type = RTE_FLOW_ACTION_TYPE_END}
};
struct rte_flow_error error = {0};

if (rte_flow_validate(port_id, &attr, pattern, actions, &error) != 0)
    return NULL;
struct rte_flow *flow =
    rte_flow_create(port_id, &attr, pattern, actions, &error);
/* On shutdown, destroy the successfully created flow. */
return flow;
```

如果需要更精确地匹配某个 UDP 端口，应用可以配置对应 item 的 spec 和 mask，并按协议使用网络字节序。在真实工程中，必须处理重叠规则、优先级、规则容量和销毁失败。

## 六、能否使用 rte_flow_create 配置 RSS？

可以。与 QUEUE 仅指定一个队列不同，RTE_FLOW_ACTION_TYPE_RSS 为匹配的报文指定一组接收队列及哈希配置。

```c
const uint16_t queues[] = {0, 1, 2, 3};
struct rte_flow_action_rss rss = {
    .func = RTE_ETH_HASH_FUNCTION_DEFAULT,
    .level = 0,
    .types = RTE_ETH_RSS_NONFRAG_IPV4_UDP,
    .queue_num = RTE_DIM(queues),
    .queue = queues
};
struct rte_flow_action rss_actions[] = {
    {.type = RTE_FLOW_ACTION_TYPE_RSS, .conf = &rss},
    {.type = RTE_FLOW_ACTION_TYPE_END}
};
/* Reuse the IPv4/UDP pattern and ingress attributes above. */
if (rte_flow_validate(port_id, &attr, pattern, rss_actions, &error) != 0)
    return NULL;
return rte_flow_create(port_id, &attr, pattern, rss_actions, &error);
```

这里的 queues 必须是已配置的接收队列。types 为零在流规则的 RSS action 中不等同于关闭 RSS；不要将端口级 API 的语义直接迁移到流规则 API。网卡对 action 组合、层级和哈希类型的支持也可能不同。

## 七、工程验证与边界

在自有实验环境中先使用合法小规模业务流量，验证每队列计数、RSS 哈希字段、单流亲和、不同流分布以及规则命中情况。再检查 NUMA 本地内存、队列绑定与端口吞吐量。对不支持的规则，应拒绝配置或显式选择软件回退，避免误以为硬件规则已经生效。

代码片段已按 DPDK 21.11 文档核对接口语义；尚未使用特定物理网卡编译运行，实际支持和性能需实机验证。不同版本和 PMD 不应直接套用配置。

## 参考资料

- [DPDK 21.11 Generic flow API](https://doc.dpdk.org/guides-21.11/prog_guide/rte_flow.html)
- [DPDK 21.11 RSS action structure](https://doc.dpdk.org/api-21.11/structrte__flow__action__rss.html)
- [DPDK 21.11 Flow Performance Tool](https://doc.dpdk.org/guides-21.11/tools/flow-perf.html)
