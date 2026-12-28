---
title: "大模型推理：Prefill、Decode 与 KV Cache 资源模型"
category: "学习资源"
tags: ["LLM", "推理", "KV Cache", "GPU"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: llm-prefill-decode-kv-cache
---

# 大模型推理：Prefill、Decode 与 KV Cache 资源模型

## 一、推理为何分成两个阶段

自回归模型先处理输入序列，再逐个生成后续 token。Prefill 可以并行处理已有输入位置，在 attention causal mask 约束下建立各层键和值；Decode 则在每个生成步利用此前缓存，计算新位置的表示与输出分布。两者不同于训练的反向传播。

![输入批处理、逐步解码和KV缓存的关系](assets/llm-prefill-decode-kv-cache.svg)

## 二、缓存资源模型

对常见 decoder-only Transformer，忽略分配器和额外状态，一个序列 KV 缓存可近似为：

```text
bytes = 2 * layers * kv_heads * head_dim * cached_tokens * bytes_per_value
```

系数 2 分别对应 Key 和 Value。采用 grouped-query attention 时应取 KV head 数而非 query head 数。并发序列长度不同时要逐条求和。缓存量与模型权重量是不同预算；不同实现的分页、量化、offload 与滑动窗口会改变实际占用。

## 三、计算示例

```python
def kv_mib(layers, kv_heads, head_dim, tokens, element_bytes):
    return 2 * layers * kv_heads * head_dim * tokens * element_bytes / 2**20

assert kv_mib(32, 8, 128, 2048, 2) == 256
```

这是抽象模型单序列的理论估算，不代表某一模型的实测结果。实际推理还需要权重、激活、临时工作区、驱动和框架内存。

## 四、工程度量与边界

TTFT（首 token 时延）包含排队、输入处理和第一次生成；输出 token 间时延反映后续生成与调度。测试应固定模型版本、量化方式、输入/输出长度、并发数和设备，分开报告吞吐、时延分位数和峰值内存。Prefill 和 Decode 的瓶颈取决于模型、批量、硬件及实现，不能将一个恒定比例外推为所有模型的资源特征。

## 参考资料

- [Hugging Face caching explanation](https://huggingface.co/docs/transformers/main/cache_explanation)
- [Transformers cache strategies](https://huggingface.co/docs/transformers/kv_cache)
