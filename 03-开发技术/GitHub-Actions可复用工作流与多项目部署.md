---
title: "GitHub Actions 可复用工作流：多项目共享流程而非共享权限"
category: "开发技术"
tags: ["GitHub Actions", "CI/CD", "Workflow", "DevOps"]
date: 2026-12-28
updated: 2026-12-28
status: published
publish: true
topic_id: github-actions-reusable-workflow
---

# GitHub Actions 可复用工作流：多项目共享流程而非共享权限

## 一、工作流复用解决什么问题

多个仓库可以共享测试、构建、产物规范和部署检查，从而减少重复 YAML。GitHub Actions 的 reusable workflow 以 workflow_call 为入口，由调用方 job 使用 uses 引用。它不是把所有项目移到一个拥有无限权限的 runner 或部署账号。

![多个项目复用受版本控制的工作流，各自保有权限](assets/github-actions-reusable-workflow.svg)

## 二、输入、输出与权限契约

可复用工作流声明显式 inputs、secrets 和 outputs；调用者以明确的版本引用工作流。不要默认使用 secrets: inherit 扩大传递范围。权限应为需要的最小权限，生产部署与普通 CI 分开，未受信任 PR 不直接获得部署凭据。

## 三、仅测试用途的示例

```yaml
name: Reusable tests
on:
  workflow_call:
    inputs:
      python-version:
        required: true
        type: string
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ inputs.python-version }}
      - run: python -m unittest discover -s tests
```

调用方在 job 使用 owner/repo/.github/workflows/test.yml@已审版本，传入 with 参数。真实生产需使用完整审核提交 SHA 固定第三方 action，并遵循 GitHub 权限规则与组织设置。这里的工作流不访问生产环境。

## 四、验证和边界

验证不同项目的参数、测试失败时下游不执行、调用版本可追溯，以及一项目失败不可影响其他项目。部署流程应另设受保护环境、独立身份、产物校验和回滚。本文 YAML 是说明性示例，未在真实仓库执行，不包含私有运维配置。

## 参考资料

- [GitHub reuse workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)
- [GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
