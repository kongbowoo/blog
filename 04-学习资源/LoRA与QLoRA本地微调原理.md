---
title: "LoRA 与 QLoRA：低资源本地微调的参数及显存设计"
category: "学习资源"
tags: ["LLM", "LoRA", "QLoRA", "微调"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: lora-qlora-local-finetuning
---

# LoRA 与 QLoRA：低资源本地微调的参数及显存设计

## 一、全量微调与参数高效微调

全量微调更新基础模型的许多参数，同时需要梯度、优化器状态和训练激活。LoRA 冻结原始权重 W，只训练两个低秩矩阵 A、B，使有效权重成为 W + sBA（s 是通常依赖 alpha/r 的缩放）。对于 m×n 的矩阵，适配参数量是 r(m+n)，而不是 mn。

![冻结基础矩阵和训练低秩适配器](assets/lora-qlora-local-finetuning.svg)

## 二、QLoRA 的区别

QLoRA 将基础权重低比特量化保存，训练时对所需运算进行反量化，并通过冻结权重向低秩适配器传播梯度。它不意味着所有训练张量均为 4 bit。参数计数节省也不等于显存按相同比例下降：激活、序列长度、批量、优化器和框架开销仍存在。

## 三、开始本地实验

```python
m = n = 4096
r = 8
trainable = r * (m + n)
assert trainable == 65536
print(trainable / (m*n))
```

先选小模型和公开许可的无害训练数据。在独立环境核对 PyTorch/CUDA 兼容性，记录基线，固定随机种子与训练/验证划分；从短序列和小批量开始，观察真实峰值显存，再调整梯度累积或检查点策略。不要根据显卡标称容量保证某个模型可训练。

## 四、验证方法与界限

同时评估验证损失、目标任务指标、基线能力和未见过的案例。LoRA 适配器必须与对应基础模型、tokenizer 及模型结构兼容；合并或重新量化后需要再次评估。本篇仅解释原理和参数估算，未进行 GPU 训练，不声称任何实际加速、显存或准确率成绩。

## 参考资料

- [LoRA paper](https://arxiv.org/abs/2106.09685)
- [QLoRA paper](https://arxiv.org/abs/2305.14314)
