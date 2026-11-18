# 数据文件与脚本

一集一份分镜 JSON，原地更新。不分 V0—V3，不存多版本快照，不做 hash 绑定。脚本只拦可机械验证的问题；剧情保真、表演、摄影灯光质量靠 08 章节的人工/专业复核，脚本通过不等于审核通过。

全程只用 Python 标准库，不建虚拟环境、不装依赖、不导出 Excel/HTML。命令在 Skill 根目录运行。

## 1. 分镜 JSON

```json
{
  "project": {"episodeId": "第1集", "title": "剧名", "updatedAt": "2026-10-30"},
  "source": [{"scene": "1-1", "script": "原文……"}],
  "assets": [{"assetId": "CHR-001", "anchor": "@char_su", "type": "character", "name": "苏老太", "reference": "图路径", "controls": "面部、服装", "doesNotControl": "机位、表情", "states": [{"from": "S01-01", "value": "灰布短褂，干净"}]}],
  "locks": {
    "model":        {"value": "Seedance 2.5", "status": "confirmed"},
    "aspectRatio":  {"value": "9:16", "status": "confirmed"},
    "style":        {"value": "国内真人剧", "status": "confirmed"},
    "assets":       {"value": "人设图 3 张、场景图 2 张 / 无资产", "status": "confirmed"},
    "spatialAnchors": [
      {"anchorId": "@space_living_room", "location": "@loc_living_room", "referenceImage": "assets/living_room.jpg", "fixedLayout": "沙发靠北墙、茶几在沙发前方、窗户在东墙、门在西北角", "baseAxis": "房间东西走向为主轴", "lightSources": "窗户（东墙，自然光）、顶灯（房间中央）", "establishedIn": "S01-01", "status": "confirmed"}
    ]
  },
  "workflowState": {
    "currentPhase": "N05",
    "completedPhases": ["N01", "N02", "N03", "N04"],
    "completedCheckpoints": ["N05-timing-loop"],
    "checkpointResults": {
      "N05-timing-loop": {"status": "passed", "timestamp": "2026-11-09T10:30:00", "notes": "所有镜头台词时长验证通过"}
    },
    "canProceedTo": "N06",
    "lastUpdated": "2026-11-09T10:30:00"
  },
  "shots": [{
    "shotId": "S01-01", "scene": "1-1", "inCut": "start", "viewMode": "objective",
    "fields": {
      "duration": {"value": "3-4秒", "source": "system"},
      "camera":   {"value": "特写；同侧前方……", "source": "specialist", "lock": "intent", "intent": "人工定特写、固定机位"}
    }
  }],
  "generationSegments": [],
  "changelog": [{"date": "2026-10-30", "shots": ["S01-03"], "summary": "按用户要求改为突然定住"}]
}
```

- `locks` 四项（model、aspectRatio、style、assets）在 N01 合并成一个问题一次问清，之后不再问；model 锁死为 `Seedance 2.5`（confirmed，不询问），改画幅、风格或资产时更新这里即可。无资产也写明，不留空。`style` 三选一：海外真人剧 / 国内真人剧 / 国内动漫剧，涵盖原视觉基调、灯光效果与音频能力。`spatialAnchors` 在每个新场景首次出现时建立，后续同场景段引用，可选字段（无场景图项目可省略）。
- **`workflowState`**（新增）：工作流状态机，跟踪当前阶段、已完成阶段、已完成检查点、检查点结果。每次对话开始时检查此字段，确保前置条件满足。
- 字段 `fields` 必有 duration、dramaticFocus、performance、blocking、camera、dialogueSound、lighting、startState、endState；humanMark、notes 可选。

**字段名与主表列的映射**（写回 JSON 时必须用左列的字段名，脚本按此校验）：

| JSON 字段名 | 对应主表列 | 对应 N06 格式标准章节 |
|---|---|---|
| `duration` | 时长 | — |
| `dramaticFocus` | 剧情动作/观察重点 | 四、时序动作与摄影 |
| `performance` | 表演 | 五、表演任务（含五要素+微表情） |
| `blocking` | 调度 | 三、空间布局（人物位置/朝向/移动） |
| `camera` | 机位构图 | 四、时序动作与摄影（景别/焦距/运镜） |
| `dialogueSound` | 对白/声音 | 八、音频要求 |
| `lighting` | 灯光 | 七、布光 |
| `startState` | 起始状态 | — |
| `endState` | 结束状态 | — |

`dramaticFocus` 不是 "dramatic_focus"，`dialogueSound` 不是 "dialogue_sound"——脚本区分大小写，写错字段名会被当作未知字段报错。
- `source`：system / human / specialist / reviewer。`status` 省略即 active；pending、conflict 必须在 `note` 写原因；`deleted` 只用于镜头级 `"deleted": true`，保留行不恢复。
- `lock`：省略即 none；intent 必须带 `intent`（人工确定了什么）；exact 为逐字保留。规则见 01。
- 拆镜子镜带 `parentShotId`，各子镜起止状态独立写，不复制父镜。
- `assets` 的 `anchor`（Prompt 锚点）与 `states`（持续状态变化）为可选字段，命名与记录规则见 01「资产锁」。脚本目前不校验这两项，一致性靠 08 连续性质量门。
- 镜头可选 `breakable: true`，表示这一镜之前是容量超限时的好断点；`continuous` 镜头不能标，标注标准见 15。聚合出的段若带 `fallbackBreak: true`，说明超限时没找到可断点、是机械断开的，需要人工复核。
- `changelog` 每次修订一行：日期、涉及镜头、一句话原因。不记字段级前后值。

## 2. 命令

```sh
# 基础命令
python3 scripts/storyboard.py check         分镜.json      # 结构 + 列出待定/冲突
python3 scripts/storyboard.py aggregate     分镜.json      # 只看聚合结果
python3 scripts/storyboard.py aggregate     分镜.json --write
python3 scripts/storyboard.py compile-ready 分镜.json      # 编译前唯一闸门
python3 scripts/storyboard.py assemble      分镜.json 整集Prompt.md
python3 scripts/storyboard.py migrate       旧V3.json 新分镜.json           # 旧多版本文件转换

# 工作流状态管理命令（新增）
python3 scripts/storyboard.py workflow-status      分镜.json                    # 查看当前工作流状态
python3 scripts/storyboard.py update-phase         分镜.json <phase>            # 进入某个阶段
python3 scripts/storyboard.py complete-phase       分镜.json <phase>            # 标记阶段完成
python3 scripts/storyboard.py record-checkpoint    分镜.json <checkpoint_id> <passed/failed> [notes]
python3 scripts/storyboard.py check-phase          分镜.json <phase>            # 检查是否可以进入某个阶段
```

**工作流状态管理使用场景**：

1. **每次对话开始时**，先执行 `workflow-status` 查看当前状态：
   ```sh
   python3 scripts/storyboard.py workflow-status 分镜.json
   ```
   输出示例：
   ```
   当前阶段：N05
   已完成阶段：N01, N02, N03, N04
   已完成检查点：1 / 10
   
   当前阶段待完成检查点 (2):
     - N05 时长回路 【阻塞】
       逐镜计算台词实际时长，确认台词时长 ≤ 镜头时长 + 1秒容差
     - N05.5 拆镜复查 【阻塞】
       所有镜头通过 SPL-U01~U05 和 SPL-D04~D06
   
   ✗ 以下阻塞性检查点未通过：N05 时长回路、N05.5 拆镜复查
   ```

2. **完成阶段后**，标记阶段完成：
   ```sh
   python3 scripts/storyboard.py complete-phase 分镜.json N05
   ```

3. **通过检查点后**，记录检查点结果：
   ```sh
   python3 scripts/storyboard.py record-checkpoint 分镜.json N05-timing-loop passed "所有镜头台词时长验证通过"
   ```

4. **进入下一阶段前**，检查前置条件：
   ```sh
   python3 scripts/storyboard.py check-phase 分镜.json N06
   ```
   输出示例（未满足）：
   ```
   ✗ 进入 N06 的前置条件未满足：
     - 检查点 N05 时长回路：逐镜计算台词实际时长，确认台词时长 ≤ 镜头时长 + 1秒容差
     - 检查点 N05.5 拆镜复查：所有镜头通过 SPL-U01~U05 和 SPL-D04~D06
   ```

`aggregate --write` 重算 `generationSegments`：镜头组成没变的段保留原 title/prompt，变了的段 prompt 清空，只重写这些段。

## 3. 编译前闸门

`compile-ready` 不过不编译、不拼装。它检查：

1. 结构无错，无 pending/conflict，必填字段不空、不写"待定"。
2. `locks` 四项都是 confirmed 且有值（model 恒为 Seedance 2.5；style 为三选项之一）。
3. 按当前镜头重新聚合，与已存 `generationSegments` 的镜头划分一致（防改了镜头没重聚合）。
4. 段长 4–30 秒，段内 ≤8 窗，单窗按 ≥1.5 秒生成；`inCut` 齐全。
5. 三类状态交接：段边界首尾可交接、相邻镜起始状态不重复、非末镜不宣告本集结束。
6. 每段 `prompt` 非空。

用户说"出 Prompt / 编译"就是授权，不另写授权文件。流程：`compile-ready` 通过 → 按 06 写各段 prompt 存回 JSON → 再跑一次 `compile-ready` → `assemble` 生成整集 Prompt。

### 报错对照与回退位置

`compile-ready` 每行以 `✗` 开头，末行为 `N 项未通过，不能编译`；全过时只输出 `✓ 可以编译`。有结构错误时只报结构和未决项，其余检查不跑，先修结构再重跑。

| 报错前缀与示例 | 含义 | 回到哪里修 |
|---|---|---|
| `结构：S01-04 缺字段 lighting` | 必填字段缺失、ID 重复、`inCut`/`viewMode`/`source`/`lock` 取值非法 | 补齐 JSON 字段 |
| `结构：S01-07 是 continuous，不能标 breakable` | 连续运镜中间标了可断点 | 15「标出可断点」，移到静止节拍上 |
| `结构：S02-03/camera lock=intent 但没有记录人工意图 intent` | 有意图锁却没写人工定了什么 | 01，补 `intent` |
| `未决：S01-05/blocking pending：…` | 字段为 pending/conflict，或必填字段为空、写着"待定" | 对话里请用户裁决 |
| `锁定项 style 未确认…` | 四项锁有一项不是 confirmed 或值为空 | N01，补问缺的那一项 |
| `缺 inCut：S01-09` | 镜头没有切点性质，聚合按 hard 兜底 | 05「拆镜时同步判定生成属性」 |
| `聚合：S01-01 起：段总长 3.0s < 4s` | 段太短 | 05，查 `hard` 是否标错、时长是否估短；不跨真实 hard 并段 |
| `聚合：S02-01 起：段总长 32.0s > 30s` | 段太长且无法断开 | 15「标出可断点」，在静止节拍上补 `breakable` |
| `聚合：S01-06 → S01-07：段边界缺少起止状态` | 段边界一侧起止状态为空 | 05「状态交接」 |
| `聚合：S01-06 → S01-07：段边界首尾状态完全相同…` | 状态没随拆镜重新分配 | 15「人工拆镜的内容分配契约」 |
| `聚合：正反打子镜起止状态过于相似` | 正反打/对话拆镜时，子镜状态描述停留在同一动作节点 | 见下方「正反打拆镜的状态区分」 |
| `聚合：S01-06 已宣告「…完成」，下一段 S01-07 却从「准备…」重启` | 上段说已结束，下段又从头开始，动作倒退 | 改下段首镜起始状态，或用"继续/随即/紧接着"承接 |
| `聚合：S01-03 起 3 镜共用同一起始状态…` | 相邻镜头起始状态复制粘贴 | 逐镜重写起始状态 |
| `聚合：S01-05 不是末镜却宣告本集结束…` | 父镜结束状态被复制给了非末子镜 | 父镜结束状态只给最后一个子镜 |
| `已存生成段与当前镜头不一致…` | 改了镜头没重聚合 | `aggregate --write`，重写被清空的段 Prompt |
| `GEN03 缺段 Prompt` | 该段尚未写 Prompt | 按 06 写该段 |

### 正反打拆镜的状态区分

把一个双人对话镜头拆成正反打子镜时，相邻子镜的起止状态必须区分，不能停留在同一动作节点。常见错误是三镜都写「等待回应」或把父镜的状态文字直接复制给每个子镜。正确做法：

| 子镜 | 起始状态 | 结束状态 |
|-----|---------|---------|
| A开口 | A看向B，准备说话 | A说完第一句，停顿等回应 |
| B应答 | B听到A的问题，先抬眼 | B说完，嘴角落回，等下一句 |
| A继续 | A维持着笑，听完B的话 | A手收回，转身离开 |

区分原则：每一个子镜的起始状态描述的是「上一镜结束时留下了什么」，结束状态描述的是「这一镜完成后交给下一镜的是什么」。两者不应相同，也不应是同一动作节点的重复措辞。

脚本只做文本层面的检查，不判断"上一镜在门口、下一镜在桌旁"这类语义断裂，这部分靠 08 的连续性质量门。`fallbackBreak` 与 ≥24 秒的段在 `aggregate` 输出里标 `★需人工复核`，不会让 `compile-ready` 失败，但编译前仍要在对话里说明。

## 4. 对话式修订承接

审阅修订全程走对话，不导出 Excel。用户给出镜头 ID + 问题 + 方向后：

1. 改动按 01 记为 `source: human`；执行字段默认 `lock: intent` 并写清人工确定了什么，用户明说"别动"才 exact。
2. 涉及拆镜先补 parentShotId、分配动作与原台词；删除镜头标 `deleted: true` 保留行，不猜。
3. 按 N08 只丰富被改和受牵连的镜头，追加一条 changelog。

## 5. 单点独立契约

单点会诊/强化不用上面的分镜 JSON，使用 `schemas/single_point.schema.json` 和 `scripts/validate_single_point.py`。校验由 `scripts/mini_schema.py`（标准库实现的 JSON Schema 子集）完成，**无需 jsonschema、无需建虚拟环境**，直接用系统 `python3`：

```sh
python3 scripts/validate_single_point.py 单点.json
```

必填 mode: single_point、action: advice|enrich、domains（performance/camera/lighting 并集）、scope（稳定 ID）、baseline/baselineHash、result、updates。baseline/result 包含 kind: storyboard|script、title、columns（key/label）、items（id/fields 及原元数据）。保留原表头显示，明确字段映射，不猜未知列。

cell 包含 value、source（input/unknown/human/professional）、status（active/pending/conflict/deleted）、lockMode（none/intent/exact）；intent 必有真实原值和 constraints。混合字段内的原台词/事实用 protectedText 字符串数组保护原片段。

updates 必须覆盖每个 scope × domain，逐项 id/domain/result/proposal/reason/reviewEvidence/preservesIntent/attachments。result 为 enriched、unchanged、pending、conflict、advice、annotation；attachments 仅 professional_note、dialogue_delivery（表演）、interface_issue。

原 ID、数量/顺序、行元数据、未选字段、项目/表头完全不变。advice 不改主字段；pending/conflict 保留当前值并显示方案、状态与理由；enriched 必须主字段实际更新。exact 替换须用户专门授权。默认一张任务表，不造版本、资产页、总览或 Prompt；新输出不覆盖输入或已有文件。回并整集分镜须另获授权，按第 4 节合并。
