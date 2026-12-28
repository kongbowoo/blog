---
title: "SFT 监督微调：训练样本、学习目标和安全对齐边界"
category: "学习资源"
tags: ["LLM", "SFT", "模型训练", "对齐"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: sft-supervised-fine-tuning
---

# SFT 监督微调：训练样本、学习目标和安全对齐边界

## 一、SFT 在模型生命周期中的作用

预训练学习通用文本规律；监督微调（Supervised Fine-Tuning）利用示范任务及目标输出调整模型行为。公开 InstructGPT 研究包含监督示范微调与后续偏好学习，本节只讨论 SFT，不声称任何具体商用模型采用同样的数据、训练参数或全部安全机制。

![从样本到监督训练与独立评估](assets/sft-supervised-fine-tuning.svg)

## 二、样本是什么样的

下面是自编的无害教学样本。聊天格式通常由训练框架的 chat template 转换为 token 序列。

```json
{"messages":[{"role":"user","content":"把 25 摄氏度换算为华氏度。"},{"role":"assistant","content":"25 × 1.8 + 32 = 77 华氏度。"}]}
```

还可以使用无害示例训练模型识别权限边界，例如用户请求查看未授权的虚构他人笔记时，目标答复说明需要授权，并提供访问自己记录的替代路径。不要把真实私人数据放进训练集。

## 三、训练目标

对监督目标位置，使用交叉熵最小化正确下一个 token 的负对数概率。许多聊天微调实现只对 assistant 目标相关 token 计损失，但掩码具体规则依赖训练器与模板。样本数、分布、质量和角色格式都会影响泛化，不能靠少量示例保证固定行为。

## 四、验证与边界

先冻结测试集，比较基线与微调后的任务完成率、无害请求正确性、隐私边界、错误率，以及未见过表达上的泛化。安全行为还可能受偏好训练、系统指令、输入检查、工具授权与运行环境限制，不能把所有拒绝或安全控制归因于一条训练样本。本文未进行实际训练，未披露任何商业模型的内部数据或绕过安全控制的方法。

## 参考资料

- [Training language models to follow instructions with human feedback](https://arxiv.org/abs/2203.02155)
