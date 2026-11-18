# Workflow 多 Agent 并行模式

本文档定义何时使用 Workflow、如何设计脚本、以及从本次测试中学到的优化规则。

## 何时触发 Workflow

**触发条件**（满足任一即可）：
1. 用户明确说"用 workflow"、"多 agent 并行"、"加速处理"
2. 剧本超过 30 个镜头（完整流程自动评估）
3. 用户说"缩短时间"且任务可并行

**不触发的情况**：
- 剧本少于 20 个镜头（单 Agent 足够高效）
- 单点任务（表演会诊、摄影会诊等，不需要并行）
- 用户明确说"不要 workflow"

## Workflow 设计原则

### 从本次测试学到的教训

**❌ 失败原因**（第一次尝试）：
- Schema 太复杂：要求单个 agent 同时完成表演+布光+音频的完整输出
- 单个 agent 负载太重：每个 agent 处理 5-10 个镜头
- 超时：4/7 个 agent 超时（180秒无进度）
- StructuredOutput 失败：部分 agent 没有正确调用工具

**✓ 成功模式**（方案C：混合模式）：
- **第一轮**：单 Agent 快速写完所有节拍的骨架（只包含剧情动作、台词、时长、起止状态）
- **第二轮**：Workflow 并行丰富专业细节（每个 agent 只处理 2-3 个镜头，只补充表演/布光/音频）

### 优化规则

#### 1. 控制单个 Agent 负载

```text
推荐配置：
- 每个 agent 处理 2-3 个镜头（不超过 5 个）
- 每个 agent 只做一件事（骨架 OR 专业丰富，不同时做）
- Schema 字段控制在 10 个以内
```

#### 2. 分阶段执行

```text
阶段1：骨架生成（单 Agent 或 Workflow）
  输出：镜头ID、时长、剧情动作、台词、起止状态
  不输出：表演细节、布光、音频（标为 "待补充"）

阶段2：专业丰富（Workflow 并行）
  输入：完整骨架
  输出：每个镜头的表演、布光、音频三个维度
  Schema：简化为只包含这三个维度
```

#### 3. Schema 设计

**简化 Schema 示例**（用于第二轮专业丰富）：

```javascript
const professionalEnrichmentSchema = {
  type: 'object',
  properties: {
    shotId: { type: 'string' },
    performance: {
      type: 'object',
      properties: {
        characters: {
          type: 'array',
          items: {
            type: 'object',
            properties: {
              name: { type: 'string' },
              subtext: { type: 'string' },
              goal: { type: 'string' },
              method: { type: 'string' }
            },
            required: ['name', 'subtext', 'goal', 'method']
          }
        },
        microExpressions: { type: 'string' }
      },
      required: ['characters', 'microExpressions']
    },
    lighting: {
      type: 'string', // 简化为单个字符串，包含【光源】到【动态变化】
      description: '【光源】→【主光】→【辅光】→【背景】→【色温】→【光比】→【动态变化】'
    },
    audio: {
      type: 'string', // 简化为单个字符串，包含环境声、音效、台词表达
      description: '【环境声】【音效】【台词表达】（如有）【配乐】'
    }
  },
  required: ['shotId', 'performance', 'lighting', 'audio']
}
```

**为什么简化**：
- 嵌套太深的 Schema 让 agent 处理时间过长
- 单个字符串字段允许 agent 用自然语言输出，更快
- 只要求关键维度，减少验证复杂度

#### 4. 超时控制

```javascript
// 在 agent() 调用中增加 timeout 配置
await agent(prompt, {
  label: beat.title,
  phase: '并行生成',
  schema: simplifiedSchema,
  effort: 'low', // 从 'medium' 降为 'low'
  timeout: 300000 // 从 180秒 提高到 300秒
})
```

#### 5. 失败处理

```javascript
// 过滤失败的 agent
const validResults = beatResults.filter(Boolean)

if (validResults.length < expectedCount) {
  log(`警告：只有 ${validResults.length}/${expectedCount} 个任务成功`)
  
  // 识别失败的任务
  const failedBeats = beats.filter((beat, i) => !beatResults[i])
  
  // 重跑失败的任务（单 Agent 模式，作为兜底）
  for (const beat of failedBeats) {
    log(`重跑失败任务：${beat.title}`)
    const result = await agent(beat.prompt, { effort: 'low' })
    validResults.push(result)
  }
}
```

---

## 推荐的 Workflow 脚本结构

### 模式A：按节拍并行（适合完整流程）

```javascript
export const meta = {
  name: 'storyboard-by-beats',
  description: '按节拍并行生成分镜骨架',
  phases: [
    { title: '并行生成骨架', detail: 'N个agent分别处理N个节拍' },
    { title: '质量检查', detail: '验证骨架完整性' }
  ]
}

// 第一轮：并行生成骨架
const beatResults = await parallel(
  beats.map(beat => async () => {
    return await agent(骨架生成 prompt, {
      schema: skeletonSchema, // 只要求剧情、台词、时长
      effort: 'low'
    })
  })
)

// 第二轮：并行丰富专业细节（每个 agent 处理 2-3 个镜头）
const enrichedResults = await parallel(
  shots.chunk(3).map(shotGroup => async () => {
    return await agent(专业丰富 prompt, {
      schema: professionalEnrichmentSchema, // 只要求表演、布光、音频
      effort: 'low'
    })
  })
)
```

### 模式B：按专业并行（适合已有骨架）

```javascript
export const meta = {
  name: 'storyboard-by-discipline',
  description: '按专业并行强化分镜',
  phases: [
    { title: '并行专业强化', detail: '表演、布光、音频分别处理' }
  ]
}

const [performanceResult, lightingResult, audioResult] = await parallel([
  async () => agent('强化所有镜头的表演任务', { effort: 'medium' }),
  async () => agent('为所有镜头添加逐镜布光', { effort: 'medium' }),
  async () => agent('为所有镜头补充音频设计', { effort: 'medium' })
])
```

---

## 质量检查清单

Workflow 完成后，必须执行以下检查：

```javascript
const checks = {
  // 基础完整性
  shotCount: allShots.length >= expectedMin && allShots.length <= expectedMax,
  allHavePlot: allShots.every(s => s.plotAction && s.plotAction.length > 0),
  allHaveDuration: allShots.every(s => s.duration),
  allHaveStates: allShots.every(s => s.startState && s.endState),
  
  // 专业完整性（第二轮后检查）
  allHavePerformance: allShots.every(s => s.performance && s.performance.characters),
  allHaveLighting: allShots.every(s => s.lighting && s.lighting.includes('【光源】')),
  allHaveAudio: allShots.every(s => s.audio && s.audio.includes('【环境声】')),
  allHaveMicroExpressions: allShots.every(s => 
    s.performance && 
    s.performance.microExpressions && 
    s.performance.microExpressions.length > 20 // 至少20字，确保是细节而非情绪词
  )
}
```

---

## 与 N06 格式标准的关系

Workflow 生成的内容必须符合 `references/18-n06-output-format-standard.md` 的格式要求：

- **表演任务**：五要素结构（潜台词/动机/目标/阻碍/表演方式）
- **微表情**：可拍细节，不是情绪词
- **布光**：逐镜结构化（【光源】→【动态变化】）
- **音频**：每镜完整（环境声+音效+台词表达）

在 Workflow 的 prompt 中，必须引用格式标准：

```javascript
const prompt = `
你是导演分镜脚本编写专家。

**格式标准**见：references/18-n06-output-format-standard.md
**参考示例**见：节拍1_完成示例.md

请严格按照格式标准输出。
`
```

---

## 成本估算

**单 Agent 模式**（53个镜头，逐个写）：
- 预计时间：30-40 分钟
- Token 消耗：约 200K tokens
- 优点：质量稳定，可逐步审阅
- 缺点：耗时长

**Workflow 模式**（混合模式）：
- 第一轮骨架：5-10 分钟（单 Agent）
- 第二轮专业丰富：5-10 分钟（10-15 个并行 agent，每个处理 3-5 个镜头）
- 总时间：10-20 分钟
- Token 消耗：约 300-500K tokens（并行开销）
- 优点：快速
- 缺点：Token 消耗更高，可能有部分 agent 失败需要重跑

**推荐使用场景**：
- 急需快速出 Prompt：用 Workflow
- 质量优先、不赶时间：用单 Agent
- 超过 50 个镜头：必须用 Workflow（单 Agent 会超过合理时间）

---

## 调用示例

在完整流程中，到达 N06 阶段时：

```python
# 检查是否应该使用 Workflow
if len(shots) > 30 or user_requested_workflow:
    log("镜头数量较多，启动 Workflow 并行模式")
    
    # 第一轮：骨架（可选单 Agent 或 Workflow）
    if len(shots) > 50:
        # 超过50个，骨架也用 Workflow
        skeleton_workflow = Workflow(scriptPath='workflow_skeleton.js')
    else:
        # 50个以内，单 Agent 写骨架更稳定
        skeleton = generate_skeleton_single_agent()
    
    # 第二轮：专业丰富（Workflow）
    enrichment_workflow = Workflow(scriptPath='workflow_enrichment.js')
else:
    log("镜头数量适中，使用单 Agent 模式")
    full_storyboard = generate_full_storyboard_single_agent()
```

---

## 下次优化方向

1. **自动负载均衡**：根据镜头复杂度动态分配（对话多的镜头单独处理）
2. **增量重试**：失败的 agent 自动用单 Agent 重跑，无需人工干预
3. **渐进式输出**：第一轮只要剧情+台词，第二轮只要表演，第三轮只要布光+音频
4. **缓存机制**：已完成的节拍缓存，修改时只重跑受影响的部分

---

**本文档记录了从实际测试中学到的 Workflow 使用经验，确保下次使用时不再犯同样的错误。**
