---
title: "HTTP、HTTPS 与 HTTP/3：传输层、握手和请求的关系"
category: "网络安全"
tags: ["HTTP", "HTTPS", "TLS", "QUIC"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: http-tls-quic-layering
---

# HTTP、HTTPS 与 HTTP/3：传输层、握手和请求的关系

## 一、HTTP 和 HTTPS 不能混用时序

HTTP 定义方法、字段和响应语义。HTTP/1.1 明文连接通常在 TCP 建立后直接发送 HTTP 请求，不存在 TLS ClientHello。HTTPS 在安全传输之上承载 HTTP；TLS 1.3 建立加密上下文时会交换握手消息。同一连接可以承载多次请求，不应把每个请求都画成一次新的连接与握手。

![HTTP明文、HTTPS/TCP/TLS、HTTP/3/QUIC层次对照](assets/http-tls-quic-layering.svg)

## 二、三个典型协议栈

| 场景 | 典型底层 | 应用消息 |
| --- | --- | --- |
| 明文 HTTP/1.1 | TCP | HTTP 文本请求与响应 |
| HTTPS（HTTP/1.1 或 HTTP/2） | TCP + TLS | HTTP 文本或 HTTP/2 帧 |
| HTTP/3 | UDP + QUIC（集成 TLS 1.3） | HTTP/3 帧 |

HTTP/2 使用二进制帧和流，多路复用的连接与 HTTP/1.1 不同。HTTP/3 依托 QUIC 的流机制，不能把传统 TCP 三次握手添加到其时序中。TLS 会话恢复和 0-RTT 有专门条件与安全约束，本文不展开其特殊路径。

## 三、如何画出正确时序

先选择协议、版本、连接是否从零建立、是否启用 TLS，再选择应用请求类型。将 TCP、TLS、HTTP 事件分层标注；对于已存在连接，省略重复握手但注明连接复用。不要因请求方法为 POST 就自动添加 TLS。

## 四、验证与边界

使用自有服务和合法普通请求，在公开标准与本地抓包中核对版本、连接层次、方向和消息位置。加密情况下网络观察者不一定能读取 HTTP 内容，不能把服务端应用事件等同于可见明文字段。本文仅解释正常协议机制，不涉及攻击实现。

## 参考资料

- [HTTP semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
- [TLS 1.3 RFC 8446](https://www.rfc-editor.org/rfc/rfc8446)
- [HTTP/2 RFC 9113](https://www.rfc-editor.org/rfc/rfc9113)
- [HTTP/3 RFC 9114](https://www.rfc-editor.org/rfc/rfc9114)
