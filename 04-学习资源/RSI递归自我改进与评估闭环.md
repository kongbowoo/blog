---
title: "大模型 RSI：递归自我改进与独立评估闭环"
category: "学习资源"
tags: ["LLM", "RSI", "评估", "AI Research"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: recursive-self-improvement-evaluation
---

# 大模型 RSI：递归自我改进与独立评估闭环

## 一、什么是 RSI

Recursive Self-Improvement（递归自我改进）描述系统利用现有能力提出候选改进，经评估筛选后更新下一轮能力。循环可以针对代码、提示、检索策略、数据集或训练参数，不一定意味着模型能够自主改写自己的基础权重。

![候选改进、独立评估和受控发布循环](assets/recursive-self-improvement-evaluation.svg)

## 二、可验证的闭环

设有基准版本 B、候选 C 和事先定义的评估 E。生成候选不代表改进；只有 E 的独立验证达到接受标准，且安全和回归指标不退化，才能批准升级。AlphaEvolve 是公开的候选算法生成与评价驱动的研究案例，不证明通用、无限、自主递归进化已经实现。

## 三、工程设计

- 建立固定基线、独立保留集和可复现评价脚本。
- 限制候选修改范围和资源预算，禁止候选直接更改评分器。
- 在隔离环境执行无害测试；保存候选版本、评价分布和失败原因。
- 只有人工或布置好的可靠发布门禁通过才采用候选；失败保留基线。

例如，给排序算法候选相同的小型测试集，验证结果正确性、稳定性和耗时；使用不同数据分布复检，防止只优化一个样例。

## 四、验证与风险

常见风险是评估过拟合、奖励投机、数据泄漏、退化积累和不可控副作用。设置停止条件，并将独立评估、授权与回滚机制置于候选生成器之外。这里没有实施任何自动改变真实系统的循环，也不保证持续性能提升。

## 参考资料

- [AlphaEvolve research overview](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/)
