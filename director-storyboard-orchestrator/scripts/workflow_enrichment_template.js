// 优化版 Workflow 脚本：第N集导演分镜专业丰富（第二轮）
// 基于第一次测试经验优化：每 agent 处理 3 个镜头，简化 Schema，降低 effort
//
// 调用方式：
//   Workflow({ scriptPath: 'scripts/workflow_enrichment_template.js', args: {
//     episodeTitle: '第1集',
//     storyboardPath: '/path/to/分镜_第1集.json',   // 分镜JSON路径（可选，优先从args.shots读取）
//     shots: [ ... ],                               // 骨架shots数组（从JSON读取后传入）
//     style: '国内真人剧',                           // 锁定风格
//     aspectRatio: '9:16',                          // 锁定画幅
//     scene: '1-1 日 内 锦澜酒店宴会厅',              // 场景描述
//   }})

export const meta = {
  name: 'storyboard-professional-enrichment',
  description: '并行丰富分镜的专业细节（表演/布光/音频），每个agent处理3个镜头',
  phases: [
    { title: '并行专业丰富', detail: 'N个agent，每个处理3个镜头' },
    { title: '失败重跑', detail: '用单Agent重跑失败的任务' },
    { title: '质量检查', detail: '验证格式标准符合性' }
  ]
}

// ===== 从 args 读取参数（不再硬编码路径）=====
const episodeTitle = args?.episodeTitle || '第N集'
const style = args?.style || '国内真人剧'
const aspectRatio = args?.aspectRatio || '9:16'
const scene = args?.scene || '未指定场景'
const shots = args?.shots || []

if (!shots.length) {
  log('❌ 未传入 shots 数组，请先从分镜JSON读取shots后通过 args.shots 传入')
  return { error: '缺少 args.shots', episodeTitle }
}

log(`${episodeTitle}：共 ${shots.length} 个镜头，风格：${style}，画幅：${aspectRatio}`)

// ===== 镜头分块：每3个一组 =====
function chunk(array, size) {
  const chunks = []
  for (let i = 0; i < array.length; i += size) {
    chunks.push(array.slice(i, i + size))
  }
  return chunks
}

const shotGroups = chunk(shots, 3)
log(`分成 ${shotGroups.length} 组，每组3个镜头`)

// ===== 简化Schema：只要求表演、布光、音频三个维度 =====
const enrichmentSchema = {
  type: 'object',
  properties: {
    groupIndex: { type: 'number' },
    shots: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          shotId: { type: 'string' },
          performance: {
            type: 'string',
            description: '五要素（潜台词/动机/目标/阻碍/表演方式）+ 微表情可拍细节'
          },
          blocking: {
            type: 'string',
            description: '人物位置、朝向、移动路径、时间段分解'
          },
          lighting: {
            type: 'string',
            description: '【光源】→【主光】→【辅光/轮廓光】→【背景】→【色温】→【光比】→【动态变化】'
          },
          audio: {
            type: 'string',
            description: '【环境声】【音效】【台词表达（如有）】【配乐】'
          }
        },
        required: ['shotId', 'performance', 'blocking', 'lighting', 'audio']
      }
    }
  },
  required: ['groupIndex', 'shots']
}

// ===== 第一阶段：并行专业丰富 =====
phase('并行专业丰富')

const enrichmentResults = await parallel(
  shotGroups.map((group, index) => async () => {
    const shotIds = group.map(s => s.shotId || s.id).join('、')

    const shotDescriptions = group.map(s => {
      const fields = s.fields || {}
      const dur = fields.duration?.value || s.duration || ''
      const focus = fields.dramaticFocus?.value || s.plotAction || s.focus || ''
      const dlg = fields.dialogueSound?.value || s.dialogue || '无对白'
      const start = fields.startState?.value || s.startState || ''
      const end = fields.endState?.value || s.endState || ''
      const beat = s.beat || ''
      return `- ${s.shotId}（${beat}，${dur}）\n  剧情：${focus}\n  台词：${dlg}\n  起始：${start}\n  结束：${end}`
    }).join('\n')

    return await agent(
      `你是导演分镜专业编写专家。请为以下 ${group.length} 个镜头补充表演（blocking含）、布光、音频三个维度的专业内容。

**镜头信息**：
${shotDescriptions}

**全集基本信息**（已锁定，不能改变）：
- 风格：${style}（柔和均匀、面部优先，光比1.5:1-2:1，色温3500K暖白）
- 画幅：${aspectRatio}（竖屏）
- 场景：${scene}

**格式要求（必须严格遵守，参照已完成的节拍1示例）**：

【performance 表演】每个有表演的角色写：
角色名：潜台词——xxx｜动机——xxx｜目标——xxx｜阻碍——xxx｜表演方式——xxx
【微表情】刺激→可见反应，写可拍细节（瞳孔扩缩/眼睑开合/眉毛上挑/嘴唇抿紧/呼吸变化/手指颤抖等）
禁止写"她很难过""他很震惊"等情绪词。

【blocking 调度】按时间段分解（镜头>5秒必须分段）：
0-Xs：人物位置、朝向、动作；Xs-Ys：变化...

【lighting 布光】：
【光源】类型与位置
【主光】方向、打在主体哪些部位、效果
【辅光/轮廓光】辅光来源、作用
【背景】受光状态
【色温】K值
【光比】亮部:暗部
【动态变化】本镜内光照变化

【audio 音频】：
【环境声】空间氛围、持续背景声
【音效】具体音效及触发时机（无对白镜头也要写）
【台词表达】（有台词时）语速/重音/语气/句尾处理
【配乐】类型、音量、情绪

请按Schema返回，每个字段值为完整的中文字符串。`,
      {
        label: `丰富镜头 ${shotIds}`,
        phase: '并行专业丰富',
        schema: enrichmentSchema,
        effort: 'low'
      }
    )
  })
)

// ===== 第二阶段：失败重跑 =====
phase('失败重跑')

const validResults = []
const failedGroups = []

enrichmentResults.forEach((result, i) => {
  if (result && result.shots && result.shots.length > 0) {
    validResults.push(result)
  } else {
    failedGroups.push({ group: shotGroups[i], index: i })
  }
})

if (failedGroups.length > 0) {
  log(`${failedGroups.length} 组失败，逐组单独重跑`)
  for (const { group, index } of failedGroups) {
    const shotIds = group.map(s => s.shotId).join('、')
    log(`重跑：镜头 ${shotIds}`)
    // 重跑时每次只处理1个镜头，更稳定
    for (const shot of group) {
      const fields = shot.fields || {}
      const result = await agent(
        `只为镜头 ${shot.shotId} 补充表演、布光、音频，剧情：${fields.dramaticFocus?.value || ''}，台词：${fields.dialogueSound?.value || '无对白'}。风格：${style}，画幅：${aspectRatio}，场景：${scene}。按格式输出。`,
        { effort: 'low', schema: { type: 'object', properties: { shotId: { type: 'string' }, performance: { type: 'string' }, blocking: { type: 'string' }, lighting: { type: 'string' }, audio: { type: 'string' } }, required: ['shotId', 'performance', 'blocking', 'lighting', 'audio'] } }
      )
      if (result) {
        validResults.push({ groupIndex: index, shots: [result] })
      }
    }
  }
}

// ===== 第三阶段：质量检查 =====
phase('质量检查')

const allEnrichedShots = validResults.flatMap(r => r.shots || [])

log(`共丰富 ${allEnrichedShots.length}/${shots.length} 个镜头`)

// 格式检查
const detailKeywords = ['瞳孔', '眼睑', '眉', '嘴', '呼吸', '手指', '喉', '指节']
const checks = {
  coverage: allEnrichedShots.length >= shots.length * 0.9,
  hasPerformance: allEnrichedShots.every(s => s.performance && s.performance.length > 30),
  hasLightingStructure: allEnrichedShots.every(s =>
    s.lighting &&
    s.lighting.includes('【光源】') &&
    s.lighting.includes('【色温】')
  ),
  hasAudio: allEnrichedShots.every(s =>
    s.audio && s.audio.includes('【环境声】')
  ),
  microExpressionsDetail: allEnrichedShots.every(s =>
    s.performance && detailKeywords.some(k => s.performance.includes(k))
  )
}

const allPassed = Object.values(checks).every(Boolean)
const failedChecks = Object.entries(checks).filter(([, v]) => !v).map(([k]) => k)

log('质量检查：')
log(`- 镜头覆盖率 ≥90%：${checks.coverage ? '✓' : '✗'} (${allEnrichedShots.length}/${shots.length})`)
log(`- 表演任务完整：${checks.hasPerformance ? '✓' : '✗'}`)
log(`- 布光含【光源】和【色温】：${checks.hasLightingStructure ? '✓' : '✗'}`)
log(`- 音频含【环境声】：${checks.hasAudio ? '✓' : '✗'}`)
log(`- 微表情含可拍细节词：${checks.microExpressionsDetail ? '✓' : '✗'}`)
log(allPassed ? '✓ 全部通过' : `✗ 未通过：${failedChecks.join('、')}`)

return {
  episodeTitle,
  totalShots: shots.length,
  enrichedShots: allEnrichedShots.length,
  enrichmentRate: `${Math.round(allEnrichedShots.length / shots.length * 100)}%`,
  checks,
  allPassed,
  failedChecks,
  groups: validResults
}

