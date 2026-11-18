# 工作流状态机使用指南

本文档说明如何使用工作流状态机确保每次对话都经过完整的审查流程。

## 核心机制

### 三层强制执行

1. **状态机（workflowState）**：JSON 中记录当前阶段和已完成检查点
2. **前置条件检查**：每个阶段进入前自动检查前置条件
3. **脚本命令验证**：通过 Python 脚本强制执行检查点

### 工作流阶段与检查点

**12 个阶段**：N01 → N02 → N03 → N04 → N05 → N06 → N07 → N08 → N09 → N10 → N11 → N12

**10 个强制检查点**：
- N05-timing-loop：时长回路
- N05.5-shot-review：拆镜复查
- N09-QG1-content ~ N09-QG7-completeness：七类质量门
- N10-aggregate：生成段聚合校验

## 标准操作流程

### 每次对话开始时

```bash
# 1. 读取 JSON 文件
python3 scripts/storyboard.py workflow-status 分镜_第1集.json
```

**系统会显示**：
- 当前阶段
- 已完成阶段
- 已完成检查点
- 当前阶段待完成检查点
- 是否可以进入下一阶段

**AI 必须根据此状态决定下一步操作**，不能跳过未完成的检查点。

### 完成阶段内的工作后

```bash
# 标记阶段完成
python3 scripts/storyboard.py complete-phase 分镜_第1集.json N01
```

### 通过检查点后

```bash
# 记录检查点通过
python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N05-timing-loop passed "所有镜头台词时长验证通过"

# 如果不通过
python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N05-timing-loop failed "S01-03 台词30字需10秒，但只分配8秒"
```

### 进入下一阶段前

```bash
# 检查前置条件
python3 scripts/storyboard.py check-phase 分镜_第1集.json N06
```

如果前置条件未满足，系统会列出缺失项，AI **必须回到对应阶段完成缺失项**。

## 完整流程示例

### N01 → N02

```bash
# 在 N01 阶段
用户：开始制作第1集的分镜

AI：
1. 先检查状态：python3 scripts/storyboard.py workflow-status 分镜_第1集.json
   （如果 JSON 不存在，初始化 workflowState）

2. 当前阶段：N01
   执行 N01 工作：整理输入、锁定画幅/风格/资产

3. 完成 N01 后：
   python3 scripts/storyboard.py complete-phase 分镜_第1集.json N01

4. 进入 N02：
   python3 scripts/storyboard.py update-phase 分镜_第1集.json N02
```

### N05 → N06（包含强制检查点）

```bash
# 在 N05 阶段
AI：
1. 检查状态：python3 scripts/storyboard.py workflow-status 分镜_第1集.json
   当前阶段：N05
   待完成检查点：N05-timing-loop、N05.5-shot-review

2. 执行 N05 拆镜工作

3. **执行 N05 时长回路检查**（强制）：
   - 逐镜计算台词实际时长
   - 确认台词时长 ≤ 镜头时长 + 1秒
   - 如果不通过，回到 N03-N05 重拆
   - 通过后记录：
     python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N05-timing-loop passed

4. **执行 N05.5 拆镜复查**（强制）：
   - 逐镜检查 SPL-U01~U05
   - 长台词检查 SPL-D04~D06
   - 如果不通过，回到 N03-N05 重拆
   - 通过后记录：
     python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N05.5-shot-review passed

5. 完成 N05：
   python3 scripts/storyboard.py complete-phase 分镜_第1集.json N05

6. 检查能否进入 N06：
   python3 scripts/storyboard.py check-phase 分镜_第1集.json N06
   
7. 如果前置条件满足，进入 N06：
   python3 scripts/storyboard.py update-phase 分镜_第1集.json N06
```

### N08 → N09（七类质量门）

```bash
# 在 N09 阶段
AI：
1. 检查状态：python3 scripts/storyboard.py workflow-status 分镜_第1集.json
   当前阶段：N09
   待完成检查点：N09-QG1-content ~ N09-QG7-completeness

2. **按顺序执行七类质量门**（禁止跳过）：

   质量门 1：内容保真
   - 执行检查清单 QG-C01~C05
   - 输出"通过"或"不通过"结论
   - 通过后：python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N09-QG1-content passed

   质量门 2：镜头拆分合理性
   - 执行检查清单 QG-S01~S04
   - 通过后：python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N09-QG2-splitting passed

   质量门 3：表演
   - 执行检查清单 QG-P01~P06
   - 通过后：python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N09-QG3-performance passed

   质量门 4：摄影
   - 执行检查清单 QG-M01~M06
   - 通过后：python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N09-QG4-camera passed

   质量门 5：灯光
   - 执行检查清单 QG-L01~L06
   - 通过后：python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N09-QG5-lighting passed

   质量门 6：连续性
   - 执行检查清单 QG-N01~N07
   - 通过后：python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N09-QG6-continuity passed

   质量门 7：专业字段完整性
   - 执行检查清单 QG-F01~F04
   - 通过后：python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N09-QG7-completeness passed

3. 完成 N09：
   python3 scripts/storyboard.py complete-phase 分镜_第1集.json N09

4. 检查能否进入 N10：
   python3 scripts/storyboard.py check-phase 分镜_第1集.json N10
```

## 对话中的自动提醒

### AI 每次响应前必须

1. **读取工作流状态**：
   ```bash
   python3 scripts/storyboard.py workflow-status 分镜.json
   ```

2. **根据状态决定操作**：
   - 如果有待完成检查点 → 执行检查点
   - 如果阶段已完成且前置条件满足 → 进入下一阶段
   - 如果前置条件未满足 → 提示缺失项，回到对应阶段

3. **完成工作后更新状态**：
   - 完成阶段 → `complete-phase`
   - 通过检查点 → `record-checkpoint <id> passed`
   - 检查点不通过 → `record-checkpoint <id> failed` + 说明原因

### 用户可以随时查询

```bash
# 查看当前状态
python3 scripts/storyboard.py workflow-status 分镜.json

# 查看能否进入某个阶段
python3 scripts/storyboard.py check-phase 分镜.json N09
```

## 状态机保证了什么

### 1. 不会跳过强制检查点

进入 N06 前必须通过：
- N05-timing-loop
- N05.5-shot-review

进入 N10 前必须通过：
- N09-QG1-content
- N09-QG2-splitting
- N09-QG3-performance
- N09-QG4-camera
- N09-QG5-lighting
- N09-QG6-continuity
- N09-QG7-completeness

### 2. 有迹可查

所有检查点结果记录在 `workflowState.checkpointResults` 中，包含：
- 状态（passed/failed）
- 时间戳
- 备注

### 3. 可以中断和恢复

工作流状态保存在 JSON 中，下次对话可以从上次中断的地方继续。

## 常见问题

### Q1：如果用户想跳过某个检查点怎么办？

A：系统会提示前置条件未满足，但可以通过以下方式：
1. 用户明确说明跳过理由
2. AI 记录为 `passed` 但在 notes 中注明"用户要求跳过"
3. 在后续审查中标记为高风险项

### Q2：如果检查点不通过但暂时无法修复怎么办？

A：记录为 `failed`，在 notes 中说明原因，标记为待修复项。不能进入下一阶段，但可以在当前阶段继续完善。

### Q3：如何重置工作流状态？

A：删除 JSON 中的 `workflowState` 字段，下次读取时会自动初始化为 N01。

### Q4：多人协作时如何同步状态？

A：`workflowState` 保存在 JSON 中，提交到版本控制系统即可同步。每次对话开始时读取最新状态。

## 与 SKILL.md 的对应关系

SKILL.md 定义了**规则和流程**：
- 什么是 N01~N12
- 每个阶段做什么
- 检查点的检查清单

workflow_state.py 和 storyboard.py 提供了**执行和验证**：
- 状态机追踪
- 前置条件检查
- 检查点记录

两者结合确保：
- AI 知道该做什么（SKILL.md）
- AI 不能跳过应该做的（状态机）
- 每次对话都从正确的位置继续（workflowState）

## 最佳实践

1. **每次对话开始时先 workflow-status**
2. **完成阶段后立即 complete-phase**
3. **通过检查点后立即 record-checkpoint**
4. **进入下一阶段前先 check-phase**
5. **在对话中明确告知用户当前状态和下一步**

示例对话：
```
用户：继续制作第1集的分镜

AI：
[执行] python3 scripts/storyboard.py workflow-status 分镜_第1集.json

当前状态：
- 当前阶段：N05
- 已完成阶段：N01, N02, N03, N04
- 待完成检查点：N05 时长回路、N05.5 拆镜复查

我们现在在 N05 拆镜阶段，需要完成两个强制检查点才能进入 N06。
我将先执行 N05 时长回路检查...

[逐镜计算时长...]

所有镜头台词时长验证通过。

[执行] python3 scripts/storyboard.py record-checkpoint 分镜_第1集.json N05-timing-loop passed

接下来执行 N05.5 拆镜复查...
```

这样每次对话都有明确的状态上下文，确保流程不会被跳过。
