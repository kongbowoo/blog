---
title: "Supabase RLS 与跨设备同步：身份隔离、并发冲突和删除一致性"
category: "开发技术"
tags: ["Supabase", "PostgreSQL", "RLS", "跨设备同步"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: supabase-rls-device-sync
---

# Supabase RLS 与跨设备同步：身份隔离、并发冲突和删除一致性

## 一、从本地存储走向云端同步

静态 Web 应用可以将学习进度、收藏和笔记保存在浏览器中，但本地记录不会自然同步到其他设备。使用 Supabase Auth 和 PostgreSQL 可以实现云端持久化：Auth 确认用户身份，数据库保存状态，RLS（Row Level Security，行级安全）限制每个用户能读写的记录。同步协议则独立负责版本冲突、重试与删除。

![两个设备经身份验证与 RLS 异步读取和提交用户状态](assets/supabase-rls-device-sync.svg)

## 二、认证与授权的边界

浏览器中的可发布 API key 只代表应用访问级别，不能替代用户身份。登录后，请求携带用户的有效访问令牌，数据库通过 `auth.uid()` 获取身份。在暴露的数据表上同时设置 SQL grants 和 RLS：grants 控制能否执行某种操作，RLS 决定能访问哪些行。不能仅依靠页面隐藏、客户端过滤或用户自行填写的 ID 隔离账户。

高权限服务密钥可以绕过 RLS，必须留在受控后端，不能进入前端构建产物。跨设备记录必须以经过验证的账户为边界；游客记录在本地保存，只有用户明确迁移时才进入登录账户。

## 三、最小数据模型及访问策略

以下是独立演示表，适用于用户仅管理自己记录的简单笔记应用。请在测试项目中检查 grants、策略和访问路径后再接入生产。

```sql
create table public.sync_notes_demo (
  owner_id uuid not null references auth.users(id) on delete cascade,
  item_id uuid not null,
  content text not null,
  revision bigint not null default 1 check (revision > 0),
  deleted boolean not null default false,
  primary key (owner_id, item_id)
);

alter table public.sync_notes_demo enable row level security;
revoke all on public.sync_notes_demo from anon, authenticated;
grant select, insert, update on public.sync_notes_demo to authenticated;

create policy read_own on public.sync_notes_demo
  for select to authenticated
  using (owner_id = (select auth.uid()));

create policy create_own on public.sync_notes_demo
  for insert to authenticated
  with check (owner_id = (select auth.uid()));

create policy change_own on public.sync_notes_demo
  for update to authenticated
  using (owner_id = (select auth.uid()))
  with check (owner_id = (select auth.uid()));
```

这里没有给普通用户物理删除权限，使用 deleted 标记表示逻辑删除。UPDATE 的 USING 校验旧记录，WITH CHECK 校验修改后的记录，避免把记录所有权改给另一账户。RLS 只是账户隔离，不自动限制同一个用户如何修改 revision；若 revision 是业务完整性约束，必须由受控服务端接口或数据库 RPC 执行固定的版本递增和状态转换，收回直接修改相关字段的权限。本示例未实现该完整 RPC。

## 四、版本号、并发与重试

假设设备 A 和设备 B 同时读取 revision=7。A 修改成功后版本变为 8；B 仍依据 7 提交，必须识别冲突，而不是无条件覆盖。服务端可在单条原子 UPDATE 中检查预期旧版本：

```sql
-- 由可信的同步服务以参数化方式执行；变量对应请求参数
update public.sync_notes_demo
set content = $1, revision = revision + 1
where owner_id = $2 and item_id = $3
  and revision = $4 and deleted = false
returning item_id, revision, content, deleted;
```

返回一行代表发生了更新，零行则表示记录不存在、无权限、已删除或版本不匹配，不能直接假定一定是冲突。服务端应验证身份、在相应访问权限下重新读取并以不泄露他人资源存在性的方式返回结果。创建、更新、删除都需要单独定义状态转换。

| 情况 | 处理方式 |
| --- | --- |
| 相同版本的两个更新 | 一个成功，另一方重新读取并合并或提示冲突 |
| 离线后恢复连接 | 按持久化操作队列提交，以服务端版本为准 |
| 请求超时且提交结果未知 | 使用稳定操作 ID 查询/重试；服务端持久化去重结果 |
| 删除后另一台设备回连 | 删除标记参与版本检查，阻止旧副本覆盖 |
| 游客切换为登录态 | 明确迁移范围，记录归属确认后合并 |

操作 ID 的唯一约束与业务更新应在同一事务中实施，不能单靠客户端判断重复。同步游标如果基于时间戳，还需处理同一时间戳的多条记录和服务端顺序，不能简单以设备本地时钟判定新旧。

## 五、验收测试与工程边界

使用独立的测试项目与虚拟账户设计以下用例：

- 账户 A 无法读取、插入或修改归属账户 B 的记录；未登录访问被拒绝。
- 双设备使用同一旧版本更新时，不发生静默数据覆盖。
- 删除后模拟离线设备回连，已删除记录不会复活。
- 断网、超时、重试、重新登录不产生重复记录。
- 游客迁移失败可恢复，迁移不会把前一登录账户的数据传给另一账户。
- 检查浏览器构建产物和日志，不包含高权限凭据。

本文是独立的通用架构说明，SQL 按 PostgreSQL 和 Supabase 文档复核，未连接任何真实用户数据库执行。RLS 策略必须与数据库权限、服务端身份、RPC 安全和项目级测试共同落实；没有声称已实现完整的跨设备同步系统。

## 参考资料

- [Supabase Row Level Security](https://supabase.com/docs/guides/database/postgres/row-level-security)
- [Supabase API keys](https://supabase.com/docs/guides/getting-started/api-keys)
- [PostgreSQL UPDATE](https://www.postgresql.org/docs/current/sql-update.html)
