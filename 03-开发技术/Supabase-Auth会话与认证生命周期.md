---
title: "Supabase Auth 会话生命周期：登录、刷新与退出"
category: "开发技术"
tags: ["Supabase", "Auth", "JWT", "Web"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: supabase-auth-session-lifecycle
---

# Supabase Auth 会话生命周期：登录、刷新与退出

## 一、登录不是持久的授权声明

Supabase Auth 负责认证并建立用户会话。客户端通常持有短期访问令牌和刷新令牌，以访问令牌访问数据 API；刷新机制在访问令牌到期时为有效会话获取新的令牌。会话存在不代表每条数据都允许访问，数据库 grants 和 RLS 仍负责授权。

![浏览器认证后携带访问令牌，通过刷新会话和独立权限校验](assets/supabase-auth-session-lifecycle.svg)

## 二、会话状态与认证流程

登录、令牌刷新、重新加载页面和退出分别对应不同状态。使用官方客户端处理会话事件和刷新流程，而不是自行解析令牌后就认为身份已验证。PKCE 是某些重定向认证流程的安全机制；在需要回调的应用中，应使用可信回调 URL、正确的客户端与服务端边界。

## 三、应用侧的最小状态模型

| 状态 | 页面行为 |
| --- | --- |
| Initializing | 恢复会话前不访问用户数据 |
| Anonymous | 仅提供经授权的游客功能 |
| Authenticated | 使用已验证会话加载该用户记录 |
| Refresh failed | 停止敏感请求，引导重新登录 |
| Signed out | 解除用户订阅并清理私有客户端缓存 |

退出时不要把前一账号的状态显示给后一账号。已签发的访问令牌可能在有效期内仍可使用，因此服务端不能假定客户端退出等于所有 token 即刻失效；高安全性场景需额外策略。

## 四、验收与边界

使用虚构测试账号检查注册输入、登录、有效令牌刷新、会话失效、退出、跨设备状态以及错误处理。确认高权限秘钥不在浏览器源代码内，避免日志记录令牌。是否要求邮件确认是具体业务安全策略，不应为了简化体验随意取消；本文未改变任何真实认证配置或执行实际注册测试。

## 参考资料

- [Supabase user sessions](https://supabase.com/docs/guides/auth/sessions)
- [Supabase PKCE flow](https://supabase.com/docs/guides/auth/sessions/pkce-flow)
- [Supabase signing out](https://supabase.com/docs/guides/auth/signout)
