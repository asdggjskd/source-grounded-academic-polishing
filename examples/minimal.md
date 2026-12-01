# 最小调用示例（合成数据，非正式案例结果）

本例仅演示输入、调用、输出和审校流程。所有文字均为合成示例，不代表任何真实论文、实验或平台分数。

## 输入

`/input/case.json`：

```json
{
  "case_id": "synthetic-polish-001",
  "output_contract": {
    "case_id": "string",
    "polished_text": "string",
    "status": "string",
    "sources": "array",
    "uncertainty": "array",
    "change_records": "array"
  }
}
```

`/input/task.md`：

```text
将下列中文摘要句润色为英文期刊摘要。术语表：选择性 = selectivity；界面电子转移 = interfacial electron transfer。保留数据、可能性限定、引用和图号。
原句：催化剂 A 将选择性从 72% 提高至 81%（图 2），这可能是由于界面电子转移加快 [3]。
```

## 调用方式

将上述文件作为实际输入，要求加载本 Skill 的 Agent：“按 task.md 和 case.json 完成润色，并在输出目录保存主稿、逐句修改记录及 result.json。”非平台环境将 `/input` 替换为实际输入目录，并将 `/app/work`、`/app/output` 分别替换为实际可写工作目录和输出目录；`<skill-root>` 替换为当前加载的 Skill 目录。

## 示意输出

`polished.md`：

```text
Catalyst A increased the selectivity from 72% to 81% (Fig. 2), potentially by accelerating interfacial electron transfer [3].
```

`terminology.md`：

| concept | source_preferred | target_preferred | abbreviation | first_occurrence | variants_unified | source_ref | status |
|---|---|---|---|---|---|---|---|
| 选择性 | 选择性 | selectivity |  | S001 | 无 | task.md／术语表 | confirmed |
| 界面电子转移 | 界面电子转移 | interfacial electron transfer |  | S001 | 无 | task.md／术语表 | confirmed |

`result.json`：

```json
{
  "case_id": "synthetic-polish-001",
  "polished_text": "Catalyst A increased the selectivity from 72% to 81% (Fig. 2), potentially by accelerating interfacial electron transfer [3].",
  "status": "success",
  "sources": [
    {"source_id": "task", "path": "/input/task.md", "locator": "术语表及原句／S001", "used_for": "source sentence and terminology"}
  ],
  "uncertainty": [],
  "change_records": [
    {
      "segment_id": "S001",
      "original": "催化剂 A 将选择性从 72% 提高至 81%（图 2），这可能是由于界面电子转移加快 [3]。",
      "revised": "Catalyst A increased the selectivity from 72% to 81% (Fig. 2), potentially by accelerating interfacial electron transfer [3].",
      "change_type": ["translation", "register"],
      "reason": "按英文摘要习惯重组主语与机制状语；potentially 保留原文的可能性，未将机制解释为已证实因果。",
      "source_refs": [{"path": "/input/task.md", "locator": "原句／S001"}],
      "invariants_checked": ["numbers", "figure_reference", "citation", "hedge", "causal_strength", "terminology"],
      "human_confirmation": null
    }
  ]
}
```

## 可选表面检查

先把上述原句和英文句分别保存为 UTF-8 的 `/app/work/before.txt` 与 `/app/work/after.txt`，再运行：

```bash
python3 <skill-root>/scripts/invariant_audit.py --before /app/work/before.txt --after /app/work/after.txt --output /app/work/invariant-audit.json
```

本例预期 `status="pass"`，因为检查器支持的数字、引用及图号规范形式一致。该结果不替代对 `potentially`、术语译法和因果强度的语义回读。若把 `81%` 误写为 `82%` 或删除 `[3]`，检查器应返回 `review_required` 并以退出码 `2` 提示复核。

## 邻近非触发检查

请求“什么是界面电子转移？”属于内容问答，不应加载本 Skill 擅自生成润色稿；请求“润色下面这段摘要，并逐句说明修改”才属于触发场景。
