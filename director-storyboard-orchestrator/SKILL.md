---
name: director-storyboard-orchestrator
description: 将剧本与资产包制作成导演分镜脚本，对话式审阅修订后编译整集 Seedance/即梦 Prompt；也可直接接收剧本片段或已有分镜，单独进行表演（含台词表达、情绪、微表情）、摄影或灯光会诊与强化。一集一份分镜 JSON 原地更新，全程对话式审阅，不导出 Excel/HTML；单点任务不自动生成 Prompt，不直接生图或生视频。用户要从剧本制作完整导演分镜（表演/摄影/灯光/调度/连续性一次写满）、对话式审阅修订分镜，或对已有分镜做单点表演/摄影/灯光会诊与强化时使用；用户提到"导演分镜"、"分镜脚本"、"分镜审阅"、"表演会诊"、"摄影会诊"、"灯光会诊"、"单点强化"、"微表情"、"出Prompt"、"导演分镜脚本编排器"时激活。不用于：只生成连续性表格（→ ai-continuity-sheet）、只出即梦旧版 Prompt（→ jimeng-storyboard-v3）、整集分镜流水线（→ episode-storyboard-pipeline）、六角色导演组协作（→ leos-six-department-directing-team-skill-v1）、单独生图或生视频。
---

# 导演分镜脚本编排器

这是一个独立的导演分镜编排与专业强化 Skill。它不依赖其他 Skill 的文件、路径或输出格式。所有输入锁定、表演、调度、摄影、灯光、台词、时长、连续性、Prompt 编译、JSON 和审查规则都以本目录的 references 为准。

## 核心目标

```text
剧本 + 资产包 → 导演分镜脚本（一次写满） → 对话审阅修订 → 整集 Seedance/即梦视频 Prompt
```

一集只有一份分镜 JSON，原地更新。**没有 V0—V3 版本，不存多版本快照，不按阶段导出文件。**

## 调用模式与任务边界

先根据本轮用户目标选择模式，不因为读到了本 Skill 就默认启动完整流程。

| 模式 | 触发目标 | 执行范围 |
|---|---|---|
| 完整流程 | 从剧本制作导演分镜脚本，或修订已有分镜 JSON 并出 Prompt | 下方 N01—N12 |
| Workflow 并行模式 | 用户说”用 workflow”、”多 agent 并行”、”加速处理”，或镜头数 > 30 | 见 `references/19-workflow-mode.md` |
| 单点会诊 | 只分析、检查或提出某个专业的建议 | 只给指定专业建议，原输入逐字保留 |
| 单点强化 | 直接丰富指定专业；支持表演、摄影、灯光或用户指定组合 | 只处理授权范围，不强制拆镜、资产绑定或 Prompt |

**Workflow 并行模式触发条件**（满足任一即可）：
- 用户明确说”用 workflow”、”多 agent 并行”、”加速处理”、”缩短时间”
- 完整流程镜头数超过 30 个（建议触发）
- 用户明确说”不要 workflow”时不触发

**Workflow 执行规则**（必读 `references/19-workflow-mode.md`）：
- 采用混合模式：单 Agent 写骨架，Workflow 并行补专业细节
- 每个 agent 只处理 2-3 个镜头，不超过 5 个
- Schema 控制在 10 个字段以内，不嵌套复杂结构
- 有 agent 失败时，自动用单 Agent 重跑失败部分

单点任务必读 `references/09-single-point-modes.md`，再按范围读取表演或摄影灯光对应章节。用户说”只做摄影”时，不附赠灯光、台词或表演改写；只允许简短指出跨专业接口问题。给已有分镜做综合丰富也可走单点组合，不因缺少本 Skill 的分镜 JSON 而拒绝。

完整流程中的专业丰富仍必须承接人工输入与锁定，不能通过选择单点模式绕过已存在的人工决定。单点结果只有在用户要求时才并回整集分镜。

## 专业转译方法的使用边界

因果诊断、目的性表演、动作状态链和可见摄影描述是按需使用的方法，不是新增阶段或统一风格。它们服从本轮授权、源稿事实与人工决定；不新增人工主表列，不要求安装其他 Skill。结构问题先作为建议，动作细化不能改胜负或状态结果，摄影风格只能在项目允许的范围内选择。规则细节分别放在下方对应 references，不默认加载全部方法库。

## 完整流程工作流（带状态机和前置条件）

```text
N01 输入整理与事实锁定
    - 用一个问题一次问齐画幅/风格/资产（模型锁死 Seedance 2.5 不问）
    - 有资产图先读图
    - 完成后执行：python3 scripts/storyboard.py complete-phase 分镜.json N01

N02 场次目标、主情绪和导演意图
    【前置条件】✓ N01 已完成
    - 完成后执行：python3 scripts/storyboard.py complete-phase 分镜.json N02

N03 内部基础表演转译（不单独输出）
    【前置条件】✓ N02 已完成

N04 人物调度、空间轴线和观察落点（有场景图以图定方位）
    【前置条件】✓ N03 已完成

N05 拆镜、机位构图、时长与切点 inCut（按 `references/15-shot-splitting.md` 的 7 步执行）
    【前置条件】✓ N04 已完成

    ⚠️ 强制检查点 1：N05 时长回路（禁止跳过）
       - 逐镜计算台词实际时长（按 TIM-02/03/04 估算）
       - 确认所有镜头的"台词估算时长 ≤ 镜头分配时长 + 1秒容差"
       - 时长不够必须回到 N03-N05 重拆，不得删减台词
       - 详见 `references/15-shot-splitting.md` 第 5 步
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N05-timing-loop passed

    ⚠️ 强制检查点 2：N05.5 拆镜复查（禁止跳过）
       - 逐镜过 SPL-U01~U05（少拆检查：信息阶段、受话人任务、动作转折、反应可见性、表达竞争）
       - 所有长台词（>15字）过 SPL-D04~D06（语义单元边界、问句+决定、话题转向）
       - 不通过必须回到 N03-N05 重拆，直到通过为止
       - 详见 `references/15-shot-splitting.md` 第 6 步
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N05.5-shot-review passed

    完成 N05 后执行：python3 scripts/storyboard.py complete-phase 分镜.json N05

N06 一次性写出完整分镜（结构 + 专业丰富一次到齐）
    【前置条件】
    - ✓ N05 已完成
    - ✓ N05 时长回路已通过
    - ✓ N05.5 拆镜复查已通过
    
    ⚠️ 强制检查点 3：N06 输出格式规范性（禁止跳过）
       - 按 `references/18-n06-output-format-standard.md` 输出
       - 表演任务五要素（潜台词/动机/目标/阻碍/表演方式）
       - 微表情写成可拍细节，不是情绪词
       - 布光逐镜结构化（【光源】→【动态变化】）
       - 音频完整（不能只写"无音频生成"）
       - 时序动作镜头 > 5秒时分段
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N06-format passed
    
    【镜头数 > 30 时启用 Workflow 并行模式】
    - 详见 `references/19-workflow-mode.md`
    - 采用混合模式：单 Agent 写骨架，Workflow 并行补专业细节
    - 每个 agent 只处理 2-3 个镜头，Schema 控制在 10 字段以内
    
    内部落 JSON，对话里给人工交付 Markdown 版分镜脚本供审阅
    完成后执行：python3 scripts/storyboard.py complete-phase 分镜.json N06

N07 人工审阅与修订（对话式）
    【前置条件】✓ N06 已完成

N08 局部再丰富：只处理被修订或受牵连的镜头，原地改 JSON，追加 changelog
    【前置条件】✓ N07 已完成
    完成后执行：python3 scripts/storyboard.py complete-phase 分镜.json N08

N09 七类质量门审查
    【前置条件】✓ N08 已完成
    
    必须按顺序执行以下七类质量门，每类通过后记录检查点：
    
    1. 质量门1：内容保真
       - 执行检查清单 QG-C01~C05
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N09-QG1-content passed
    
    2. 质量门2：镜头拆分合理性
       - 执行检查清单 QG-S01~S04
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N09-QG2-splitting passed
    
    3. 质量门3：表演
       - 执行检查清单 QG-P01~P06
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N09-QG3-performance passed
    
    4. 质量门4：摄影
       - 执行检查清单 QG-M01~M06
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N09-QG4-camera passed
    
    5. 质量门5：灯光
       - 执行检查清单 QG-L01~L06
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N09-QG5-lighting passed
    
    6. 质量门6：连续性
       - 执行检查清单 QG-N01~N07
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N09-QG6-continuity passed
    
    7. 质量门7：专业字段完整性
       - 执行检查清单 QG-F01~F05
       - 通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N09-QG7-completeness passed
    
    完成 N09 后执行：python3 scripts/storyboard.py complete-phase 分镜.json N09

N10 模型执行审查与生成段聚合校验
    【前置条件】
    - ✓ N09 已完成
    - ✓ N09 七类质量门全部通过
    
    执行：python3 scripts/storyboard.py aggregate 分镜.json --write
    通过后执行：python3 scripts/storyboard.py record-checkpoint 分镜.json N10-aggregate passed
    完成后执行：python3 scripts/storyboard.py complete-phase 分镜.json N10

N11 编译各段 Prompt
    【前置条件】
    - ✓ N10 已完成
    - ✓ N10 聚合校验已通过
    
    执行：python3 scripts/storyboard.py compile-ready 分镜.json
    通过后编写各段 Prompt
    完成后执行：python3 scripts/storyboard.py complete-phase 分镜.json N11

N12 拼出整集 Prompt 交付
    【前置条件】✓ N11 已完成
    
    执行：python3 scripts/storyboard.py assemble 分镜.json 整集Prompt.md
```

**工作流状态管理**：
- 每次对话开始时先执行：`python3 scripts/storyboard.py workflow-status 分镜.json`
- 查看当前阶段、已完成检查点、待完成检查点
- 检查是否可以进入某个阶段：`python3 scripts/storyboard.py check-phase 分镜.json N06`
- 系统会自动拦截前置条件未满足的阶段

**强制检查点不能跳过**。时长回路确保台词能装进镜头；拆镜复查确保所有镜头通过 SPL-U01~U05 和 SPL-D04~D06；N09 七类质量门确保七个专业维度全部达标。

N01—N05 是工作顺序，但现在有状态机追踪。N03 的表演转译直接体现在 N06 的字段里。**第一次给人的就是写满了的稿子**，人的角色是审阅与推翻，不是填空。

**重要**："一次性写出完整分镜"指的是在通过两个强制检查点后，一次性补全所有专业字段，不是跳过验证直接输出成品。

**N06 输出规则**：JSON 是内部数据，不展示给人工。给人工看的是 Markdown 格式的分镜脚本，按镜头顺序，每个镜头包含：镜头ID、场次、时长、剧情动作/观察重点、表演（含微表情）、调度、机位构图、对白/声音、灯光、起始状态、结束状态。

锁定项 `locks` 共四项（model、aspectRatio、style、assets），在 N01 合并成一个问题一次问齐并写入 JSON。model 锁死为 `Seedance 2.5`（不问）；style 三选一：海外真人剧 / 国内真人剧 / 国内动漫剧，涵盖原视觉基调、灯光效果与音频能力。接续已有分镜时先读 `locks`，已确认的不再问。详见 `references/01-input-and-locks.md`。

## 交付规则

**最终交付物只有一个：整集 Prompt**（Markdown，由 `storyboard.py assemble` 生成）。审阅阶段给人工看的是 Markdown 版分镜脚本，不是 JSON。

```text
交付：整集Prompt_第N集.md
审阅用：分镜脚本_第N集.md（N06 输出，供人工审阅与修订）
内部：分镜_第N集.json（一份，原地更新，不展示给人工）
```

项目目录里不建 V0/V1/V2/V3 文件夹，不保留中间快照。审阅修订全程走对话，不导出 Excel/HTML。

### 审阅与修订

默认走对话：

```text
用户：镜头 ID + 问题 + 方向
系统：按表演/摄影/调度方法处理 → 波及检查 → 说明改了什么、为什么、影响谁
```

改动直接写进 JSON，字段来源标 `human`（人工决定）或 `specialist`（专业补足），追加一行 changelog。改过的镜头所在生成段重聚合、重写该段 Prompt，其他段不动。

### 主表列

```text
镜头ID｜场次 / 段落｜时长｜剧情动作 / 观察重点｜表演｜调度｜机位构图｜对白 / 声音｜灯光｜起始状态｜结束状态｜人工标记｜备注
```

人工主要修改：表演、调度、机位构图、对白/声音、灯光。复杂的观察落点、串并行时长、素材职责和模型字段放在 JSON，不塞进主表。微表情写在「表演」列内，不单独开列。

## 人工修改承接

- 人工导演执行字段默认保护已确定的意图（`lock: intent`），不冻结整格文字；授权专业的补足直接合并到对应字段。只有明确要求逐字保留时才 `lock: exact`；原台词与事实保护不放宽。详见 `references/01-input-and-locks.md`。
- 通用承接原则：人工只写某一维度，是确定该维度，不是交付完整方案。任意景别、机位、运镜、表演、调度和灯光决定都先提取已确定内容，再识别必要缺口，在授权范围内直接补足本字段；不得写成遇到某个关键词才丰富的特例。多项决定须全部保留，已有完整方案不机械扩写。
- 人工没有改的字段允许专业补充。
- 人工写“待定”的字段标 pending，不被当作结论。
- 人工删除的镜头标 `deleted: true` 保留，不自动恢复。
- 无冲突的专业补足直接进入对应执行字段；改变人工决定、违背事实或触及逐字锁时，保留原方案并标 conflict 待裁决，不能把未采用替代方案塞进执行稿。
- 不向人工展示独立差异表；对话里说明改了什么即可。

## 不可静默改写的事实

任何阶段都不得因构图、节奏、模型习惯或专业美化而改变：

- 原文剧情结果、信息顺序、原文台词、OS、旁白和声音类别；
- 角色身份、角色状态、人物数量和资产身份；
- 道具归属、数量、损坏状态和尺度关系；
- 已确认的空间事实（含资产图提供的方位）、门窗状态、轴线和光源事实；
- 用户已确定的人工导演意图，以及明确要求逐字保留的执行文字。

改变源稿事实须作为新的用户修改目标并重新确认；改变人工导演决定须有用户新的明确指令，不能当作专业自动补足。意图内的执行细节丰富不属于改变决定。

## 按需读取本 Skill references

- `references/01-input-and-locks.md`：输入门槛、剧本锁、资产锁、资产图作为空间依据、模型与视觉锁（一次问齐）。
- `references/02-director-intent.md`：冲突裁决优先级（PRI-01~08）、导演意图、因果与信息反馈诊断、观众理解变化、区块和不可改项。
- `references/03-performance-blocking.md`：表演变化链（PER-03B）、整场表演上下文、人物目的与倾听任务、调度、空间轴线和观察落点。
- `references/04-camera-core.md`：机位路径、景别、焦距、焦点、竖屏构图和模型可读光学表达。
- `references/04-camera-movement.md`：运镜家族分类、运动删除测试、跨切点延续、相邻镜头衔接规则。
- `references/04-dialogue-expression.md`：对白入口分配（DIA-04B/C/D）、长台词切镜（DIA-06系列）、台词表达设计（发声入口、重音停顿、语速音色、句尾处理）；单点表演任务读取。
- `references/04-lighting-design.md`：灯光设计链、主体受光、背景秩序、材质响应、色温色调、特殊用光效果。
- `references/05-timing-continuity.md`：切点属性判定（inCut、viewMode、人物进出场）、时长估算（含对白语速 TIM-02~04）、状态交接。
- `references/06-prompt-compiler.md`：生成段聚合、段 Prompt 结构、对话式修订和模型执行边界。
- `references/07-sound-design.md`：对白人声处理、音效、环境声、配乐与声桥；完整流程在 N06 按需读取，单点表演只补充台词表达。
- `references/08-review-and-rollback.md`：N09 七类质量门（内容保真、镜头拆分合理性、表演、摄影、灯光、连续性、专业字段完整性）、执行规则、冲突和最小返工。
- `references/09-single-point-modes.md`：单点会诊、指定范围强化、直接输入与局部验收。
- `references/10-action-choreography.md`：仅在涉及推拉、闪避、接触、夺物或武打等连续身体互动时读取。
- `references/11-runtime-contracts.md`：分镜 JSON 格式（含 workflowState）、脚本命令（含工作流状态管理命令）、编译前闸门和单点契约。
- `references/12-style-presets.md`：style 锁三档（海外真人剧 / 国内真人剧 / 国内动漫剧）的风格声明、视觉基调、灯光纪律与音频取向；选定 style 后在 N06 展开为整片基线。
- `references/13-seedance-model-profile.md`：Seedance 2.5 模型档案（时长、画幅、素材上限与引用语法、音频能力、时间控制写法、已知限制）；所有"按已锁定模型档案"条款以此为准，按需读取。
- `references/14-continuity-state.md`：连续性状态卡系统（CON-01/01A/01B）、空间与人物、数量与尺度锚点、轴线与机位、场景切换和插入镜头。
- `references/15-shot-splitting.md`：N05 拆镜：原文标记与节拍、强制切镜、拆分候选、长台词切镜、时长回路、拆完复查（少拆/多拆/跳切）、breakable 与人工拆镜分配。
- `references/16-quality-gate-checklist.md`：N09 质量门执行清单，包含每类质量门的编号化检查项（QG-C/S/P/M/L/N/F 系列）、通过/不通过标准、强制回退路径。
- `references/17-workflow-state-guide.md`：工作流状态机使用指南，包含标准操作流程、完整流程示例、对话中的自动提醒、常见问题。
- `references/18-n06-output-format-standard.md`：N06 阶段标准输出格式（强制检查点3）；定义表演任务五要素结构、微表情基准、逐镜布光结构化格式、音频完整性要求、时序动作分段标准；包含合格/不合格示例对比、格式验证清单、与 N09 质量门的关系。
- `references/19-workflow-mode.md`：Workflow 多 Agent 并行模式；定义触发条件（镜头数 > 30 或用户明确要求）、混合模式（单 Agent 写骨架 + Workflow 并行补专业细节）、Schema 设计规则（每 agent 处理 2-3 个镜头，10 字段以内）、失败处理（自动重跑）、成本估算与使用场景；基于实际测试经验总结。

## 完整流程完成条件

只有在以下条件全部满足后才可交付整集 Prompt：

1. 原文、资产、画幅、风格和时长约束可追溯（`locks` 四项 confirmed，model 恒为 Seedance 2.5）。
2. 人工决定与明确逐字要求没有被静默覆盖。
3. 专业补足已进入对应主字段；备注不代替主字段完成度。
4. 每镜起止状态可以交接；**段边界首镜的起始状态能承接上一段末镜的结束状态**。
5. 原文台词、人物身份、资产状态、剧情结果和信息权限通过检查。
6. 未知模型能力不伪造为硬控制。
7. 生成段聚合通过：每段 4–30 秒、段内 ≤8 窗、单窗 ≥1.5 秒。
8. **所有镜头通过 N05.5 拆镜复查（SPL-U01~U05 和 SPL-D04~D06）**。
9. **通过 N09 的七类质量门**（内容保真、镜头拆分合理性、表演、摄影、灯光、连续性、专业字段完整性），每类质量门都有明确的"通过"结论。
10. 每段的表演任务包含潜台词、动机、目标、阻碍、表演方式，且微表情写成可拍的可见细节。

**N09 质量门执行规则**：
- 在 N07-N08 人工审阅修订完成后执行
- 按顺序执行七类质量门，每类必须输出明确的"通过/不通过"结论
- 任一类质量门不通过，必须按 `16-quality-gate-checklist.md` 的回退路径修正后重新检查
- 在对话里输出每类质量门的复核结论与发现的问题
- 七类质量门全部通过后，才可进入 N10 模型执行审查
- 详细检查清单见 `references/16-quality-gate-checklist.md`

**第8、9条是强制条件**，确保规则在执行中（N05.5 拆镜复查）和完成前（N09 质量门）都被严格执行。

## 校验与导出入口

全程（含单点）只用 Python 标准库，不建虚拟环境、不装依赖：

```sh
# 基础命令
python3 scripts/storyboard.py check         分镜.json
python3 scripts/storyboard.py aggregate     分镜.json --write
python3 scripts/storyboard.py compile-ready 分镜.json
python3 scripts/storyboard.py assemble      分镜.json 整集Prompt.md

# 工作流状态管理命令
python3 scripts/storyboard.py workflow-status      分镜.json
python3 scripts/storyboard.py check-phase          分镜.json N06
python3 scripts/storyboard.py complete-phase       分镜.json N05
python3 scripts/storyboard.py record-checkpoint    分镜.json N05-timing-loop passed
```

**每次对话开始时必须先执行 `workflow-status`**，查看当前阶段和待完成检查点，确保不跳过强制检查点。

**`compile-ready` 是编译前唯一闸门**：结构、待定/冲突、锁定项、按当前镜头重聚合比对、段长与窗口、三类状态交接、每段 Prompt 非空，任一不过即停。用户说”出 Prompt”就是授权，不另写授权文件。脚本通过只代表可机械验证的部分没问题，不代表专业语义审核通过。

旧的 V0—V3 多版本 JSON 用 `storyboard.py migrate` 转成单文件。命令与 JSON 格式见 `references/11-runtime-contracts.md`。

单点使用 `schemas/single_point.schema.json` 与 `scripts/validate_single_point.py` 校验；检查所有只读字段/元数据不变，并显示待定与冲突。单点结果走对话交付，不导出表格。
