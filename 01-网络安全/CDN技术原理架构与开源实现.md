---
title: CDN 技术原理、系统架构与开源实现
date: 2026-12-22
category: 网络安全
tags: [CDN, HTTP缓存, GSLB, Anycast, DDoS防护, 开源软件]
---

# CDN 技术原理、系统架构与开源实现

## 1. CDN 是什么

CDN（Content Delivery Network，内容分发网络）通过部署在不同地域和网络位置的边缘节点，将内容缓存或代理到更靠近用户的位置，使用户优先从边缘节点获取内容，而不是每次都访问中心源站。

主要价值：

- **降低访问时延**：缩短用户到内容服务节点的网络距离。
- **降低源站压力**：缓存静态内容，减少源站请求量、带宽和计算开销。
- **提高可用性**：通过多节点、健康检查和故障切换降低单点故障影响。
- **改善大规模分发能力**：将内容交付负载分散到多个 POP（Point of Presence）。
- **增强安全能力**：在边缘接入层集成 DDoS 缓解、WAF、访问控制和限速等能力。

CDN 不只是缓存服务器的集合，而是由边缘数据平面、全局控制平面、调度系统、缓存层级、源站保护和可观测平台组成的分布式系统。

## 2. CDN 总体架构

### 2.1 数据平面与控制平面

**数据平面（Data Plane）**负责实时处理用户流量：接收 TCP/TLS、HTTP/1.1、HTTP/2、HTTP/3/QUIC 连接；执行请求解析、安全检查、缓存查询和内容交付；在缓存未命中时向上级缓存或源站回源；采集访问日志和性能指标。

**控制平面（Control Plane）**负责域名接入、DNS/GSLB 策略、节点注册与健康检查、缓存和安全策略分发、TLS 证书管理、配置版本与回滚、监控告警、日志汇聚和租户管理。

两者应尽量解耦。控制平面故障不应导致已经运行的数据平面立即失去基本转发能力；边缘节点应具备本地配置缓存和安全的故障降级策略。

### 2.2 典型逻辑架构

    用户 / Client
          |
    DNS 调度 / Anycast / BGP
          |
     +----+-------------------+
     |                        |
    Edge POP A              Edge POP B
    接入与 TLS               接入与 TLS
    L4/L7 代理               L4/L7 代理
    WAF / DDoS               WAF / DDoS
    本地缓存                  本地缓存
     |                        |
     +-----------+------------+
                 |
          Regional Cache
                 |
           Origin Shield
                 |
           源站 / Origin

    全局控制平面：域名、调度、节点、证书、策略、监控、日志

### 2.3 一次典型访问流程

1. 客户端查询业务域名的 DNS 记录。
2. DNS 调度系统根据来源网络、节点健康状态、网络质量和策略返回目标地址；或者由 Anycast 路由将流量引导到合适的 POP。
3. 客户端与边缘节点建立 TCP/TLS 连接，或建立 QUIC 连接。
4. 边缘节点完成协议解析、安全检查和缓存键计算。
5. 查询本地缓存：Cache Hit 直接返回；Cache Miss 向上级缓存或源站请求；Stale 对象可按策略进行条件重新验证，或在允许时提供旧内容并异步刷新。
6. 获取到的内容按缓存策略存储并返回客户端。
7. 记录缓存状态、延迟、流量和安全事件。

DNS 调度和 Anycast 是不同机制：DNS 通过解析结果影响客户端连接目标；Anycast 通过多个网络位置宣告同一 IP 前缀，由 BGP 路由选择流量入口。两者可以组合使用。

## 3. CDN 核心技术

### 3.1 DNS 调度与 GSLB

GSLB（Global Server Load Balancing）负责在多个地域或 POP 之间进行全局流量调度。DNS 是常见入口，但 GSLB 不等同于 DNS 服务软件本身。

常见调度维度：

| 维度 | 说明 |
|---|---|
| 地理位置 | 根据客户端递归 DNS 或客户端地址估计来源地域 |
| 运营商 / 网络 | 选择网络路径和互联质量合适的节点 |
| RTT / 延迟 | 结合主动探测或被动观测评估网络质量 |
| 节点健康 | 排除故障或服务能力不足的节点 |
| 节点负载 | 结合 CPU、内存、连接数、带宽和队列状态 |
| 成本与策略 | 考虑跨区域带宽、运营成本和业务优先级 |

DNS 缓存、递归解析器位置、TTL 和客户端连接复用都会影响调度结果，因此 DNS 返回某个节点地址并不意味着每个终端用户都能被精确定位。

### 3.2 HTTP 缓存

缓存系统需要决定对象是否可存储、缓存对象如何区分、何时过期，以及过期后如何验证。

**Cache Key（缓存键）**用于判断两个请求能否共享同一个缓存对象。常见组成包括 Scheme、Host、URI Path、全部或选定 Query 参数、必要的请求头、内容编码、租户或业务隔离标识。

缓存键设计必须与业务语义一致。忽略必要的用户、语言、编码或租户维度，可能导致内容串用和数据泄露；把无意义参数全部纳入缓存键，则可能导致缓存碎片和高基数对象膨胀。

**常见 HTTP 缓存响应头**

| 字段 | 作用 |
|---|---|
| Cache-Control | 定义缓存策略 |
| max-age | 缓存可使用响应的时间 |
| s-maxage | 对共享缓存指定新鲜度时间 |
| no-store | 不应存储该响应 |
| no-cache | 使用前需要重新验证，并不等同于禁止存储 |
| private | 响应只适合私有缓存 |
| public | 明确允许共享缓存存储，但仍需遵守其他缓存约束 |
| Expires | 通过绝对时间表达过期时间 |
| ETag | 资源实体标签，用于条件验证 |
| Last-Modified | 资源修改时间，用于条件验证 |
| Vary | 指定哪些请求头会影响响应表示 |

HTTP 缓存规范的主要依据是 [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111)。

对象过期后，缓存可以使用 If-None-Match 或 If-Modified-Since 发起条件请求。源站返回 304 Not Modified 时，缓存可继续使用已有实体并更新元数据；返回新实体时则替换缓存对象。

**缓存淘汰**常见策略包括 LRU、LFU、FIFO、TTL，以及结合对象大小、回源成本和访问热度的成本感知策略。生产系统往往采用多维策略，而不是单独依赖某一种算法。

### 3.3 缓存一致性与刷新

- **Purge**：主动清理指定 URL 或对象。
- **Invalidation**：将对象标记为失效。
- **Revalidation**：通过 ETag 或 Last-Modified 重新验证。
- **Cache Tag**：按业务标签批量清理对象。
- **Stale-While-Revalidate**：后台重新验证期间，按策略继续提供旧内容。
- **预热（Prefetch）**：在活动或发布前提前将内容加载到边缘节点。

缓存刷新应考虑传播范围、失败重试、版本控制和操作审计。

### 3.4 缓存击穿、穿透与雪崩

| 问题 | 典型表现 | 防护措施 |
|---|---|---|
| 缓存击穿 | 热点对象过期，大量并发请求同时回源 | 请求合并、单飞机制、后台刷新 |
| 缓存穿透 | 请求大量不存在或不可缓存的对象 | 负缓存、访问控制、参数校验 |
| 缓存雪崩 | 大量对象集中失效，回源流量骤增 | TTL 随机化、分批刷新、回源限流 |
| 热点对象攻击 | 请求集中打向少数对象 | 热点识别、边缘扩容、请求速率控制 |
| 高基数缓存键 | 大量不同 URL 或 Query 组合导致缓存碎片 | 缓存键规范化、参数白名单、基数监控 |

**Request Collapsing（请求合并）**：同一个边缘节点同时收到大量对同一未缓存对象的请求时，可让一个请求负责回源，其余请求等待并共享结果，从而减少源站重复工作。实现时还要处理超时、取消、失败传播和对象大小限制。

### 3.5 多级缓存与源站保护

典型层级：

1. **Edge Cache**：靠近用户的边缘缓存。
2. **Regional Cache**：区域缓存，聚合多个边缘节点的回源请求。
3. **Parent Cache**：更上层的父缓存。
4. **Origin Shield**：集中回源保护层，减少源站收到的重复请求。
5. **Origin**：实际内容源站或对象存储。

多级缓存需要解决缓存键一致性、TTL 传递、缓存刷新传播、回源连接池、故障切换和跨区域带宽成本等问题。

### 3.6 边缘网络与协议处理

| 技术 | 关键知识 |
|---|---|
| TCP | 握手、拥塞控制、连接复用、超时 |
| TLS 1.2/1.3 | 证书、握手、会话恢复、密码套件 |
| HTTP/2 | 多路复用、流控、HPACK |
| HTTP/3 / QUIC | 基于 UDP 的传输、连接迁移、QPACK |
| epoll / 异步 I/O | 高并发事件处理 |
| sendfile / 零拷贝 | 降低数据搬运开销 |
| RSS / 多队列网卡 | 将流量分散到多个 CPU 核心 |
| NUMA | CPU、内存和网卡亲和性 |
| XDP / eBPF | 内核早期处理、观测和过滤 |
| DPDK | 用户态高速报文处理 |

并非所有 CDN 都需要 DPDK。HTTP 缓存节点通常可先采用成熟代理软件、操作系统网络栈和高效 I/O 模型；在高 PPS、特殊转发或需要专用数据面时，再评估 XDP 或 DPDK。

### 3.7 TLS 与回源连接

客户端到 CDN 边缘节点，以及 CDN 到源站，通常是两条独立连接：

    Client
      | TLS Connection A
      v
    CDN Edge
      | TLS Connection B
      v
    Origin

两段连接可以采用不同的证书、TLS 参数和连接策略。生产环境应明确回源是否强制 TLS、如何校验源站证书、如何防止源站被绕过，以及如何轮换证书和密钥。

### 3.8 监控与可观测性

| 指标 | 含义 |
|---|---|
| QPS | 每秒请求数 |
| PPS | 每秒数据包数 |
| Bandwidth | 流量带宽 |
| Cache Hit Ratio | 请求命中率 |
| Byte Hit Ratio | 字节命中率 |
| Origin QPS | 源站请求量 |
| Origin Bandwidth | 回源带宽 |
| TTFB | 首字节时间 |
| P50/P95/P99 | 延迟分位数 |
| 4xx / 5xx | 请求错误比例 |
| Active Connections | 活跃连接数 |
| Cache Eviction | 缓存淘汰量 |

请求命中率与字节命中率不能混为一谈：大量小文件命中可能让请求命中率很高，但大文件仍然回源时，字节命中率可能较低。

## 4. CDN 相关开源软件

以下软件按功能分类。软件功能范围、插件成熟度和许可条款可能随版本变化，正式选型前应核对对应版本文档、维护状态和许可证。

### 4.1 HTTP 缓存与反向代理

| 软件 | 定位 | 适合研究的内容 | 项目地址 |
|---|---|---|---|
| Apache Traffic Server（ATS） | 高性能 HTTP 代理与缓存 | 缓存存储、插件、多级缓存、回源 | https://trafficserver.apache.org/ |
| Varnish Cache | HTTP 缓存代理 | VCL、缓存策略、请求处理 | https://varnish-cache.org/ |
| NGINX | Web 服务与反向代理 | Proxy Cache、TLS、静态文件、负载均衡 | https://nginx.org/ |
| Envoy | 云原生 L4/L7 代理 | 动态配置、服务发现、过滤器、流量治理 | https://www.envoyproxy.io/ |
| Squid | 缓存代理 | ACL、代理缓存、传统代理场景 | https://www.squid-cache.org/ |

建议以 **Apache Traffic Server 作为主要 CDN 缓存研究对象**，使用 NGINX 研究入口代理，以 Varnish 对照理解缓存策略。Envoy 更适合研究云原生代理和动态控制。不要在入门阶段同时部署所有缓存引擎。

### 4.2 DNS 与调度

| 软件 | 主要用途 | 项目地址 |
|---|---|---|
| PowerDNS | 权威 DNS、API 管理 | https://www.powerdns.com/ |
| CoreDNS | 插件化 DNS、云原生 DNS | https://coredns.io/ |
| BIND 9 | 权威与递归 DNS | https://www.isc.org/bind/ |
| Knot DNS | 高性能权威 DNS | https://www.knot-dns.cz/ |

这些软件提供 DNS 服务能力，但不自动构成完整 GSLB。完整调度还需要地理和网络信息、主动探测、节点健康状态、策略引擎和故障处理。

### 4.3 路由与负载均衡

| 软件 | 主要用途 |
|---|---|
| FRRouting（FRR） | BGP、OSPF 等路由协议 |
| BIRD | BGP 与路由策略 |
| HAProxy | L4/L7 负载均衡 |
| Keepalived | VRRP、健康检查和 VIP 漂移 |
| LVS | Linux 四层负载均衡 |

Anycast 实验重点关注 BGP 前缀宣告、路由撤销、路由收敛、ECMP 和故障切换。实验室可先使用隔离网络和虚拟路由器，不需要一开始就申请公网 BGP。

### 4.4 TLS 与证书

| 软件 / 服务 | 主要用途 |
|---|---|
| OpenSSL | TLS 与密码学工具库 |
| Certbot | ACME 证书申请和续期 |
| acme.sh | ACME 客户端 |
| Let's Encrypt | 免费公开证书颁发机构 |
| Hitch | TLS 代理与终止 |

证书管理还应覆盖私钥保护、自动续期、配置分发、回滚和到期告警。

### 4.5 存储与元数据

| 软件 | 主要用途 |
|---|---|
| Ceph | 分布式对象、块和文件存储 |
| Redis | 热点状态、元数据和短期状态 |
| RocksDB | 边缘本地嵌入式键值存储 |
| S3 兼容对象存储 | 源站内容和大规模对象管理 |

边缘缓存一般优先考虑本地 SSD/NVMe 和内存，以降低访问延迟；源站内容存储则可以使用对象存储或分布式存储。两者不应简单混为一个存储层。

### 4.6 监控、日志与分析

| 软件 | 主要用途 |
|---|---|
| Prometheus | 指标采集和告警 |
| Grafana | 监控仪表盘 |
| Loki | 日志聚合 |
| OpenTelemetry | 指标、日志和链路追踪标准化 |
| ClickHouse | 海量访问日志和分析查询 |

建议将实时指标和访问日志分开设计：Prometheus 负责节点和服务指标，ClickHouse 负责访问明细和聚合分析，Grafana 提供统一展示。

### 4.7 安全防护

| 软件 / 技术 | 主要用途 |
|---|---|
| ModSecurity | Web 应用防火墙引擎 |
| Coraza | 可嵌入代理的开源 WAF 引擎 |
| Suricata | 网络威胁检测 |
| CrowdSec | 行为检测与协同威胁情报 |
| XDP / eBPF | 内核态早期过滤和观测 |
| DPDK | 用户态高速报文处理 |

WAF 主要处理应用层语义，Suricata 等网络检测引擎提供网络威胁分析，XDP/DPDK 偏向高性能数据面，彼此不能简单互相替代。

### 4.8 编排与管理后台

| 技术 | 用途 |
|---|---|
| Docker | 容器化部署 |
| Kubernetes | 集群编排 |
| Helm | Kubernetes 应用打包 |
| Ansible | 节点批量配置 |
| Go | 控制平面和管理 API |
| Python | 数据分析、实验和自动化 |
| PostgreSQL | 用户、域名、租户和策略数据 |
| React / Vue | 管理 Web |

## 5. CDN 典型部署场景

### 5.1 单节点 CDN

    Client
      |
      v
    CDN Node（NGINX / ATS、TLS、本地缓存）
      |
      v
    Origin Server

用途：学习缓存命中、缓存过期、回源、缓存键、TLS 终止和基础性能指标。

### 5.2 多地域边缘节点

    DNS / GSLB
       |
       +------ Edge A（上海）
       +------ Edge B（新加坡）
       +------ Edge C（东京）
                    |
              Regional Cache
                    |
                  Origin

用途：学习多地域节点部署、DNS 调度、健康检查、节点故障切换和区域缓存。

### 5.3 多级缓存与 Origin Shield

    Client -> Edge Cache -> Regional Cache -> Origin Shield -> Origin

用途：减少重复回源、聚合多个边缘节点的请求、保护源站并降低跨区域带宽成本。

### 5.4 Anycast CDN

多个地域的 POP 宣告相同服务 IP 前缀，由网络路由将用户流量送到某个 POP。Anycast 的实际流量入口由 BGP 路由和网络拓扑决定，不保证一定是地理距离最近的节点。需要考虑路由策略、上游网络、流量工程、故障撤路和连接状态。

### 5.5 CDN 与 DDoS 防护融合

    Internet
       |
    CDN Edge POP
       |
    接入与安全检测
       |
       +---- Cache Hit ----> 返回缓存
       |
       +---- Cache Miss ---> 回源风险控制
                                  |
                            Regional Cache
                                  |
                            Origin Shield
                                  |
                                Origin

安全检测不能只覆盖回源流量。即使缓存命中，攻击请求仍可能消耗边缘节点的连接、TLS、HTTP 解析、缓存查询和出口带宽资源。因此，接入层、缓存层和回源层都需要资源保护。

## 6. 推荐实验平台：OpenCDN Lab

### 6.1 参考技术栈

| 模块 | 建议选型 | 职责 |
|---|---|---|
| Edge Cache | Apache Traffic Server | 核心 HTTP 缓存 |
| Reverse Proxy | NGINX | 入口代理和静态服务 |
| Load Balancer | HAProxy | L4/L7 负载均衡 |
| DNS | PowerDNS | 权威 DNS 和管理接口 |
| GSLB | 自研 Go 服务 | 节点选择与调度策略 |
| Routing | FRRouting | BGP / Anycast 实验 |
| TLS | OpenSSL + ACME 客户端 | TLS 和证书管理 |
| Origin Storage | 对象存储 / Web 源站 | 内容源 |
| Metadata | Redis | 热点状态和短期元数据 |
| Management DB | PostgreSQL | 域名、用户、策略和租户 |
| Metrics | Prometheus | 实时指标 |
| Logs | ClickHouse | 访问日志和分析 |
| Dashboard | Grafana | 监控展示 |
| WAF | Coraza | 应用层安全检测 |
| Packet Processing | XDP / DPDK | 高性能网络处理 |
| Deployment | Docker / Kubernetes | 节点部署和编排 |

选型原则：

- 不要让一个代理软件承担所有职责。
- 缓存数据优先本地高速存储，控制元数据和访问日志分层存储。
- 数据平面与控制平面解耦。
- 配置下发需要版本、校验、灰度和回滚。
- 边缘节点在控制平面短时不可用时，应能继续使用最后一份有效配置。
- 先建立可测量的基线，再做性能优化。

### 6.2 分阶段部署

**阶段一：单节点实验**

部署 NGINX、ATS、一个源站和基础监控，验证 HTTP 缓存、Cache Hit/Miss、TTL、回源和缓存刷新。

**阶段二：多节点分布式实验**

增加 DNS/GSLB、多个 Edge 节点和 Regional Cache，验证节点调度、健康检查和故障切换。

**阶段三：生产架构模拟**

增加控制平面、证书管理、配置分发、多租户、日志分析、策略回滚和节点自动注册。

**阶段四：安全融合**

增加 WAF、L3/L4 检测、HTTP Flood 检测、缓存穿透识别、回源保护和 XDP/DPDK 实验。

## 7. CDN 性能与可靠性验收

| 类别 | 指标 |
|---|---|
| 请求处理 | QPS、并发连接、请求成功率 |
| 网络性能 | PPS、吞吐量、丢包率 |
| 缓存效率 | 请求命中率、字节命中率、淘汰率 |
| 回源保护 | Origin QPS、回源带宽、请求合并比例 |
| 延迟 | TTFB、P50、P95、P99 |
| 可靠性 | 节点可用率、故障切换时间、配置下发成功率 |
| 资源 | CPU、内存、磁盘 IOPS、网络队列 |
| 安全 | 异常请求识别率、误报率、拦截时延 |

建议设计三组基准测试：

1. 客户端直接访问源站。
2. 客户端访问 CDN，但禁用缓存。
3. 客户端访问 CDN，并启用缓存和多级回源。

对比源站 CPU、带宽、请求数、边缘资源消耗和客户端延迟。测试时应固定请求分布、对象大小、并发数、网络条件和测试时长，避免仅凭单次结果得出结论。

## 8. CDN 与 DDoS 防护的重点研究方向

CDN 的缓存和回源行为提供了传统网络层指标之外的应用语义信息，可用于构建更精细的攻击检测与资源保护策略。

| 攻击或异常类型 | 可观测特征 | 防护思路 |
|---|---|---|
| HTTP Flood | QPS、请求频率、URI 分布、状态码 | 行为检测、分级限速 |
| 随机 URI 攻击 | Cache Miss 比例、路径熵、回源增量 | URI 分布分析、回源保护 |
| 缓存穿透 | 不存在对象请求、负缓存命中情况 | 负缓存、请求校验 |
| 热点对象攻击 | 单对象请求集中度、连接与带宽 | 热点识别、对象级限速 |
| 随机 Query 攻击 | Cache Key 基数快速增加 | 参数规范化、键空间约束 |
| 回源攻击 | Origin QPS、回源带宽、连接数 | 请求合并、回源限速 |
| 慢速连接 | 并发连接数、连接持续时间、请求进度 | 超时、连接配额和资源控制 |
| L3/L4 Flood | PPS、带宽、协议分布、异常标志 | 上游清洗、XDP/DPDK 等数据面 |

值得研究的联合检测模型：

- 将缓存命中率、缓存未命中率与回源请求量关联。
- 将 Cache Key 基数、URI 熵和请求分布关联。
- 将 TLS 握手量、连接建立速率与 CPU 消耗关联。
- 将边缘节点 CPU、内存、磁盘 I/O 与请求类别关联。
- 区分正常热点流量、内容发布导致的缓存刷新和恶意回源流量。

一个有价值的研究问题是：能否建立 CDN 资源消耗模型，将 TLS 握手、HTTP 解析、缓存查询、对象读取、回源连接和响应传输的成本分解，并根据实时资源指标预测节点或源站的资源耗尽风险。

这类方案应通过受控实验验证检测精度、误报率、拦截时延、源站减载效果和边缘节点额外开销。

## 9. 12 周学习与实战路线

建议每周投入约 5～6 小时，采用“原理学习、源码阅读、部署实验、数据验收”的方式。

| 周次 | 学习主题 | 核心内容 | 阶段交付 |
|---|---|---|---|
| 第 1 周 | CDN 基础架构 | POP、Edge、Origin、控制平面和数据平面 | 架构图与访问时序图 |
| 第 2 周 | HTTP 缓存协议 | RFC 9111、Cache-Control、ETag、Vary、Cache Key | HTTP 缓存实验 |
| 第 3 周 | ATS 实现 | 安装、缓存存储、配置和插件 | 独立缓存节点 |
| 第 4 周 | 缓存算法与性能 | LRU/LFU、热点、请求合并、缓存击穿 | 缓存性能报告 |
| 第 5 周 | 代理与负载均衡 | NGINX、HAProxy、TLS、HTTP/2 | 完整接入与回源链路 |
| 第 6 周 | DNS 与 GSLB | PowerDNS、GeoDNS、健康检查和调度 | 多节点 DNS 调度 |
| 第 7 周 | 多级缓存 | Edge、Regional、Origin Shield、预热 | 多级缓存实验 |
| 第 8 周 | 路由与 Anycast | BGP、FRR、BIRD、ECMP、故障切换 | Anycast 仿真实验 |
| 第 9 周 | 性能优化 | 连接复用、QUIC、I/O、NUMA、SSD | 性能优化报告 |
| 第 10 周 | CDN 安全 | DDoS、WAF、Bot、缓存穿透和回源保护 | 安全检测模块 |
| 第 11 周 | 控制平面 | Go、PostgreSQL、节点管理、策略分发 | CDN 管理后台 |
| 第 12 周 | 综合验收 | 集群部署、压力测试、故障演练 | OpenCDN Lab 1.0 |

每周验收都应包含实验拓扑、关键配置、测试方法、原始指标、结果分析和未解决问题。

## 10. 推荐阅读与项目入口

### 标准与协议

- [RFC 9111 - HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9000 - QUIC](https://www.rfc-editor.org/rfc/rfc9000)

### 核心开源项目

- [Apache Traffic Server](https://trafficserver.apache.org/)
- [Varnish Cache](https://varnish-cache.org/)
- [NGINX](https://nginx.org/)
- [Envoy Proxy](https://www.envoyproxy.io/)
- [PowerDNS](https://www.powerdns.com/)
- [FRRouting](https://frrouting.org/)
- [Prometheus](https://prometheus.io/)
- [ClickHouse](https://clickhouse.com/)
- [Coraza WAF](https://coraza.io/)

## 11. 总结与学习建议

CDN 应当被理解为一个分布式内容交付系统，而不是简单的反向代理或缓存服务器。

建议按照以下顺序深入：

1. **先掌握 HTTP 缓存**：理解 Cache Key、TTL、ETag、缓存一致性和请求合并。
2. **再研究 ATS**：从真实软件实现中理解缓存存储、回源和插件机制。
3. **然后研究 DNS/GSLB 与多级缓存**：理解分布式节点如何协同。
4. **继续研究 BGP/Anycast 和高性能网络**：理解全球流量如何进入边缘节点。
5. **最后建设控制平面和安全能力**：形成具备节点管理、策略分发、监控和 DDoS 防护能力的完整系统。

推荐以 Apache Traffic Server 为主要缓存研究对象，以 NGINX 为入口代理，以 PowerDNS 和 FRRouting 开展调度与路由实验，逐步建设 OpenCDN Lab。

最终目标不是简单地把多个开源软件拼在一起，而是理解它们的职责边界、数据流、故障模式和性能瓶颈，并通过可重复的实验验证架构设计。
