#!/usr/bin/env python3
"""生成段聚合：把导演分镜镜头聚合成 Seedance 2.5 的 4–30 秒生成段。

聚合语义（与 references/05、06 一致）：
  start       本集第一镜，新段新窗（换场用 hard）
  continuous  无切点，并入上一窗口（同一连续生成，用衔接词不用新窗）
  cut         有切点但场景/时间/光源/主体不变，同段另起窗口
  hard        空间/场次/时间/光源/主体改变，新段
  intent_hard 人工要求的硬切，新段

断段落点（与 06「聚合规则」一致）：
  语义边界——当前镜 inCut 为 start/hard/intent_hard：在当前镜之前断段。
  容量超限——并入当前镜后段长 >30s 或窗数 >8：
    从当前镜起往回找最近的 breakable 镜头（当前镜自己标了也算），在它之前断段；
    该断点须让前段 ≥4s、后段（含当前镜）不超限，否则继续往前找；
    找不到合格断点时，在当前镜之前断段，新段标 fallbackBreak 供人工复核；
    此时若当前段不足 4 秒，判拆镜不成立，报错回退拆镜层（N05）。
  breakable 只回溯到 N05 明确标出的镜头，不回溯到任意切点；continuous 镜头标了也不算。

时长处理：
  剪辑时长 < 1.5 秒的镜头，生成窗口按 1.5 秒生成，剪辑时裁回。
  生成时长 ≠ 剪辑时长是正常代价，不能靠并窗解决——并窗会抹掉硬切。

本文件是被 storyboard.py 调用的模块，命令行入口统一用：
    python3 scripts/storyboard.py aggregate <storyboard.json> [--write]
"""
import re

MIN_SEGMENT = 4.0
MAX_SEGMENT = 30.0
MANUAL_REVIEW_THRESHOLD = 24.0
MIN_WINDOW = 1.5
MAX_WINDOWS = 8

DUR_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:[-~至到]\s*(\d+(?:\.\d+)?))?\s*秒")


def parse_duration(value):
    if not value:
        return None
    m = DUR_RE.search(value)
    if not m:
        return None
    lo = float(m.group(1))
    hi = float(m.group(2)) if m.group(2) else lo
    return lo, hi


def infer_view_mode(shot):
    if shot.get("viewMode"):
        return shot["viewMode"]
    cam = (shot.get("fields", {}).get("camera", {}) or {}).get("value", "") or ""
    if "黑场" in cam or "纯黑" in cam:
        return "black"
    if "主观POV" in cam or "POV" in cam:
        return "pov"
    if "特效" in cam:
        return "effect"
    return "objective"


IN_CUTS = ("start", "continuous", "cut", "hard", "intent_hard")
BOUNDARY_CUTS = ("start", "hard", "intent_hard")


def _entry(shot, i, missing, stretched):
    parsed = parse_duration(
        (shot.get("fields", {}).get("duration", {}) or {}).get("value")
    )
    if parsed is None:
        raise ValueError(f"{shot['shotId']} 的 duration 无法解析")
    clip_lo, clip_hi = parsed
    in_cut = shot.get("inCut")
    if not in_cut:
        in_cut = "start" if i == 0 else "hard"
        missing.append(shot["shotId"])
    if in_cut not in IN_CUTS:
        raise ValueError(f"{shot['shotId']} inCut 非法：{in_cut}")
    # 生成窗口：剪辑上限不足 3 秒时按 3 秒生成
    gen_sec = max(clip_hi, MIN_WINDOW)
    if clip_hi < MIN_WINDOW:
        stretched.append((shot["shotId"], clip_hi, gen_sec))
    return {"shot": shot, "id": shot["shotId"], "inCut": in_cut, "clip": [clip_lo, clip_hi],
            "gen": gen_sec, "view": infer_view_mode(shot),
            # continuous 不能当断点：断开会切断本应连续的运镜
            "breakable": shot.get("breakable") is True and in_cut != "continuous"}


def _build_group(entries):
    """由一组镜头算出窗口与段长。段首镜总是新开窗口；之后 continuous 并入上一窗口。"""
    windows, view_modes, t = [], [], 0.0
    for k, e in enumerate(entries):
        if e["view"] not in view_modes:
            view_modes.append(e["view"])
        if k == 0 or e["inCut"] != "continuous":
            windows.append({"shotId": e["id"], "start": round(t, 2), "end": round(t + e["gen"], 2),
                            "viewMode": e["view"], "clipSeconds": e["clip"]})
        else:
            w = windows[-1]
            w["end"] = round(w["end"] + e["gen"], 2)
            w.setdefault("continues", []).append(e["id"])
        t = round(t + e["gen"], 2)
    return {"shotIds": [e["id"] for e in entries], "windows": windows, "total": t, "viewModes": view_modes}


def _overflow(entries):
    g = _build_group(entries)
    return g["total"] > MAX_SEGMENT + 1e-9 or len(g["windows"]) > MAX_WINDOWS


def aggregate(shots):
    """按 06「聚合规则」把镜头聚合成生成段。

    语义边界（start/hard/intent_hard）在当前镜之前断段。容量超限（>30 秒或 >8 窗）时,
    从当前镜起往回找最近的 breakable 镜头（当前镜自己标了也算），在它之前断段；找不到合格的断点，
    才在当前镜之前断，并给新段标 fallbackBreak 供人工复核。
    """
    missing, stretched = [], []
    groups = []  # 每项：{"entries": [...], "fallbackBreak": bool}
    for i, shot in enumerate(shots):
        e = _entry(shot, i, missing, stretched)
        if not groups or e["inCut"] in BOUNDARY_CUTS:
            groups.append({"entries": [e], "fallbackBreak": False})
            continue
        cur = groups[-1]["entries"]
        if not _overflow(cur + [e]):
            cur.append(e)
            continue
        # 容量超限：从后往前找合格的可断点，包括当前镜本身（段首镜不能当断点）
        cand = cur + [e]
        for k in range(len(cur), 0, -1):
            if not cand[k]["breakable"]:
                continue
            head, tail = cand[:k], cand[k:]
            if _build_group(head)["total"] >= MIN_SEGMENT - 1e-9 and not _overflow(tail):
                groups[-1]["entries"] = head
                groups.append({"entries": tail, "fallbackBreak": False})
                break
        else:
            # 没有合格断点：在当前镜之前机械断段
            current_total = _build_group(cur)["total"]
            if current_total < MIN_SEGMENT - 1e-9:
                raise ValueError(
                    f"{cur[0]['id']} 起段仅 {current_total:.1f}s 就无法再并入 {e['id']}，拆镜不成立，回退 N05"
                )
            groups.append({"entries": [e], "fallbackBreak": True})

    segments = []
    for g in groups:
        sg = _build_group(g["entries"])
        if g["fallbackBreak"]:
            sg["fallbackBreak"] = True
        segments.append(sg)
    return segments, missing, stretched


def validate(segments):
    problems = []
    for seg in segments:
        first = seg["shotIds"][0]
        if seg["total"] < MIN_SEGMENT - 1e-9:
            problems.append(f"{first} 起：段总长 {seg['total']:.1f}s < {MIN_SEGMENT}s")
        if seg["total"] > MAX_SEGMENT + 1e-9:
            problems.append(f"{first} 起：段总长 {seg['total']:.1f}s > {MAX_SEGMENT}s")
    return problems


# 段边界状态交接检查。规则见 references/05-timing-continuity.md。
# 不做语义理解，只拦两类常见断裂：
#   1) 上一段末镜宣称"已完成/结束"，下一段首镜却写"准备开始/准备进入" → 倒退
#   2) 两段首尾状态文本完全相同 → 说明拆镜时状态没跟着拆
DONE_MARKERS = ("完成", "结束", "告一段落", "叙事段落完成", "已结束")
START_MARKERS = ("准备", "即将", "开始", "将要", "待", "环顾", "重新", "再次")
END_OF_EPISODE_MARKERS = ("本集叙事段落完成", "本集结束", "全片结束")
IDENTICAL_STATE_LIMIT = 2  # 同一状态文本在连续镜头上出现的最大次数


def state_text(shot, name):
    field = (shot.get("fields") or {}).get(name) or {}
    return (field.get("value") or "").strip()


def check_segment_boundaries(segments, shot_map):
    problems = []
    for i in range(len(segments) - 1):
        last_id = segments[i]["shotIds"][-1]
        next_id = segments[i + 1]["shotIds"][0]
        end = state_text(shot_map[last_id], "endState")
        start = state_text(shot_map[next_id], "startState")
        if not end or not start:
            problems.append(f"{last_id} → {next_id}：段边界缺少起止状态")
            continue
        if end == start:
            problems.append(
                f"{last_id} → {next_id}：段边界首尾状态完全相同，拆镜时状态未重新分配"
            )
            continue
        # 末镜已宣告"扫视完成/告一段落"，下一段首镜却重新"环顾/准备/开始"
        has_done = any(m in end for m in DONE_MARKERS)
        restart = any(m in start for m in START_MARKERS)
        if has_done and restart and not any(m in start for m in ("继续", "随即", "紧接着")):
            problems.append(
                f"{last_id} 已宣告「{end[:20]}」，下一段 {next_id} 却从「{start[:20]}」重启"
            )
    return problems


def check_premature_ending(shot_map, ordered_ids):
    """非末镜宣称本集结束，说明拆镜时状态从父镜整段复制了。"""
    problems = []
    if not ordered_ids:
        return problems
    final_id = ordered_ids[-1]
    for sid in ordered_ids[:-1]:
        end = state_text(shot_map[sid], "endState")
        if any(m in end for m in END_OF_EPISODE_MARKERS):
            problems.append(
                f"{sid} 不是末镜却宣告本集结束：「{end[:24]}」，拆镜时状态未随子镜拆分"
            )
    return problems


def check_identical_states(shot_map, ordered_ids):
    problems = []
    run = []
    prev = None
    for sid in ordered_ids:
        st = state_text(shot_map[sid], "startState")
        if st and st == prev:
            run.append(sid)
        else:
            if len(run) >= IDENTICAL_STATE_LIMIT:
                problems.append(
                    f"{run[0]} 起 {len(run)} 镜共用同一起始状态「{prev[:20]}」，拆镜时状态未细分"
                )
            run = [sid] if st else []
            prev = st
    if len(run) >= IDENTICAL_STATE_LIMIT:
        problems.append(
            f"{run[0]} 起 {len(run)} 镜共用同一起始状态「{(prev or '')[:20]}」，拆镜时状态未细分"
        )
    return problems
