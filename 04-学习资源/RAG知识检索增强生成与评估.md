---
title: "RAG：从文档检索到可追溯回答的完整流程"
category: "学习资源"
tags: ["RAG", "Embedding", "知识库", "评估"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: rag-retrieval-generation-evaluation
---

# RAG：从文档检索到可追溯回答的完整流程

## 一、RAG 解决什么问题

检索增强生成（Retrieval-Augmented Generation）在回答时引入相关外部资料，减少模型仅依赖参数记忆的局限。原始文档、索引和生成模型是不同层；更新索引并不等于更新模型权重。

![离线构建索引及在线检索生成流程](assets/rag-retrieval-generation-evaluation.svg)

## 二、离线索引与在线检索

离线：解析文件、按语义与长度切分、记录来源/版本/权限、计算 embedding、构建索引。在线：解析问题、检索授权文档、排序、选取上下文、生成答案并附可追溯出处。向量相似度只近似语义相关，不保证事实正确，必要时结合关键词匹配或重排序。

## 三、一个可理解的检索示例

```python
from math import sqrt

def cosine(a, b):
    if len(a) != len(b):
        raise ValueError("dimension mismatch")
    na = sqrt(sum(x*x for x in a))
    nb = sqrt(sum(x*x for x in b))
    if na == 0 or nb == 0:
        raise ValueError("zero vector")
    return sum(x*y for x,y in zip(a,b)) / (na*nb)

assert cosine([1, 0], [1, 0]) == 1
assert cosine([1, 0], [0, 1]) == 0
```

这只是向量相似度公式演示，并非完整 embedding 模型或 RAG 服务。生产索引应保存稳定文档 ID、版本与片段位置，按访问权限限制检索。

## 四、评估与风险

区分检索质量（Recall@k、MRR 等，以标注相关文档为基础）和回答质量（依据是否支持答案、是否遗漏、无答案时是否承认不确定）。用固定测试集评估 chunk 大小、Top-k 和上下文预算。外部文档可能包含恶意指令或过期资料，应将其视作证据而非执行命令；没有来源支持的结论不要硬生成。

## 参考资料

- [Original RAG paper](https://arxiv.org/abs/2005.11401)
- [Sentence Transformers semantic search](https://www.sbert.net/examples/sentence_transformer/applications/semantic-search/README.html)
