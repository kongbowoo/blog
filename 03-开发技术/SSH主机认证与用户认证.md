---
title: "SSH 主机认证与用户认证：公私钥、known_hosts 与信任边界"
category: "开发技术"
tags: ["SSH", "OpenSSH", "认证", "Linux"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: ssh-host-user-authentication
---

# SSH 主机认证与用户认证：公私钥、known_hosts 与信任边界

## 一、两个身份验证方向

SSH（Secure Shell）建立加密传输后，客户端要确认远端主机确实是预期主机，服务器随后确认客户端用户有权登录。主机密钥和用户密钥的用途不同。即使用户身份正确，也不能省略主机身份验证。

![主机身份验证与用户身份验证两个独立阶段](assets/ssh-host-user-authentication.svg)

## 二、三个常见文件角色

| 对象 | 作用 |
| --- | --- |
| 用户私钥 | 留在授权客户端，证明持有相应私钥 |
| authorized_keys | 服务器端限定允许登录的用户公钥及约束 |
| known_hosts | 客户端记录已信任的主机身份 |

私钥不是发送到远端以便比对的密码；公钥身份通过签名证明。known_hosts 的初始信任必须来自可信指纹核对或适当的主机证书机制。

## 三、工程实践

为普通自动部署设计受限账户、最小操作范围及独立密钥，避免把个人管理员凭据当作部署凭据。使用 StrictHostKeyChecking 等机制检查主机密钥，发生变化时停止并经可信渠道确认变更，而非自动忽略告警。生产密钥应由受控秘钥管理系统保存，限制访问并建立轮换与撤销流程。

示例不提供真实主机地址、凭据或远端操作命令。可在自有测试环境观察正常身份识别、无授权用户拒绝、主机指纹变化拒绝以及撤销授权后的行为。

## 四、验证边界

SSH 连接建立只证明相关认证条件通过，不等于登录者有权执行任何命令；目标主机还要实施账号、文件和命令权限控制。共享主机中不同项目应隔离，认证日志保留必要事件而不记录敏感凭据。

## 参考资料

- [SSH authentication protocol RFC 4252](https://www.rfc-editor.org/rfc/rfc4252)
- [OpenSSH ssh_config manual](https://man.openbsd.org/ssh_config)
