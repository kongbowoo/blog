---
title: Lab 01：ATS 单节点反向代理缓存
date: 2026-12-22
---

# Lab 01：ATS 单节点反向代理缓存

<badge>待在本地环境执行</badge>

## 1. 实验目标

搭建本地源站和 ATS 反向代理缓存，验证：

- ATS 可以根据 remap 规则将请求转发到源站。
- 第一次请求会访问源站。
- 相同 URL 的第二次请求在缓存新鲜时应由 ATS 提供，不再新增源站访问记录。
- 通过改变 URL 或缓存响应头观察缓存行为。

## 2. 拓扑

```text
curl / Browser
      |
      | HTTP :8080  Host: cdn.lab
      v
Apache Traffic Server
      |
      | HTTP :8081
      v
Python Origin Server
```

所有服务仅监听本机回环地址，不对公网开放。

## 3. 前置条件

- Ubuntu 24.04（Windows 11 用户可通过 WSL2 安装）。
- 已按 [环境指南](../../00-研究路线与环境.md) 编译并安装 ATS 10.2.2 到 `/opt/ats`。
- Python 3 和 curl 可用。
- 本实验不需要公网域名或公网服务器。

## 4. 启动源站

在本目录执行：

```bash
python3 origin.py
```

源站监听 `127.0.0.1:8081`，内容固定并返回 `Cache-Control: public, max-age=120` 与 ETag。每次源站请求都会追加记录到 `origin-access.log`。

## 5. 配置 ATS

先备份当前 ATS 配置目录。安装前缀为 `/opt/ats` 时，默认配置目录通常是 `/opt/ats/etc/trafficserver`；请以 `/opt/ats/bin/traffic_layout` 的实际输出为准。

先定位配置目录：

```bash
/opt/ats/bin/traffic_layout
```

源码安装前缀为 `/opt/ats` 时，通常使用 `/opt/ats/etc/trafficserver`。在确认该路径后执行：

```bash
CFG=/opt/ats/etc/trafficserver
sudo cp -a "$CFG" "${CFG}.backup.$(date +%Y%m%d%H%M%S)"
sudo cp config/records.yaml "$CFG/records.yaml"
sudo cp config/remap.config "$CFG/remap.config"
sudo cp config/storage.yaml "$CFG/storage.yaml"
sudo mkdir -p /tmp/opencdn-lab-cache
```

确认 ATS 运行用户对 `/tmp/opencdn-lab-cache` 有读写权限，再启动服务。不同安装方式的运行用户可能不同，先通过进程信息和服务脚本确认，勿盲目将目录权限设为 777。

示例 `storage.yaml` 使用独立实验目录和 256 MB 空间。**不要把这些文件直接覆盖到已有生产节点，也不要在没有备份时修改现有缓存布局。**

配置核心：
- 监听端口：8080
- HTTP 缓存：启用
- Reverse Proxy：启用
- Remap：`http://cdn.lab/` → `http://127.0.0.1:8081/`
- 缓存存储：实验专用目录

启动 ATS：

```bash
sudo /opt/ats/bin/trafficserver start
sudo /opt/ats/bin/traffic_ctl server status
```

如果你的安装前缀或配置目录不同，先用 `traffic_layout` 查看实际路径，再调整配置复制位置。

## 6. 执行测试

```bash
curl -i -H 'Host: cdn.lab' http://127.0.0.1:8080/asset.txt
curl -i -H 'Host: cdn.lab' http://127.0.0.1:8080/asset.txt
```

查看源站日志：

```bash
cat origin-access.log
```

预期：在缓存对象仍新鲜、响应可缓存且没有其他缓存绕过条件时，两次相同请求只产生一次源站 GET 记录。此结果必须在本地实际执行后才能标记为通过。

自动化测试：

```bash
python3 test_cache.py
```

脚本将先清理实验源站日志，再发送两次请求，并检查源站 GET 计数是否为 1。若失败，脚本会输出响应和日志，不能直接推断是 ATS 缓存实现缺陷；应先排查配置加载、remap、Host、缓存策略和日志路径。

## 7. 关键观察

| 观察项 | 命令/位置 | 目的 |
|---|---|---|
| ATS 版本 | `traffic_server -V` | 固定版本 |
| 运行状态 | `traffic_ctl server status` | 确认服务 |
| 配置目录 | `traffic_layout` | 确认路径 |
| 源站访问 | `origin-access.log` | 验证回源次数 |
| ATS 诊断日志 | ATS 配置目录对应日志路径 | 查缓存决策 |
| Via 响应头 | `curl -i` | 查看代理链信息 |

## 8. 常见问题

- **第二次仍访问源站**：确认源站返回可缓存响应、ATS 启用了 HTTP cache、remap 规则正确、请求 URL 一致。
- **请求返回 404/502**：检查源站是否启动、端口是否正确、remap 目标地址是否可达。
- **配置未生效**：检查配置目录是否正确；remap 变更可尝试 `traffic_ctl config reload`；存储布局变化通常需要重启。
- **缓存数据目录权限错误**：确保 ATS 运行用户对实验目录有读写权限。
- **端口冲突**：确认 8080、8081 未被其他进程占用。

## 9. 清理

停止 ATS 和源站进程，删除实验专用缓存目录及 `origin-access.log`。不要删除或清空其他 ATS 实例的缓存目录。

## 10. 实验记录模板

- ATS 版本：
- OS / Kernel：
- 安装前缀：
- 缓存目录：
- 首次请求状态码：
- 第二次请求状态码：
- 两次源站 GET 计数：
- 关键日志：
- 是否通过：
- 问题与分析：
- 实验日期：

## 11. 下一步

完成本实验后，进入缓存命中路径源码追踪：从 HttpSM 发起缓存查找，定位 CacheProcessor / CacheVC，再关联 Directory、Stripe 与对象读取。
