#!/usr/bin/env python3
"""工作流状态管理：跟踪完整流程的执行阶段和检查点状态。

状态机确保每个阶段的前置条件满足后才能进入下一阶段。
"""

# 工作流阶段定义
PHASES = (
    'N01',  # 输入整理与事实锁定
    'N02',  # 场次目标、主情绪和导演意图
    'N03',  # 内部基础表演转译
    'N04',  # 人物调度、空间轴线和观察落点
    'N05',  # 拆镜、机位构图、时长与切点
    'N06',  # 一次性写出完整分镜
    'N07',  # 人工审阅与修订
    'N08',  # 局部再丰富
    'N09',  # 七类质量门审查
    'N10',  # 模型执行审查与生成段聚合校验
    'N11',  # 编译各段 Prompt
    'N12',  # 拼出整集 Prompt 交付
)

# 强制检查点定义
CHECKPOINTS = {
    # N05 阶段的强制检查点
    'N05-timing-loop': {
        'phase': 'N05',
        'name': 'N05 时长回路',
        'description': '逐镜计算台词实际时长，确认台词时长 ≤ 镜头时长 + 1秒容差',
        'blocking': True,  # 阻塞性检查点，不通过不能继续
    },
    'N05.5-shot-review': {
        'phase': 'N05',
        'name': 'N05.5 拆镜复查',
        'description': '所有镜头通过 SPL-U01~U05 和 SPL-D04~D06',
        'blocking': True,
    },

    # N06 阶段的强制检查点（新增）
    'N06-format': {
        'phase': 'N06',
        'name': 'N06 输出格式规范性',
        'description': '表演五要素/微表情可拍/布光逐镜/音频完整/时序动作分段，字段已写回JSON',
        'blocking': True,
    },

    # N09 阶段的七类质量门
    'N09-QG1-content': {
        'phase': 'N09',
        'name': '质量门1：内容保真',
        'description': '原文剧情、台词、信息顺序完整且未被改变',
        'blocking': True,
    },
    'N09-QG2-splitting': {
        'phase': 'N09',
        'name': '质量门2：镜头拆分合理性',
        'description': '所有镜头通过拆镜复查，无少拆/多拆/跳切问题',
        'blocking': True,
    },
    'N09-QG3-performance': {
        'phase': 'N09',
        'name': '质量门3：表演',
        'description': '表演变化有行动对象、目的、刺激、调整，微表情可拍可见',
        'blocking': True,
    },
    'N09-QG4-camera': {
        'phase': 'N09',
        'name': '质量门4：摄影',
        'description': '构图、机位、焦点与运动有观察任务，空间路径成立',
        'blocking': True,
    },
    'N09-QG5-lighting': {
        'phase': 'N09',
        'name': '质量门5：灯光',
        'description': '灯光分清确认事实、设计假设与锁定方案',
        'blocking': True,
    },
    'N09-QG6-continuity': {
        'phase': 'N09',
        'name': '质量门6：连续性',
        'description': '人物、视线、持物手、道具、门窗、动作相位、光源可交接',
        'blocking': True,
    },
    'N09-QG7-completeness': {
        'phase': 'N09',
        'name': '质量门7：专业字段完整性',
        'description': '所有专业补足已进入对应主字段，备注不代替主字段完成度',
        'blocking': True,
    },

    # N10 阶段的检查点
    'N10-aggregate': {
        'phase': 'N10',
        'name': 'N10 生成段聚合校验',
        'description': '每段 4–30 秒、段内 ≤8 窗、单窗 ≥1.5 秒',
        'blocking': True,
    },
}

# 阶段前置条件：定义每个阶段需要哪些检查点通过
PHASE_PREREQUISITES = {
    'N01': [],  # 起点，无前置条件
    'N02': ['N01'],
    'N03': ['N02'],
    'N04': ['N03'],
    'N05': ['N04'],
    'N06': ['N05', 'N05-timing-loop', 'N05.5-shot-review'],  # N06 需要 N05 的两个强制检查点通过
    'N07': ['N06', 'N06-format'],  # N06 输出格式规范性检查通过后才能进入人工审阅
    'N08': ['N07'],
    'N09': ['N08'],
    'N10': ['N09', 'N09-QG1-content', 'N09-QG2-splitting', 'N09-QG3-performance',
            'N09-QG4-camera', 'N09-QG5-lighting', 'N09-QG6-continuity', 'N09-QG7-completeness'],
    'N11': ['N10', 'N10-aggregate'],
    'N12': ['N11'],
}


def init_workflow_state():
    """初始化工作流状态"""
    return {
        'currentPhase': 'N01',
        'completedPhases': [],
        'completedCheckpoints': [],
        'checkpointResults': {},  # {checkpoint_id: {'status': 'passed'/'failed', 'timestamp': '...', 'notes': '...'}}
        'canProceedTo': 'N02',
        'lastUpdated': None,
    }


def get_workflow_state(data):
    """从 JSON 中获取工作流状态，不存在则初始化"""
    if 'workflowState' not in data or not isinstance(data['workflowState'], dict):
        data['workflowState'] = init_workflow_state()
    return data['workflowState']


def update_phase(data, phase):
    """更新当前阶段"""
    if phase not in PHASES:
        raise ValueError(f'未知阶段：{phase}，必须是 {PHASES} 之一')

    state = get_workflow_state(data)
    old_phase = state['currentPhase']

    # 检查前置条件
    prereqs = PHASE_PREREQUISITES.get(phase, [])
    missing = []
    for prereq in prereqs:
        if prereq in PHASES:
            # 前置阶段
            if prereq not in state['completedPhases']:
                missing.append(f'阶段 {prereq}')
        else:
            # 前置检查点
            if prereq not in state['completedCheckpoints']:
                missing.append(f'检查点 {CHECKPOINTS[prereq]["name"]}')

    if missing:
        return False, f'进入 {phase} 的前置条件未满足：' + '、'.join(missing)

    state['currentPhase'] = phase

    # 更新 canProceedTo
    phase_idx = PHASES.index(phase)
    if phase_idx < len(PHASES) - 1:
        state['canProceedTo'] = PHASES[phase_idx + 1]
    else:
        state['canProceedTo'] = None

    from datetime import datetime
    state['lastUpdated'] = datetime.now().isoformat()

    return True, f'已从 {old_phase} 进入 {phase}'


def complete_phase(data, phase):
    """标记阶段完成"""
    if phase not in PHASES:
        raise ValueError(f'未知阶段：{phase}')

    state = get_workflow_state(data)

    if phase not in state['completedPhases']:
        state['completedPhases'].append(phase)

    from datetime import datetime
    state['lastUpdated'] = datetime.now().isoformat()

    return True, f'阶段 {phase} 已完成'


def record_checkpoint(data, checkpoint_id, passed, notes=''):
    """记录检查点结果"""
    if checkpoint_id not in CHECKPOINTS:
        raise ValueError(f'未知检查点：{checkpoint_id}')

    state = get_workflow_state(data)
    checkpoint = CHECKPOINTS[checkpoint_id]

    from datetime import datetime
    state['checkpointResults'][checkpoint_id] = {
        'status': 'passed' if passed else 'failed',
        'timestamp': datetime.now().isoformat(),
        'notes': notes,
    }

    if passed and checkpoint_id not in state['completedCheckpoints']:
        state['completedCheckpoints'].append(checkpoint_id)
    elif not passed and checkpoint_id in state['completedCheckpoints']:
        # 如果之前通过了但现在失败，从已完成列表中移除
        state['completedCheckpoints'].remove(checkpoint_id)

    state['lastUpdated'] = datetime.now().isoformat()

    status = '通过' if passed else '不通过'
    return True, f'检查点 {checkpoint["name"]} {status}'


def get_pending_checkpoints(data):
    """获取当前阶段的待完成检查点"""
    state = get_workflow_state(data)
    current_phase = state['currentPhase']

    pending = []
    for cp_id, cp_info in CHECKPOINTS.items():
        if cp_info['phase'] == current_phase and cp_id not in state['completedCheckpoints']:
            pending.append({
                'id': cp_id,
                'name': cp_info['name'],
                'description': cp_info['description'],
                'blocking': cp_info['blocking'],
            })

    return pending


def can_proceed_to_next_phase(data):
    """检查是否可以进入下一阶段"""
    state = get_workflow_state(data)
    current_phase = state['currentPhase']

    # 检查当前阶段是否已完成
    if current_phase not in state['completedPhases']:
        return False, f'当前阶段 {current_phase} 尚未完成'

    # 检查当前阶段的阻塞性检查点是否都通过
    blocking_checkpoints = []
    for cp_id, cp_info in CHECKPOINTS.items():
        if cp_info['phase'] == current_phase and cp_info['blocking']:
            if cp_id not in state['completedCheckpoints']:
                blocking_checkpoints.append(cp_info['name'])

    if blocking_checkpoints:
        return False, f'以下阻塞性检查点未通过：' + '、'.join(blocking_checkpoints)

    return True, '可以进入下一阶段'


def get_workflow_summary(data):
    """获取工作流状态摘要"""
    state = get_workflow_state(data)

    lines = [
        f"当前阶段：{state['currentPhase']}",
        f"已完成阶段：{', '.join(state['completedPhases']) if state['completedPhases'] else '无'}",
        f"已完成检查点：{len(state['completedCheckpoints'])} / {len(CHECKPOINTS)}",
    ]

    # 当前阶段的待完成检查点
    pending = get_pending_checkpoints(data)
    if pending:
        lines.append(f"\n当前阶段待完成检查点 ({len(pending)}):")
        for cp in pending:
            blocking = '【阻塞】' if cp['blocking'] else ''
            lines.append(f"  - {cp['name']} {blocking}")
            lines.append(f"    {cp['description']}")

    # 检查是否可以进入下一阶段
    can_proceed, msg = can_proceed_to_next_phase(data)
    if can_proceed:
        lines.append(f"\n✓ {msg}")
        if state['canProceedTo']:
            lines.append(f"  下一阶段：{state['canProceedTo']}")
    else:
        lines.append(f"\n✗ {msg}")

    return '\n'.join(lines)


def check_phase_prerequisites(data, phase):
    """检查进入某个阶段的前置条件，返回 (可以进入, 缺失项列表)"""
    state = get_workflow_state(data)
    prereqs = PHASE_PREREQUISITES.get(phase, [])
    missing = []

    for prereq in prereqs:
        if prereq in PHASES:
            # 前置阶段
            if prereq not in state['completedPhases']:
                missing.append({'type': 'phase', 'id': prereq, 'name': f'阶段 {prereq}'})
        else:
            # 前置检查点
            if prereq not in state['completedCheckpoints']:
                cp_info = CHECKPOINTS.get(prereq, {})
                missing.append({
                    'type': 'checkpoint',
                    'id': prereq,
                    'name': cp_info.get('name', prereq),
                    'description': cp_info.get('description', ''),
                })

    return len(missing) == 0, missing
