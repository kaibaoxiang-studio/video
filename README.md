# video · 导演分镜

当前收录[导演分镜脚本编排器](director-storyboard-orchestrator/README.md)，同步快照日期 **2026-11-18**，完整35个Skill、参考、Schema与脚本文件。本机Skill入口未单列version字段；仓库最新维护提交标记为v3.1，本次按日期快照打包。

## 能做什么

- 完整流程：剧本与资产包→导演分镜JSON→对话审阅修订→整集Seedance／即梦Prompt。
- 单点会诊或强化：仅处理本次选中的表演、摄影、灯光等范围，保留原台词和未选内容。
- Workflow方式：按Skill规则处理工作流状态、阶段前置条件与检查点，支持相关分镜任务组织。

一集一份分镜JSON，原地维护；不直接生图或生视频。调用入口`$director-storyboard-orchestrator`，完整授权、保留项和具体阶段以[Skill正文](director-storyboard-orchestrator/SKILL.md)为准。

## 安装

将完整`director-storyboard-orchestrator`目录放入本机`~/.codex/skills/`；保留references、schemas和scripts，不只复制SKILL.md。[下载本次完整快照](https://github.com/kaibaoxiang-studio/video/releases/tag/director-storyboard-orchestrator-20261118)。

## 流程

```mermaid
flowchart LR
    A[剧本与资产资料] --> B[导演意图与镜头设计]
    B --> C[同一集分镜JSON]
    C --> D[对话审阅或限定范围强化]
    D --> C
    C --> E[检查编译条件]
    E --> F[整集视频Prompt]
```

## 本次核对范围

按本机完整文件同步，核对Skill元数据、引用、JSON、6个Python文件语法、工作流前置条件小样及ZIP逐文件内容。未调用付费模型或生成视频，不以机械检查证明导演质量或完整业务流程已通过。原有方法、阶段与检查规则原样保留。

与[剧本插件](https://github.com/kaibaoxiang-studio/script-plugins)、[资产插件](https://github.com/kaibaoxiang-studio/ZiChan)分别维护；不自动替其他板块批准设计。仓库现已公开，可直接查看和下载；编辑与上传仍需授权。
