#!/usr/bin/env python3
"""导演分镜单文件工具：结构检查、生成段聚合、编译前检查、整集拼装、旧格式迁移、工作流状态管理。

一集一份 JSON，原地更新，不分 V0—V3 版本。只用 Python 标准库，无需虚拟环境。

    python3 scripts/storyboard.py check         <storyboard.json>
    python3 scripts/storyboard.py aggregate     <storyboard.json> [--write]
    python3 scripts/storyboard.py compile-ready <storyboard.json>
    python3 scripts/storyboard.py assemble      <storyboard.json> <整集Prompt.md>
    python3 scripts/storyboard.py migrate       <旧版.json> <新文件.json>

    # 工作流状态管理
    python3 scripts/storyboard.py workflow-status     <storyboard.json>
    python3 scripts/storyboard.py update-phase        <storyboard.json> <phase>
    python3 scripts/storyboard.py complete-phase      <storyboard.json> <phase>
    python3 scripts/storyboard.py record-checkpoint   <storyboard.json> <checkpoint_id> <passed/failed> [notes]
    python3 scripts/storyboard.py check-phase         <storyboard.json> <phase>

检查只拦可机械验证的问题（缺字段、待定/冲突未决、段长与状态交接）；
剧情保真、表演与摄影质量仍要人工或专业复核，脚本通过不代表审核通过。
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aggregate_generation_segments as seg  # noqa: E402
import workflow_state as wf  # noqa: E402

FIELDS = ('duration', 'dramaticFocus', 'performance', 'blocking', 'camera',
          'dialogueSound', 'lighting', 'startState', 'endState', 'humanMark', 'notes')
REQUIRED_FIELDS = FIELDS[:9]
SOURCES = ('system', 'human', 'specialist', 'reviewer')
STATUSES = ('active', 'pending', 'conflict', 'deleted')
LOCKS = ('none', 'intent', 'exact')
LOCK_KEYS = ('model', 'aspectRatio', 'style', 'assets')
MODEL_FIXED = 'Seedance 2.5'
STYLE_OPTIONS = ('海外真人剧', '国内真人剧', '国内动漫剧')
IN_CUTS = ('start', 'continuous', 'cut', 'hard', 'intent_hard')
VIEW_MODES = ('objective', 'pov', 'effect', 'black')
PENDING_WORDS = ('', '待定', '待确认', '未定')


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def live_shots(data):
    return [s for s in data.get('shots', []) if not s.get('deleted')]


def check(data):
    """返回 (errors, open_items)。errors 是结构错误；open_items 是待定/冲突，编译前必须清零。"""
    errors, open_items = [], []
    project = data.get('project') or {}
    for key in ('episodeId', 'title'):
        if not str(project.get(key) or '').strip():
            errors.append(f'project.{key} 缺失')
    shots = data.get('shots')
    if not isinstance(shots, list) or not shots:
        errors.append('shots 为空')
        return errors, open_items
    seen = set()
    for i, shot in enumerate(shots):
        sid = shot.get('shotId') or f'#{i + 1}'
        if sid in seen:
            errors.append(f'{sid} 镜头 ID 重复')
        seen.add(sid)
        if shot.get('deleted'):
            continue
        if shot.get('inCut') not in IN_CUTS:
            errors.append(f'{sid} inCut 缺失或非法：{shot.get("inCut")}')
        if shot.get('viewMode') and shot['viewMode'] not in VIEW_MODES:
            errors.append(f'{sid} viewMode 非法：{shot["viewMode"]}')
        if 'breakable' in shot and not isinstance(shot['breakable'], bool):
            errors.append(f'{sid} breakable 必须是 true/false')
        elif shot.get('breakable') and shot.get('inCut') == 'continuous':
            errors.append(f'{sid} 是 continuous，不能标 breakable（断开会切断连续运镜）')
        fields = shot.get('fields') or {}
        for name in fields:
            if name not in FIELDS:
                errors.append(f'{sid} 未知字段 {name}')
        for name in REQUIRED_FIELDS:
            if name not in fields:
                errors.append(f'{sid} 缺字段 {name}')
        for name, field in fields.items():
            if not isinstance(field, dict):
                errors.append(f'{sid}/{name} 必须是对象')
                continue
            if field.get('source') not in SOURCES:
                errors.append(f'{sid}/{name} source 非法：{field.get("source")}')
            if field.get('status', 'active') not in STATUSES:
                errors.append(f'{sid}/{name} status 非法：{field.get("status")}')
            if field.get('lock', 'none') not in LOCKS:
                errors.append(f'{sid}/{name} lock 非法：{field.get("lock")}')
            if field.get('lock') == 'intent' and not str(field.get('intent') or '').strip():
                errors.append(f'{sid}/{name} lock=intent 但没有记录人工意图 intent')
            status = field.get('status', 'active')
            if status in ('pending', 'conflict'):
                open_items.append(f'{sid}/{name} {status}：{field.get("note") or field.get("value") or ""}'[:80])
            elif name in REQUIRED_FIELDS and str(field.get('value') or '').strip() in PENDING_WORDS:
                open_items.append(f'{sid}/{name} 为空或写着待定')
    return errors, open_items


def build_segments(data):
    """按当前镜头聚合。沿用旧段里 shotIds 完全一致的 title/prompt，镜头变了的段 prompt 清空待重写。"""
    shots = live_shots(data)
    segments, missing, stretched = seg.aggregate(shots)
    old = {tuple(s.get('shotIds', [])): s for s in data.get('generationSegments') or []}
    out = []
    for idx, sg in enumerate(segments, 1):
        prev = old.get(tuple(sg['shotIds']), {})
        item = {
            'segmentId': f'GEN{idx:02d}',
            'shotIds': sg['shotIds'],
            'viewModes': sg['viewModes'],
            'totalSeconds': round(sg['total'], 2),
            'windows': sg['windows'],
            'needsManualReview': sg['total'] >= seg.MANUAL_REVIEW_THRESHOLD or bool(sg.get('fallbackBreak')),
        }
        if sg.get('fallbackBreak'):
            item['fallbackBreak'] = True
        for key in ('title', 'prompt'):
            if prev.get(key):
                item[key] = prev[key]
        out.append(item)
    shot_map = {s['shotId']: s for s in shots}
    ordered = [sid for sg in segments for sid in sg['shotIds']]
    problems = seg.validate(segments)
    problems += seg.check_segment_boundaries(segments, shot_map)
    problems += seg.check_identical_states(shot_map, ordered)
    problems += seg.check_premature_ending(shot_map, ordered)
    return out, missing, stretched, problems


def print_segments(out, missing, stretched, problems):
    print(f'生成段 {len(out)} ／ 镜头 {sum(len(s["shotIds"]) for s in out)}')
    for s in out:
        flag = '  ★需人工复核' if s['needsManualReview'] else ''
        if s.get('fallbackBreak'):
            flag += '（容量超限且无可断点，在本段首镜前机械断开）'
        mark = '' if s.get('prompt') else '  （无段 Prompt）'
        print(f"{s['segmentId']}  {s['totalSeconds']:>5.1f}s  {len(s['windows'])}窗  {' → '.join(s['shotIds'])}{flag}{mark}")
    if missing:
        print('\n缺 inCut（按 hard 兜底，需补齐）：' + ', '.join(missing))
    if stretched:
        print(f'\n剪辑不足 {seg.MIN_WINDOW}s、按 {seg.MIN_WINDOW}s 生成（剪辑时裁回）：'
              + '、'.join(f'{sid} {c}s' for sid, c, _ in stretched))
    if problems:
        print('\n【聚合/状态交接问题】')
        for p in problems:
            print('  - ' + p)
    else:
        print('\n✓ 段长 4–30 秒、段内 ≤8 窗、段边界状态可交接。')


def compile_ready(data):
    """编译前唯一闸门。返回问题列表，空列表即放行。"""
    problems = []
    errors, open_items = check(data)
    problems += ['结构：' + e for e in errors]
    problems += ['未决：' + o for o in open_items]
    if errors:
        return problems
    locks = data.get('locks') or {}
    for key in LOCK_KEYS:
        lock = locks.get(key) or {}
        if lock.get('status') != 'confirmed' or not str(lock.get('value') or '').strip():
            problems.append(f'锁定项 {key} 未确认（model 恒为 Seedance 2.5；无资产也要写明）')
    try:
        out, missing, _, seg_problems = build_segments(data)
    except ValueError as exc:
        return problems + ['聚合失败：' + str(exc)]
    if missing:
        problems.append('缺 inCut：' + ', '.join(missing))
    problems += ['聚合：' + p for p in seg_problems]
    stored = data.get('generationSegments') or []
    if [s['shotIds'] for s in out] != [s.get('shotIds') for s in stored]:
        problems.append('已存生成段与当前镜头不一致，先运行 aggregate --write 再重写受影响段的 Prompt')
    else:
        for s in stored:
            if not str(s.get('prompt') or '').strip():
                problems.append(f'{s["segmentId"]} 缺段 Prompt')
    return problems


def assemble(data):
    project, locks = data['project'], data.get('locks') or {}
    lines = [f'# {project["title"]} {project["episodeId"]} · 整集 Prompt', '']
    labels = {'model': '模型', 'aspectRatio': '画幅', 'style': '风格', 'assets': '素材'}
    for key in LOCK_KEYS:
        lines.append(f'- {labels[key]}：{locks[key]["value"]}')
    segments = data['generationSegments']
    lines += ['', f'共 {len(segments)} 段，每段为一次独立生成。', '']
    for s in segments:
        title = f'　{s["title"]}' if s.get('title') else ''
        lines += ['---', '', f'## {s["segmentId"]}{title}（{s["totalSeconds"]:g} 秒｜{" → ".join(s["shotIds"])}）', '',
                  s['prompt'].strip(), '']
    return '\n'.join(lines)


LEGACY_SOURCE = {'system_v0': 'system', 'human_v1': 'human', 'human_revision': 'human',
                 'specialist_v2': 'specialist', 'reviewer_v3': 'reviewer'}
# 旧多版本 JSON 的 visualTone / lightEffects / audioCapabilities 统一折叠进新的 style 锁。
LEGACY_LOCK = {'model': 'model', 'aspectRatio': 'aspectRatio', 'assets': 'assets'}
LEGACY_STYLE_KEYS = ('visualTone', 'lightEffects', 'audioCapabilities')


def migrate(old):
    """把 V0—V3 多版本 JSON 收成单文件：取当前版本（或当前修订）的镜头，其余历史不再携带。"""
    project = dict(old['project'])
    current = project.pop('currentVersion', None)
    revision = project.pop('currentRevision', None)
    payload = next((r for r in old.get('revisions', []) if r.get('revisionId') == revision), None) \
        if revision else old['versions'][current]
    shots = []
    for shot in payload['shots']:
        new = {k: v for k, v in shot.items() if k in ('shotId', 'scene', 'inCut', 'viewMode', 'genGroup', 'parentShotId')}
        new['fields'] = {}
        for name, field in shot['fields'].items():
            item = {'value': field.get('value') or '',
                    'source': LEGACY_SOURCE.get(field.get('source'), 'system'),
                    'status': field.get('status', 'active')}
            mode = field.get('lockMode') or ('exact' if field.get('locked') else 'none')
            if mode != 'none':
                item['lock'] = mode
            intent = field.get('humanIntent')
            if intent:
                item['intent'] = '；'.join([intent.get('value') or ''] + intent.get('constraints', [])).strip('；')
            elif mode == 'intent':
                item['intent'] = (field.get('enrichment') or {}).get('baseValue') or field.get('value') or ''
            new['fields'][name] = item
        shots.append(new)
    checks = ((old.get('workflow') or {}).get('executionLocks') or {}).get('checks', {})
    locks = {}
    for old_key, key in LEGACY_LOCK.items():
        rec = checks.get(old_key)
        if rec:
            locks[key] = {'value': rec.get('value', ''), 'status': rec.get('status', 'pending')}
        elif key in ('model', 'aspectRatio') and project.get(key):
            locks[key] = {'value': project[key], 'status': 'pending'}
        else:
            locks[key] = {'value': '', 'status': 'pending'}
    # model 锁死为 Seedance 2.5
    locks['model'] = {'value': MODEL_FIXED, 'status': 'confirmed'}
    # 旧版 visualTone / lightEffects / audioCapabilities 折叠进 style，择一映射到风格选项
    style_parts = [str(checks[k].get('value', '')).strip() for k in LEGACY_STYLE_KEYS
                   if checks.get(k) and str(checks[k].get('value', '')).strip()]
    locks['style'] = {'value': '；'.join(style_parts), 'status': 'pending'}
    data = {'project': project, 'source': old.get('source', []), 'locks': locks, 'shots': shots}
    if payload.get('generationSegments'):
        data['generationSegments'] = payload['generationSegments']
    deleted = [d['shotId'] for d in payload.get('deletedShots', [])]
    note = f'由旧版多版本 JSON 迁移（取 {revision or current}）'
    if deleted:
        note += '；旧版已删镜头未携带：' + '、'.join(deleted)
    data['changelog'] = [{'date': date.today().isoformat(), 'shots': [], 'summary': note}]
    return data


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 1
    cmd, path = argv[1], argv[2]
    if cmd == 'migrate':
        if len(argv) < 4 or Path(argv[3]).exists():
            print('用法：migrate <旧版.json> <新文件.json>（新文件不能已存在）')
            return 1
        data = migrate(load(path))
        save(argv[3], data)
        errors, open_items = check(data)
        print(f'已迁移 {len(data["shots"])} 镜 → {argv[3]}')
        for e in errors + open_items:
            print('  - ' + e)
        return 0

    data = load(path)

    # 工作流状态管理命令
    if cmd == 'workflow-status':
        print(wf.get_workflow_summary(data))
        return 0

    if cmd == 'update-phase':
        if len(argv) < 4:
            print('用法：update-phase <storyboard.json> <phase>')
            print(f'可用阶段：{", ".join(wf.PHASES)}')
            return 1
        phase = argv[3]
        success, msg = wf.update_phase(data, phase)
        print(msg)
        if success:
            save(path, data)
            print(f'\n工作流状态已更新 → {path}')
        return 0 if success else 1

    if cmd == 'complete-phase':
        if len(argv) < 4:
            print('用法：complete-phase <storyboard.json> <phase>')
            return 1
        phase = argv[3]
        success, msg = wf.complete_phase(data, phase)
        print(msg)
        if success:
            save(path, data)
            print(f'\n工作流状态已更新 → {path}')
        return 0

    if cmd == 'record-checkpoint':
        if len(argv) < 5:
            print('用法：record-checkpoint <storyboard.json> <checkpoint_id> <passed/failed> [notes]')
            print(f'\n可用检查点：')
            for cp_id, cp_info in wf.CHECKPOINTS.items():
                print(f'  {cp_id}: {cp_info["name"]}')
            return 1
        cp_id = argv[3]
        status = argv[4].lower()
        notes = argv[5] if len(argv) > 5 else ''
        if status not in ('passed', 'failed'):
            print('状态必须是 passed 或 failed')
            return 1
        success, msg = wf.record_checkpoint(data, cp_id, status == 'passed', notes)
        print(msg)
        if success:
            save(path, data)
            print(f'\n工作流状态已更新 → {path}')
        return 0

    if cmd == 'check-phase':
        if len(argv) < 4:
            print('用法：check-phase <storyboard.json> <phase>')
            return 1
        phase = argv[3]
        can_enter, missing = wf.check_phase_prerequisites(data, phase)
        if can_enter:
            print(f'✓ 可以进入 {phase}')
            return 0
        else:
            print(f'✗ 进入 {phase} 的前置条件未满足：')
            for item in missing:
                if item['type'] == 'phase':
                    print(f'  - {item["name"]}')
                else:
                    print(f'  - {item["name"]}：{item["description"]}')
            return 1

    # 原有命令
    if cmd == 'check-n06-format':
        """检查 N06 阶段的输出格式规范性（强制检查点3）。
        检查每个非删除镜头的 performance/lighting/dialogueSound 字段是否已补全（非 pending/空）。
        不能替代人工语义审查；只拦截字段未填、仍为 pending 或明显缺少结构关键词的情况。
        """
        shots_live = live_shots(data)
        problems = []
        DETAIL_KEYWORDS = ['瞳孔', '眼睑', '眉', '嘴唇', '呼吸', '手指', '喉', '指节']
        LIGHTING_KEYWORDS = ['【光源】', '【主光】', '【色温】']
        AUDIO_KEYWORDS = ['【环境声】']
        for shot in shots_live:
            sid = shot.get('shotId', '?')
            fields = shot.get('fields') or {}
            # 表演：必须有内容且不为 pending
            perf = fields.get('performance') or {}
            perf_val = str(perf.get('value') or '')
            if not perf_val.strip() or perf.get('status') == 'pending':
                problems.append(f'{sid}/performance 未填写或仍为 pending')
            elif len(perf_val) < 30:
                problems.append(f'{sid}/performance 内容过短（<30字），可能缺少五要素结构')
            elif not any(k in perf_val for k in DETAIL_KEYWORDS):
                problems.append(f'{sid}/performance 未包含可拍微表情关键词（瞳孔/眼睑/眉/嘴唇/呼吸等）')
            # 布光：必须有逐镜结构关键词
            light = fields.get('lighting') or {}
            light_val = str(light.get('value') or '')
            if not light_val.strip() or light.get('status') == 'pending':
                problems.append(f'{sid}/lighting 未填写或仍为 pending')
            elif not all(k in light_val for k in LIGHTING_KEYWORDS):
                missing_kw = [k for k in LIGHTING_KEYWORDS if k not in light_val]
                problems.append(f'{sid}/lighting 缺少结构关键词：{" ".join(missing_kw)}')
            # 音频：必须有环境声
            audio = fields.get('dialogueSound') or {}
            audio_val = str(audio.get('value') or '')
            if not audio_val.strip() or audio.get('status') == 'pending':
                problems.append(f'{sid}/dialogueSound 未填写或仍为 pending')
            elif not any(k in audio_val for k in AUDIO_KEYWORDS):
                problems.append(f'{sid}/dialogueSound 缺少【环境声】关键词，音频设计不完整')
        if problems:
            for p in problems:
                print('✗ ' + p)
            print(f'\nN06 格式检查：{len(problems)} 项未通过，不能标记 N06-format passed')
            return 1
        print(f'✓ N06 格式检查通过：{len(shots_live)} 个镜头全部满足格式标准')
        print('  下一步：python3 scripts/storyboard.py record-checkpoint 分镜.json N06-format passed')
        return 0

    if cmd == 'check':
        errors, open_items = check(data)
        for e in errors:
            print('✗ ' + e)
        for o in open_items:
            print('… ' + o)
        print(f'结构错误 {len(errors)}，未决项 {len(open_items)}')
        return 1 if errors else 0
    if cmd == 'aggregate':
        out, missing, stretched, problems = build_segments(data)
        print_segments(out, missing, stretched, problems)
        if '--write' in argv:
            data['generationSegments'] = out
            save(path, data)
            print('\n已写回 generationSegments（镜头变动段的 Prompt 已清空，需重写）')
        return 1 if problems or missing else 0
    if cmd == 'compile-ready':
        problems = compile_ready(data)
        for p in problems:
            print('✗ ' + p)
        print('✓ 可以编译' if not problems else f'\n{len(problems)} 项未通过，不能编译')
        return 1 if problems else 0
    if cmd == 'assemble':
        problems = compile_ready(data)
        if problems or len(argv) < 4:
            print('\n'.join(['✗ ' + p for p in problems]) or '用法：assemble <storyboard.json> <整集Prompt.md>')
            return 1
        Path(argv[3]).write_text(assemble(data), encoding='utf-8')
        print('已写出 ' + argv[3])
        return 0
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
