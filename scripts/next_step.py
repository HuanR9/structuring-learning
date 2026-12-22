#!/usr/bin/env python3
"""next_step.py — 续学恢复与复习队列前置计算脚本。

用法:
  next_step.py <学习目录或工作区根目录> [--today YYYY-MM-DD] [--json]

功能:
- 解析单个学习目录或扫描工作区 learning/ 下的活动学习目录（跳过 archive/）
- 锚定今天日期（默认 date.today()，可用 --today 覆盖）
- 汇总 roadmap.md 进度与 profile.md 关键字段（不因 review_due 到期而降级 ✅ 模块）
- 扫描到期复习卡片并按优先级与负荷上限拆分执行队列/顺延队列（严格不读取、不输出“答案要点”）
- 按 today 计算复习后下次日期及顺延模块的错峰建议日期
- 提取进行中（🔵）模块的课程进度光标，或给出下一可开始模块（🔲）
"""
import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_structure as vs  # noqa: E402

STAGE_INTERVAL_DAYS = {1: 3, 2: 7, 3: 14}
SAFETY_KEYWORDS = ("安全关键", "安全", "生产", "死锁", "pitr", "红线", "高风险")
CARD_FIELD_MAP = {
    "状态": "status",
    "预计用时": "estimated_minutes_raw",
    "上下文": "context",
    "提示问题": "prompt",
    "回链": "backlink",
}
CURSOR_FIELDS = ("当前课次", "当前环节", "下一步", "未解决问题")
PROFILE_SUMMARY_FIELDS = (
    "goal_entry",
    "domain",
    "subdomain",
    "target_role",
    "study_language",
    "software_product",
    "goal_level",
    "lesson_pacing",
    "review_session_limit",
)
TOP_BULLET_KV = re.compile(
    r"^\s{0,1}[-*]\s+(?:\*\*)?([^*：:\n]{1,30}?)(?:\*\*)?\s*[：:]\s*(.*)$"
)


def parse_today(raw: Optional[str]) -> date:
    if raw is None:
        return date.today()
    if not vs.valid_date(raw):
        raise ValueError(f"无效的 --today 日期格式 '{raw}'（应为 YYYY-MM-DD）")
    return date.fromisoformat(raw.strip())


def extract_profile_summary(fm: Dict[str, str]) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    for field in PROFILE_SUMMARY_FIELDS:
        val = fm.get(field)
        summary[field] = None if vs.is_null(val) else val.strip()
    if "original_goal" in fm and not vs.is_null(fm["original_goal"]):
        summary["original_goal"] = fm["original_goal"].strip()
    return summary


def parse_roadmap(path: Path) -> Tuple[Optional[Dict[str, str]], List[Dict[str, Any]], List[str]]:
    text = path.read_text(encoding="utf-8")
    fm = vs.parse_frontmatter(text)
    if fm is None:
        return None, [], []

    warnings: List[str] = []
    module_tables = [t for t in vs.iter_tables(text) if len(t[1]) == 6 and t[1][0].strip() == "#"]
    if not module_tables:
        warnings.append("roadmap.md: 未找到标准 6 列模块表（# / 模块 / 前置 / 状态 / 掌握证据 / 笔记）")
        return fm, [], warnings

    modules: List[Dict[str, Any]] = []
    for _, _, table_rows in module_tables:
        for _, cells in table_rows:
            if len(cells) != 6 or not cells[0].strip().isdigit():
                continue
            number = int(cells[0].strip())
            title = cells[1].strip()
            deps: List[int] = []
            if not vs.is_placeholder(cells[2]):
                deps, _ = vs.parse_dependencies(cells[2])
            glyph = vs.roadmap_glyph(cells[3])
            evidence = cells[4].strip()
            note = None if "<" in cells[5] else vs.parse_note_link(cells[5])
            modules.append(
                {
                    "number": number,
                    "title": title,
                    "dependencies": deps,
                    "status": glyph,
                    "evidence": evidence,
                    "note": note,
                }
            )
    return fm, modules, warnings


def parse_review_session_limit(raw: Optional[str]) -> Dict[str, Any]:
    max_cards, max_minutes, max_modules = 3, 20, 2
    if raw is None or vs.is_not_applicable(raw):
        return {
            "max_cards": max_cards,
            "max_minutes": max_minutes,
            "max_modules": max_modules,
            "source": "default",
        }

    cards_m = re.search(r"(\d+)\s*(?:张卡?|张|个?卡|cards?)", raw, re.I)
    mins_m = re.search(r"(\d+)\s*(?:分钟|分|mins?|minutes?)", raw, re.I)
    mods_m = re.search(r"(\d+)\s*(?:个?(?:来源)?模块|modules?)", raw, re.I)

    matched = False
    if cards_m and int(cards_m.group(1)) > 0:
        max_cards = int(cards_m.group(1))
        matched = True
    if mins_m and int(mins_m.group(1)) > 0:
        max_minutes = int(mins_m.group(1))
        matched = True
    if mods_m and int(mods_m.group(1)) > 0:
        max_modules = int(mods_m.group(1))
        matched = True

    if not matched and re.fullmatch(r"\d+", raw.strip()) and int(raw.strip()) > 0:
        max_cards = int(raw.strip())
        matched = True

    return {
        "max_cards": max_cards,
        "max_minutes": max_minutes,
        "max_modules": max_modules,
        "source": "profile" if matched else "default",
    }


def extract_section_lines(text: str, heading_title: str) -> List[str]:
    lines = text.splitlines()
    in_fence = False
    collecting = False
    collected: List[str] = []
    target_h2 = re.compile(rf"^##\s+{re.escape(heading_title)}\s*$")
    any_h2 = re.compile(r"^##(?!#)\s+")

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            if collecting:
                collected.append(line)
            continue
        if not in_fence:
            if not collecting:
                if target_h2.match(stripped):
                    collecting = True
                continue
            if any_h2.match(stripped):
                break
        if collecting:
            collected.append(line)
    return collected


def is_secret_answer_key(key: str) -> bool:
    low = key.strip().lower()
    return ("答案" in key) or low in {"answer", "answers", "solution", "rubric"} or key.strip() in {"判定标准", "判断标准"}


def parse_estimated_minutes(raw: str) -> int:
    if not raw or vs.is_template_placeholder(raw):
        return 5
    m = re.search(r"\d+", raw)
    if not m:
        return 5
    val = int(m.group(0))
    return val if val > 0 else 5


def classify_card_priority(status: str, safety_critical: bool) -> int:
    if "需补测" in status or "⚠️" in status or "⚠" in status:
        return 0
    if safety_critical:
        return 1
    if "顺延" in status or "⏳" in status:
        return 2
    return 3


def parse_review_cards(note_text: str) -> List[Dict[str, Any]]:
    section_lines = extract_section_lines(note_text, "复习卡片")
    if not section_lines:
        return []

    subsections: List[Tuple[str, List[str]]] = []
    current_title: Optional[str] = None
    current_lines: List[str] = []
    in_fence = False

    for line in section_lines:
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            if current_title is not None:
                current_lines.append(line)
            continue
        if not in_fence:
            m = re.match(r"^###\s+(.+?)\s*$", stripped)
            if m:
                if current_title is not None:
                    subsections.append((current_title, current_lines))
                current_title = m.group(1).strip()
                current_lines = []
                continue
        if current_title is not None:
            current_lines.append(line)

    if current_title is not None:
        subsections.append((current_title, current_lines))

    cards: List[Dict[str, Any]] = []
    for card_idx, (title, sub_lines) in enumerate(subsections):
        if vs.is_template_placeholder(title):
            continue

        # Anti-spoiler: never retain answer key text in memory or output structures.
        fields: Dict[str, List[str]] = {}
        active_field: Optional[str] = None
        sub_fence = False

        for line in sub_lines:
            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                sub_fence = not sub_fence
                if active_field and active_field != "__SECRET__":
                    fields.setdefault(active_field, []).append(line.rstrip())
                continue
            if not sub_fence:
                kv = TOP_BULLET_KV.match(line)
                if kv:
                    key = kv.group(1).strip()
                    val = kv.group(2).strip()
                    if is_secret_answer_key(key):
                        active_field = "__SECRET__"
                        continue
                    mapped = CARD_FIELD_MAP.get(key)
                    if mapped:
                        active_field = mapped
                        fields[mapped] = [val] if val else []
                    else:
                        active_field = None
                    continue
            if active_field and active_field != "__SECRET__":
                if stripped or fields.get(active_field):
                    fields.setdefault(active_field, []).append(line.rstrip())

        def join_field(name: str) -> str:
            parts = fields.get(name, [])
            while parts and not parts[-1].strip():
                parts.pop()
            return "\n".join(parts).strip()

        status = join_field("status") or "待测"
        if "已通过" in status:
            continue

        est_minutes = parse_estimated_minutes(join_field("estimated_minutes_raw"))
        context = join_field("context")
        prompt = join_field("prompt")
        backlink = join_field("backlink")
        combined_lower = f"{title}\n{context}\n{prompt}".lower()
        safety_critical = any(kw in combined_lower for kw in SAFETY_KEYWORDS)
        priority = classify_card_priority(status, safety_critical)

        cards.append(
            {
                "card_index": card_idx,
                "title": title,
                "status": status,
                "estimated_minutes": est_minutes,
                "context": context,
                "prompt": prompt,
                "backlink": backlink,
                "safety_critical": safety_critical,
                "priority": priority,
            }
        )
    return cards


def parse_lesson_cursor(note_text: str) -> Dict[str, Optional[str]]:
    section_lines = extract_section_lines(note_text, "课程进度")
    fields: Dict[str, List[str]] = {}
    active_key: Optional[str] = None
    in_fence = False

    for line in section_lines:
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            if active_key:
                fields.setdefault(active_key, []).append(line.rstrip())
            continue
        if not in_fence:
            kv = TOP_BULLET_KV.match(line)
            if kv:
                key = kv.group(1).strip()
                val = kv.group(2).strip()
                if key in CURSOR_FIELDS:
                    active_key = key
                    fields[key] = [val] if val else []
                else:
                    active_key = None
                continue
        if active_key and (stripped or fields.get(active_key)):
            fields.setdefault(active_key, []).append(line.rstrip())

    cursor: Dict[str, Optional[str]] = {}
    for key in CURSOR_FIELDS:
        parts = fields.get(key, [])
        while parts and not parts[-1].strip():
            parts.pop()
        text = "\n".join(parts).strip()
        cursor[key] = text if text else None
    return cursor


def collect_note_entries(learning_dir: Path, modules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    seen: set = set()
    by_number = {m["number"]: m for m in modules}

    for mod in modules:
        rel = mod.get("note")
        if not rel or rel in seen:
            continue
        path = learning_dir / rel
        if path.is_file():
            seen.add(rel)
            entries.append(
                {
                    "relpath": rel,
                    "path": path,
                    "module_number": mod["number"],
                    "module_title": mod["title"],
                }
            )

    notes_dir = learning_dir / "notes"
    if notes_dir.is_dir():
        for path in sorted(notes_dir.glob("*.md")):
            rel = path.relative_to(learning_dir).as_posix()
            if rel in seen:
                continue
            seen.add(rel)
            m_num = re.match(r"^(\d+)-", path.name)
            mod_num = int(m_num.group(1)) if m_num else None
            mod_title = by_number[mod_num]["title"] if (mod_num in by_number) else path.stem
            entries.append(
                {
                    "relpath": rel,
                    "path": path,
                    "module_number": mod_num,
                    "module_title": mod_title,
                }
            )
    return entries


def compute_post_pass_schedule(
    stage_raw: Optional[str], today: date
) -> Tuple[int, str, Optional[int], Optional[str], str, Optional[str]]:
    warning = None
    if stage_raw and stage_raw.strip() in {"1", "2", "3", "4"}:
        stage = int(stage_raw.strip())
    else:
        stage = 1
        if stage_raw and not vs.is_null(stage_raw):
            warning = f"异常 review_stage='{stage_raw}'，按阶段 1（R1）计算复盘间隔"
    retry_min_due = (today + timedelta(days=1)).isoformat()
    if stage in STAGE_INTERVAL_DAYS:
        next_stage = stage + 1
        next_status = "done"
        next_due = (today + timedelta(days=STAGE_INTERVAL_DAYS[stage])).isoformat()
    else:
        next_stage = None
        next_status = "mastered"
        next_due = None
    return stage, next_status, next_stage, next_due, retry_min_due, warning


def summarize_progress(modules: List[Dict[str, Any]]) -> Dict[str, Any]:
    counts = {glyph: 0 for glyph in vs.ROADMAP_STATUSES}
    for mod in modules:
        g = mod.get("status")
        if g in counts:
            counts[g] += 1
    total = len(modules)
    completed = counts["✅"]
    return {
        "counts": counts,
        "completed": completed,
        "in_progress": counts["🔵"],
        "needs_review": counts["⚠️"],
        "planned": counts["🔲"],
        "skipped": counts["⏭️"],
        "total": total,
        "summary": f"✅{completed}/{total}",
    }


def analyze_learning_dir(learning_dir: Path, today: date) -> Dict[str, Any]:
    profile_path = learning_dir / "profile.md"
    roadmap_path = learning_dir / "roadmap.md"

    profile_text = profile_path.read_text(encoding="utf-8")
    profile_fm = vs.parse_frontmatter(profile_text)
    if profile_fm is None:
        raise ValueError(f"无法解析 YAML frontmatter: {profile_path}")

    roadmap_fm, modules, warnings = parse_roadmap(roadmap_path)
    if roadmap_fm is None:
        raise ValueError(f"无法解析 YAML frontmatter: {roadmap_path}")

    profile = extract_profile_summary(profile_fm)
    progress = summarize_progress(modules)
    limits = parse_review_session_limit(profile.get("review_session_limit"))

    note_entries = collect_note_entries(learning_dir, modules)
    due_cards: List[Dict[str, Any]] = []
    upcoming_reviews: List[Dict[str, Any]] = []
    module_meta_by_note: Dict[str, Dict[str, Any]] = {}

    for entry in note_entries:
        rel = entry["relpath"]
        text = entry["path"].read_text(encoding="utf-8")
        fm = vs.parse_frontmatter(text)
        if fm is None:
            warnings.append(f"{rel}: 缺少或无法解析 YAML frontmatter，已跳过")
            continue

        note_status = (fm.get("status") or "").strip()
        if note_status not in ("done", "review"):
            continue

        due_raw = fm.get("review_due")
        due_dt: Optional[date] = None
        if not vs.is_null(due_raw):
            if vs.valid_date(due_raw):
                due_dt = date.fromisoformat(due_raw.strip())
            else:
                warnings.append(f"{rel}: 计划复习日期格式无效 '{due_raw}'")

        is_due = (due_dt is not None and due_dt <= today) or (note_status == "review" and due_dt is None)
        if not is_due:
            if due_dt is not None:
                upcoming_reviews.append(
                    {
                        "module_number": entry["module_number"],
                        "module_title": entry["module_title"],
                        "note_path": rel,
                        "review_due": due_dt.isoformat(),
                        "review_stage": fm.get("review_stage"),
                    }
                )
            continue

        mod_num = entry["module_number"]
        mod_title = entry["module_title"]
        stage_raw = fm.get("review_stage")
        module_meta_by_note[rel] = {
            "module_number": mod_num,
            "module_title": mod_title,
            "note_path": rel,
            "current_status": note_status,
            "current_review_due": due_dt.isoformat() if due_dt else None,
            "current_last_reviewed": None if vs.is_null(fm.get("last_reviewed")) else fm.get("last_reviewed"),
            "stage_raw": stage_raw,
        }

        cards = parse_review_cards(text)
        if not cards:
            warnings.append(f"{rel}: 已到计划复习日期，但 `## 复习卡片` 中无待测卡片（请补卡或核对状态）")
            continue

        for card in cards:
            due_cards.append(
                {
                    "module_number": mod_num,
                    "module_title": mod_title,
                    "note_path": rel,
                    "note_status": note_status,
                    "review_due": due_dt.isoformat() if due_dt else None,
                    "review_stage": int(stage_raw) if (stage_raw and stage_raw.strip() in {"1", "2", "3", "4"}) else None,
                    "_sort_due": (0, date.min) if due_dt is None else (1, due_dt),
                    "_sort_mod": (0, mod_num) if mod_num is not None else (1, 0),
                    **card,
                }
            )

    due_cards.sort(
        key=lambda c: (
            c["priority"],
            c["_sort_due"],
            c["_sort_mod"],
            c["note_path"],
            c["card_index"],
        )
    )
    for c in due_cards:
        c.pop("_sort_due", None)
        c.pop("_sort_mod", None)

    selected_queue: List[Dict[str, Any]] = []
    deferred_queue: List[Dict[str, Any]] = []
    used_minutes = 0
    selected_mods_set: set = set()

    for card in due_cards:
        mod_key = card["note_path"]
        mins = card["estimated_minutes"]
        fits_cards = len(selected_queue) + 1 <= limits["max_cards"]
        fits_modules = (mod_key in selected_mods_set) or (len(selected_mods_set) + 1 <= limits["max_modules"])
        fits_minutes = (len(selected_queue) == 0) or (used_minutes + mins <= limits["max_minutes"])

        if fits_cards and fits_modules and fits_minutes:
            selected_queue.append(card)
            used_minutes += mins
            selected_mods_set.add(mod_key)
        else:
            deferred_queue.append(card)

    deferred_mods_set = {c["note_path"] for c in deferred_queue}
    selected_mod_order: List[str] = []
    for c in selected_queue:
        if c["note_path"] not in selected_mod_order:
            selected_mod_order.append(c["note_path"])

    selected_module_schedules: List[Dict[str, Any]] = []
    for mod_key in selected_mod_order:
        meta = module_meta_by_note[mod_key]
        cur_stage, next_status, next_stage, next_due, retry_min_due, stage_warn = compute_post_pass_schedule(
            meta["stage_raw"], today
        )
        if stage_warn:
            warnings.append(f"{mod_key}: {stage_warn}")
        has_deferred = mod_key in deferred_mods_set
        selected_module_schedules.append(
            {
                "module_number": meta["module_number"],
                "module_title": meta["module_title"],
                "note_path": mod_key,
                "current_status": meta["current_status"],
                "current_stage": cur_stage,
                "current_last_reviewed": meta["current_last_reviewed"],
                "next_last_reviewed": today.isoformat(),
                "next_status": next_status,
                "next_stage": next_stage,
                "next_review_due": next_due,
                "retry_min_review_due": retry_min_due,
                "has_deferred_cards": has_deferred,
                "partial_defer_review_due": retry_min_due if has_deferred else None,
            }
        )

    deferred_only_order: List[str] = []
    for c in deferred_queue:
        mod_key = c["note_path"]
        if mod_key not in selected_mods_set and mod_key not in deferred_only_order:
            deferred_only_order.append(mod_key)

    deferred_module_schedules: List[Dict[str, Any]] = []
    for offset, mod_key in enumerate(deferred_only_order, start=1):
        meta = module_meta_by_note[mod_key]
        deferred_module_schedules.append(
            {
                "module_number": meta["module_number"],
                "module_title": meta["module_title"],
                "note_path": mod_key,
                "current_status": meta["current_status"],
                "current_review_due": meta["current_review_due"],
                "suggested_review_due": (today + timedelta(days=offset)).isoformat(),
                "reason": "因容量顺延",
            }
        )

    # Active lesson cursor: all 🔵 modules, or first eligible 🔲 module
    status_by_num = {m["number"]: m["status"] for m in modules}
    note_by_path = {e["relpath"]: e["path"] for e in note_entries}
    active_lessons: List[Dict[str, Any]] = []

    for mod in modules:
        if mod["status"] != "🔵":
            continue
        rel = mod.get("note")
        note_path = note_by_path.get(rel) if rel else None
        if note_path is None:
            for e in note_entries:
                if e["module_number"] == mod["number"]:
                    rel = e["relpath"]
                    note_path = e["path"]
                    break
        if note_path and note_path.is_file():
            cursor = parse_lesson_cursor(note_path.read_text(encoding="utf-8"))
            note_exists = True
        else:
            cursor = {k: None for k in CURSOR_FIELDS}
            note_exists = False
        active_lessons.append(
            {
                "module_number": mod["number"],
                "module_title": mod["title"],
                "note_path": rel,
                "note_exists": note_exists,
                "cursor": cursor,
            }
        )

    next_planned_module: Optional[Dict[str, Any]] = None
    if not active_lessons:
        for mod in modules:
            if mod["status"] != "🔲":
                continue
            deps = mod.get("dependencies", [])
            if all(status_by_num.get(d) in ("✅", "⏭️") for d in deps):
                next_planned_module = {
                    "module_number": mod["number"],
                    "module_title": mod["title"],
                    "dependencies": deps,
                    "note_path": mod.get("note"),
                    "evidence": mod.get("evidence"),
                }
                break

    upcoming_reviews.sort(key=lambda u: (u["review_due"], u["module_number"] or 999999))

    # Minimal recommended references and next action
    recommended_refs: List[str] = []
    if selected_queue:
        recommended_refs.append("references/core/review.md")
        if any(c["priority"] == 0 or c["note_status"] == "review" for c in selected_queue):
            recommended_refs.append("references/core/lesson-delivery.md")
        recommended_refs.append("references/core/state-schema.md")
        recommended_action = (
            f"优先处理本轮到期复习队列（{len(selected_queue)} 张卡 / 预计 {used_minutes} 分钟 / "
            f"涉及 {len(selected_mods_set)} 个模块）；除非用户明确要求跳过复习直接学新课，否则先完成本轮队列。"
        )
    elif active_lessons:
        recommended_refs.extend(
            ["references/core/lesson-delivery.md", "references/core/notes.md", "references/core/state-schema.md"]
        )
        first = active_lessons[0]
        next_step_hint = first["cursor"].get("下一步") or first["cursor"].get("当前环节") or "继续当前课次"
        recommended_action = f"无到期复习；继续进行中模块 #{first['module_number']} {first['module_title']}（{next_step_hint}）。"
    elif next_planned_module is not None:
        recommended_refs.extend(
            ["references/core/lesson-delivery.md", "references/core/notes.md", "references/core/state-schema.md"]
        )
        recommended_action = (
            f"无到期复习且无进行中模块；建议开启下一前置已满足的模块 "
            f"#{next_planned_module['module_number']} {next_planned_module['module_title']}（状态 🔲 → 🔵 并懒创建笔记）。"
        )
    elif progress["needs_review"] > 0 or progress["planned"] > 0:
        recommended_refs.extend(["references/core/review.md", "references/core/workflow.md"])
        recommended_action = "存在待处理复习模块或前置未满足的未开始模块，请核对前置状态并与用户确认。"
    elif upcoming_reviews:
        recommended_refs.append("references/core/review.md")
        recommended_action = (
            f"全部模块已完成（{progress['summary']}），今日无到期复习；"
            f"下一次计划复习日期为 {upcoming_reviews[0]['review_due']}。"
        )
    else:
        recommended_refs.append("references/core/review.md")
        recommended_action = f"全部模块已完成（{progress['summary']}），可进行里程碑复盘或确认是否归档/扩展路线。"

    if not selected_queue and (active_lessons or next_planned_module):
        if profile.get("goal_entry") == "language" or (
            profile.get("study_language") and not vs.is_not_applicable(profile.get("study_language"))
        ):
            if "references/core/language-and-localization.md" not in recommended_refs:
                recommended_refs.append("references/core/language-and-localization.md")
        if "primary_version" in profile_fm and not vs.is_not_applicable(profile_fm.get("primary_version")):
            if "references/core/versioned-learning.md" not in recommended_refs:
                recommended_refs.append("references/core/versioned-learning.md")

    return {
        "mode": "resume",
        "today": today.isoformat(),
        "learning_dir": str(learning_dir.resolve()),
        "slug": learning_dir.name,
        "profile": profile,
        "progress": progress,
        "review_limits": limits,
        "due_cards_total": len(due_cards),
        "selected_queue": selected_queue,
        "selected_summary": {
            "cards": len(selected_queue),
            "estimated_minutes": used_minutes,
            "modules": len(selected_mods_set),
        },
        "deferred_queue": deferred_queue,
        "selected_module_schedules": selected_module_schedules,
        "deferred_module_schedules": deferred_module_schedules,
        "active_lessons": active_lessons,
        "next_planned_module": next_planned_module,
        "upcoming_reviews": upcoming_reviews,
        "warnings": warnings,
        "recommended_references": recommended_refs,
        "recommended_action": recommended_action,
    }


def summarize_candidate(child: Path) -> Dict[str, Any]:
    profile_fm = vs.parse_frontmatter((child / "profile.md").read_text(encoding="utf-8"))
    roadmap_fm, modules, _ = parse_roadmap(child / "roadmap.md")
    if profile_fm is None or roadmap_fm is None:
        return {
            "slug": child.name,
            "path": str(child.resolve()),
            "parse_error": True,
        }
    profile = extract_profile_summary(profile_fm)
    progress = summarize_progress(modules)
    cand: Dict[str, Any] = {
        "slug": child.name,
        "path": str(child.resolve()),
        "goal_entry": profile.get("goal_entry"),
        "domain": profile.get("domain"),
        "subdomain": profile.get("subdomain"),
        "target_role": profile.get("target_role"),
        "study_language": profile.get("study_language"),
        "software_product": profile.get("software_product"),
        "goal_level": profile.get("goal_level"),
        "progress": progress,
    }
    if "original_goal" in profile:
        cand["original_goal"] = profile["original_goal"]
    return cand


def resolve_and_run(target: Path, today: date) -> Tuple[int, Dict[str, Any]]:
    if not target.is_dir():
        raise FileNotFoundError(f"目录不存在: {target}")

    has_profile = (target / "profile.md").exists()
    has_roadmap = (target / "roadmap.md").exists()

    if has_profile or has_roadmap:
        missing = [name for name in ("profile.md", "roadmap.md") if not (target / name).is_file()]
        if missing:
            raise FileNotFoundError(f"学习目录 {target} 缺少必需文件: {', '.join(missing)}")
        return 0, analyze_learning_dir(target, today)

    scan_root = target / "learning" if (target / "learning").is_dir() else target
    active_dirs: List[Path] = []
    for child in sorted(scan_root.iterdir(), key=lambda p: p.name):
        if not child.is_dir() or child.name == "archive" or child.name.startswith("."):
            continue
        if (child / "profile.md").is_file() and (child / "roadmap.md").is_file():
            active_dirs.append(child)

    if len(active_dirs) == 0:
        return 0, {
            "mode": "empty",
            "today": today.isoformat(),
            "target": str(target.resolve()),
            "scan_root": str(scan_root.resolve()),
            "active_dirs_count": 0,
            "candidates": [],
            "recommended_references": ["references/core/workflow.md"],
            "recommended_action": "未发现活动学习目录（已跳过 archive/），建议按 P0 流程启动新学习目标（加载 references/core/workflow.md）。",
        }

    if len(active_dirs) == 1:
        return 0, analyze_learning_dir(active_dirs[0], today)

    candidates = [summarize_candidate(child) for child in active_dirs]
    return 0, {
        "mode": "candidates",
        "today": today.isoformat(),
        "target": str(target.resolve()),
        "scan_root": str(scan_root.resolve()),
        "active_dirs_count": len(candidates),
        "candidates": candidates,
        "recommended_references": ["references/core/workflow.md"],
        "recommended_action": "发现多个活动学习目录，请结合用户目标匹配或请用户确认其一后再续学。",
    }


def format_text(payload: Dict[str, Any]) -> str:
    mode = payload["mode"]
    lines: List[str] = [f"今天日期: {payload['today']}"]

    if mode == "empty":
        lines.append(f"扫描目录: {payload['scan_root']}（活动目录: 0 个，已跳过 archive/）")
        lines.append(f"建议加载: {', '.join(payload['recommended_references'])}")
        lines.append(f"下一步建议: {payload['recommended_action']}")
        return "\n".join(lines)

    if mode == "candidates":
        lines.append(f"扫描目录: {payload['scan_root']}（活动目录: {payload['active_dirs_count']} 个，已跳过 archive/）")
        lines.append("候选学习目录:")
        for c in payload["candidates"]:
            if c.get("parse_error"):
                lines.append(f"- {c['slug']} ({c['path']}) | frontmatter 解析失败")
                continue
            parts = [f"slug={c['slug']}"]
            if c.get("goal_entry"):
                parts.append(f"goal_entry={c['goal_entry']}")
            if c.get("target_role") and not vs.is_not_applicable(c["target_role"]):
                parts.append(f"target_role={c['target_role']}")
            if c.get("study_language") and not vs.is_not_applicable(c["study_language"]):
                parts.append(f"study_language={c['study_language']}")
            if c.get("software_product") and not vs.is_not_applicable(c["software_product"]):
                parts.append(f"software_product={c['software_product']}")
            if c.get("domain") or c.get("subdomain"):
                parts.append(f"domain={c.get('domain') or '-'}/{c.get('subdomain') or '-'}")
            parts.append(f"进度={c['progress']['summary']}")
            if c.get("original_goal"):
                parts.append(f"原始目标={c['original_goal']}")
            lines.append("- " + " | ".join(parts))
        lines.append(f"建议加载: {', '.join(payload['recommended_references'])}")
        lines.append(f"下一步建议: {payload['recommended_action']}")
        return "\n".join(lines)

    # mode == "resume"
    p = payload["profile"]
    prog = payload["progress"]
    limits = payload["review_limits"]
    lines.append(f"学习目录: {payload['slug']} ({payload['learning_dir']})")

    profile_parts = []
    for key in (
        "goal_entry",
        "domain",
        "subdomain",
        "target_role",
        "study_language",
        "software_product",
        "goal_level",
        "lesson_pacing",
        "review_session_limit",
    ):
        val = p.get(key)
        if val is not None:
            profile_parts.append(f"{key}={val}")
    lines.append("档案摘要: " + " | ".join(profile_parts))
    if "original_goal" in p:
        lines.append(f"原始目标（冻结）: {p['original_goal']}")

    counts = prog["counts"]
    lines.append(
        f"路线进度: {prog['summary']}（✅ {counts['✅']} / 🔵 {counts['🔵']} / ⚠️ {counts['⚠️']} / 🔲 {counts['🔲']} / ⏭️ {counts['⏭️']}）"
    )

    lines.append(
        f"到期复习扫描: 共 {payload['due_cards_total']} 张待测卡 | 本轮上限: "
        f"{limits['max_cards']} 张卡 / {limits['max_minutes']} 分钟 / {limits['max_modules']} 个模块"
    )

    if payload["selected_queue"]:
        s_sum = payload["selected_summary"]
        lines.append(
            f"本轮建议复习队列（{s_sum['cards']} 张卡，预计 {s_sum['estimated_minutes']} 分钟，{s_sum['modules']} 个模块）:"
        )
        for idx, card in enumerate(payload["selected_queue"], start=1):
            flags = ["安全关键"] if card["safety_critical"] else []
            flag_str = f" [{', '.join(flags)}]" if flags else ""
            due_str = card["review_due"] or "未设（需补测/待定）"
            mod_prefix = f"#{card['module_number']} " if card["module_number"] is not None else ""
            lines.append(
                f"  {idx}. {mod_prefix}{card['module_title']} | 卡片: {card['title']}{flag_str} | "
                f"状态: {card['status']} | 预计: {card['estimated_minutes']} 分钟 | "
                f"计划复习日期(review_due): {due_str}"
            )
            if card["context"]:
                lines.append(f"     上下文: {card['context']}")
            if card["prompt"]:
                lines.append(f"     提示问题: {card['prompt']}")
            if card["backlink"]:
                lines.append(f"     回链: {card['backlink']}")

        lines.append(f"本轮通过后排期（均从今天 {payload['today']} 起算）:")
        for sched in payload["selected_module_schedules"]:
            mod_prefix = f"#{sched['module_number']} " if sched["module_number"] is not None else ""
            next_due_disp = sched["next_review_due"] if sched["next_review_due"] is not None else "null (mastered)"
            next_stage_disp = f"R{sched['next_stage']}" if sched["next_stage"] is not None else "mastered"
            extra = (
                f"；仍有顺延卡未测，完成其余卡前不推进阶段，剩余卡建议 {sched['partial_defer_review_due']} 起再测"
                if sched["has_deferred_cards"]
                else ""
            )
            lines.append(
                f"  - {mod_prefix}{sched['module_title']} ({sched['note_path']}): "
                f"R{sched['current_stage']} → {next_stage_disp}，通过后 review_due={next_due_disp}，"
                f"未通过重试不早于 {sched['retry_min_review_due']}{extra}"
            )

    if payload["deferred_queue"]:
        lines.append(f"因容量顺延队列（{len(payload['deferred_queue'])} 张卡）:")
        for card in payload["deferred_queue"]:
            due_str = card["review_due"] or "未设"
            mod_prefix = f"#{card['module_number']} " if card["module_number"] is not None else ""
            lines.append(
                f"  - {mod_prefix}{card['module_title']} | {card['title']} | 状态: {card['status']} | "
                f"原计划复习日期(review_due): {due_str} | 预计: {card['estimated_minutes']} 分钟"
            )
    if payload["deferred_module_schedules"]:
        lines.append(f"顺延模块错峰建议日期（从今天 {payload['today']} 起算）:")
        for sched in payload["deferred_module_schedules"]:
            mod_prefix = f"#{sched['module_number']} " if sched["module_number"] is not None else ""
            lines.append(
                f"  - {mod_prefix}{sched['module_title']} ({sched['note_path']}): "
                f"建议 review_due={sched['suggested_review_due']}（{sched['reason']}）"
            )

    if payload["active_lessons"]:
        lines.append("进行中模块课程光标（🔵）:")
        for lesson in payload["active_lessons"]:
            lines.append(
                f"  - #{lesson['module_number']} {lesson['module_title']} ({lesson['note_path'] or '无笔记链接'})"
            )
            if not lesson["note_exists"]:
                lines.append("    提示: 笔记文件尚不存在")
                continue
            c = lesson["cursor"]
            lines.append(f"    当前课次: {c.get('当前课次') or '未记录'}")
            lines.append(f"    当前环节: {c.get('当前环节') or '未记录'}")
            lines.append(f"    下一步: {c.get('下一步') or '未记录'}")
            lines.append(f"    未解决问题: {c.get('未解决问题') or '未记录'}")
    elif payload["next_planned_module"]:
        nxt = payload["next_planned_module"]
        deps = ", ".join(f"#{d}" for d in nxt["dependencies"]) if nxt["dependencies"] else "无"
        lines.append(
            f"下一可开启模块（🔲，前置已满足 [{deps}]）: "
            f"#{nxt['module_number']} {nxt['module_title']} ({nxt.get('note_path') or '待建笔记'})"
        )

    if payload["warnings"]:
        lines.append("注意事项:")
        for w in payload["warnings"]:
            lines.append(f"  - {w}")

    lines.append(f"建议加载参考文件: {', '.join(payload['recommended_references'])}")
    lines.append(f"下一步建议: {payload['recommended_action']}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="续学恢复与复习队列前置计算脚本（零外部依赖）"
    )
    parser.add_argument("target", help="学习目标目录（含 profile.md/roadmap.md）或工作区/learning 根目录")
    parser.add_argument("--today", default=None, help="覆盖当前日期（YYYY-MM-DD）")
    parser.add_argument("--json", action="store_true", dest="as_json", help="以 JSON 格式输出结构化结果")
    return parser


def ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: Optional[List[str]] = None) -> int:
    ensure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        today = parse_today(args.today)
        code, payload = resolve_and_run(Path(args.target), today)
    except (ValueError, FileNotFoundError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(format_text(payload))
    return code


if __name__ == "__main__":
    sys.exit(main())
