#!/usr/bin/env python3
"""validate_structure.py — 校验一个学习目标目录的状态文件结构一致性。

用法: validate_structure.py <学习目录，如 <workspace>/learning/ops-dba>
退出码: 0=通过(允许警告)，1=有错误

只检查字段、表格、依赖、状态与链接的一致性；不验证事实准确性、来源可访问性或学习掌握程度。
"""
import re
import sys
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

CURRENT_SCHEMA = 1
VALID_NOTE_STATUS = {"planned", "learning", "done", "review", "mastered"}
GOAL_LEVELS = {"aware", "usable", "master"}
GOAL_ENTRIES = {"role", "task", "domain", "language", "software"}
LESSON_PACINGS = {"auto", "two-step", "single-step"}
PROFILE_REQUIRED = ("domain", "subdomain", "goal_level", "baseline", "created", "updated")
# 可选字段：缺省可以；一旦出现就不能保留模板占位符（不适用时写“不适用”，未知时写“未提供”或标注假设）。
PROFILE_OPTIONAL = (
    "goal_entry", "target_role", "industry_context", "study_language", "support_language",
    "learning_purpose", "software_product", "software_version", "software_platform",
    "time_budget", "jurisdiction", "primary_version", "comparison_versions",
    "version_purpose", "review_session_limit", "lesson_pacing", "original_goal",
)
NULL_VALUES = {"", "null", "~"}
NONE_DEPENDENCIES = {"无", "none", "n/a", "na", "-", "—", "不适用"}

ROADMAP_STATUSES = {
    "🔲": "未开始",
    "🔵": "进行中",
    "✅": "已完成",
    "⚠️": "需复习",
    "⏭️": "跳过",
}
GLYPH_ALIASES = {"⚠": "⚠️", "⏭": "⏭️"}  # 缺少 U+FE0F 变体选择符的写法
NOTE_TO_ROADMAP = {"planned": "🔲", "learning": "🔵", "done": "✅", "mastered": "✅", "review": "⚠️"}

WIKILINK = re.compile(r"(!?)\[\[([^\]]+?)\]\]")
RANGE_DEP = re.compile(r"#(\d+)\s*[-–—~～至到]\s*#?(\d+)")


# ---------- 通用解析 ----------

def clean_scalar(raw: str) -> str:
    value = raw.strip()
    if value[:1] in ("\"", "'"):
        quote = value[0]
        end = value.find(quote, 1)
        return value[1:end] if end != -1 else value[1:]
    return re.split(r"\s+#", value, maxsplit=1)[0].strip()


def parse_frontmatter(text: str) -> Optional[Dict[str, str]]:
    """极简 YAML frontmatter 解析：只读取顶层 `key: scalar`，忽略注释、缩进和列表。"""
    m = re.match(r"^\ufeff?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", text, re.S)
    if not m:
        return None
    data: Dict[str, str] = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#") or line[:1].isspace():
            continue
        km = re.match(r"^([A-Za-z_][\w-]*)\s*:(.*)$", line)
        if km:
            data[km.group(1)] = clean_scalar(km.group(2))
    return data


def is_null(value: Optional[str]) -> bool:
    return value is None or value.strip().lower() in NULL_VALUES


def is_template_placeholder(value: Optional[str]) -> bool:
    if value is None:
        return False
    v = value.strip()
    return (v.startswith("<") and v.endswith(">")) or v == "YYYY-MM-DD"


def is_placeholder(value: Optional[str]) -> bool:
    if is_null(value):
        return True
    return is_template_placeholder(value)


def is_not_applicable(value: Optional[str]) -> bool:
    if is_placeholder(value):
        return True
    return value.strip().lower() in {"不适用", "n/a", "na", "none", "-", "—"}


def valid_date(value: Optional[str]) -> bool:
    if value is None or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        return False
    try:
        date.fromisoformat(value.strip())
        return True
    except ValueError:
        return False


def split_row(line: str) -> List[str]:
    """按 GFM 规则拆分表格行：支持 `\\|` 转义，并保护 `[[目标|别名]]` 双链中的竖线。"""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells, buf, depth, i = [], [], 0, 0
    while i < len(s):
        if s.startswith("\\|", i):
            buf.append("|")
            i += 2
        elif s.startswith("[[", i):
            depth += 1
            buf.append("[[")
            i += 2
        elif s.startswith("]]", i) and depth:
            depth -= 1
            buf.append("]]")
            i += 2
        elif s[i] == "|" and depth == 0:
            cells.append("".join(buf).strip())
            buf = []
            i += 1
        else:
            buf.append(s[i])
            i += 1
    cells.append("".join(buf).strip())
    return cells


def is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?", line.strip()))


def iter_tables(text: str) -> List[Tuple[int, List[str], List[Tuple[int, List[str]]]]]:
    """返回 (表头行号, 表头单元格, [(行号, 单元格)])；跳过围栏代码块。"""
    lines = text.splitlines()
    tables, in_fence, i = [], False, 0
    while i < len(lines):
        stripped = lines[i].strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            i += 1
            continue
        if not in_fence and stripped.startswith("|") and i + 1 < len(lines) and is_separator(lines[i + 1]):
            header = split_row(lines[i])
            rows, j = [], i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append((j + 1, split_row(lines[j])))
                j += 1
            tables.append((i + 1, header, rows))
            i = j
            continue
        i += 1
    return tables


def wikilink_target(inner: str) -> str:
    return re.split(r"[|#^]", inner, maxsplit=1)[0].strip().replace("\\", "")


def note_relpath(target: str) -> str:
    target = target if Path(target).suffix else f"{target}.md"
    return target if target.startswith("notes/") else f"notes/{target}"


def parse_note_link(cell: str) -> Optional[str]:
    for _, inner in WIKILINK.findall(cell):
        target = wikilink_target(inner)
        if target.startswith("notes/"):
            return note_relpath(target)
    m = re.search(r"\]\((notes/[^)#\s]+)", cell)
    return note_relpath(m.group(1)) if m else None


# ---------- 各文件检查 ----------

def check_schema(name: str, fm: Dict[str, str], errors: list, warns: list) -> None:
    raw = fm.get("schema_version")
    if raw is None:
        errors.append(f"{name}: frontmatter 缺少 schema_version")
        return
    if not raw.isdigit():
        errors.append(f"{name}: schema_version 应为整数，实际为 '{raw}'")
        return
    v = int(raw)
    if v > CURRENT_SCHEMA:
        errors.append(f"{name}: schema_version={v} 高于当前支持的 {CURRENT_SCHEMA}，请升级 skill")
    elif v < CURRENT_SCHEMA:
        warns.append(f"{name}: schema_version={v} 低于当前版本，需按 state-schema.md 迁移")


def check_profile(path: Path, errors: list, warns: list) -> None:
    fm = parse_frontmatter(path.read_text(encoding="utf-8"))
    if fm is None:
        errors.append("profile.md: 缺少 YAML frontmatter")
        return
    check_schema("profile.md", fm, errors, warns)
    for field in PROFILE_REQUIRED:
        if is_placeholder(fm.get(field)):
            errors.append(f"profile.md: {field} 为空或仍是模板占位符")
    for field in PROFILE_OPTIONAL:
        if field in fm and is_template_placeholder(fm[field]):
            errors.append(f"profile.md: 可选字段 {field} 仍是模板占位符；不适用写“不适用”，未知写“未提供”，或删除该字段")
    goal = fm.get("goal_level")
    if goal and not is_placeholder(goal) and goal not in GOAL_LEVELS:
        errors.append(f"profile.md: 非法 goal_level '{goal}'（合法: aware/usable/master）")
    entry = fm.get("goal_entry")
    if entry and not is_placeholder(entry) and entry not in GOAL_ENTRIES:
        errors.append(f"profile.md: 非法 goal_entry '{entry}'（合法: {'/'.join(sorted(GOAL_ENTRIES))}）")
    if entry == "language" and is_not_applicable(fm.get("study_language")):
        warns.append("profile.md: goal_entry=language 但未记录有效的 study_language")
    if entry == "software" and is_not_applicable(fm.get("software_product")):
        warns.append("profile.md: goal_entry=software 但未记录有效的 software_product")
    limit = fm.get("review_session_limit")
    if limit and not is_placeholder(limit) and not re.search(r"\d", limit):
        warns.append(f"profile.md: review_session_limit 建议写成可执行的数量或时长（如“3 张卡/20 分钟”），当前为 '{limit}'")
    pacing = fm.get("lesson_pacing")
    if pacing and not is_placeholder(pacing) and pacing not in LESSON_PACINGS:
        errors.append(f"profile.md: 非法 lesson_pacing '{pacing}'（合法: {'/'.join(sorted(LESSON_PACINGS))}）")
    for field in ("created", "updated"):
        value = fm.get(field)
        if value and not is_placeholder(value) and not valid_date(value):
            errors.append(f"profile.md: {field} 应为有效日期 YYYY-MM-DD")


def roadmap_glyph(status: str) -> Optional[str]:
    s = status.strip()
    for alias, glyph in GLYPH_ALIASES.items():
        if s.startswith(alias) and not s.startswith(glyph):
            s = glyph + s[len(alias):]
    for glyph in ROADMAP_STATUSES:
        if s.startswith(glyph):
            return glyph
    return None


def parse_dependencies(cell: str) -> Tuple[List[int], List[str]]:
    deps, problems = [], []
    normalized = re.sub(r"\s*[（(][^()（）]*[)）]\s*$", "", cell.strip()).lower()
    if normalized in NONE_DEPENDENCIES:
        return deps, problems
    for start, end in RANGE_DEP.findall(cell):
        a, b = int(start), int(end)
        if a > b:
            problems.append(f"前置范围 #{a}–#{b} 起止颠倒")
            a, b = b, a
        deps.extend(range(a, b + 1))
    deps.extend(int(n) for n in re.findall(r"#(\d+)", RANGE_DEP.sub(" ", cell)))
    if not deps:
        problems.append(f"前置格式无法识别 '{cell}'（填写“无”、#1, #2 或 #1–#3）")
    return sorted(set(deps)), problems


def check_roadmap(path: Path, errors: list, warns: list) -> list:
    text = path.read_text(encoding="utf-8")
    fm = parse_frontmatter(text)
    if fm is None:
        errors.append("roadmap.md: 缺少 YAML frontmatter")
    else:
        check_schema("roadmap.md", fm, errors, warns)

    # 模块表 = 表头 6 列且首列为 “#” 的表格；与标题语言无关，也不会误扫里程碑/排期表。
    module_tables = [t for t in iter_tables(text) if len(t[1]) == 6 and t[1][0].strip() == "#"]
    if not module_tables:
        errors.append("roadmap.md: 未找到模块表（表头应为 6 列且首列为 #：# / 模块 / 前置 / 状态 / 掌握证据 / 笔记）")
        return []
    if len(module_tables) > 1:
        warns.append(f"roadmap.md: 发现 {len(module_tables)} 张模块表，将合并校验；建议只保留一张")

    rows = []
    for _, _, table_rows in module_tables:
        for i, cells in table_rows:
            if len(cells) != 6:
                errors.append(f"roadmap.md 第{i}行: 模块表应有 6 列，实际为 {len(cells)} 列（双链别名请写成 [[目标\\|别名]]）")
                continue
            if not cells[0].isdigit():
                errors.append(f"roadmap.md 第{i}行: 模块编号应为数字，实际为 '{cells[0]}'")
                continue
            number = int(cells[0])
            glyph = roadmap_glyph(cells[3])
            if glyph is None:
                errors.append(
                    f"roadmap.md 第{i}行: 非法状态值 '{cells[3]}'（须以 {' / '.join(ROADMAP_STATUSES)} 之一开头，后面可接任意语言的标签）"
                )
            if is_placeholder(cells[1]):
                errors.append(f"roadmap.md 第{i}行: 模块名称为空或仍是模板占位符")
            if is_placeholder(cells[4]):
                errors.append(f"roadmap.md 第{i}行: 缺少掌握证据或仍是模板占位符")
            dependencies: List[int] = []
            if is_placeholder(cells[2]):
                errors.append(f"roadmap.md 第{i}行: 前置模块为空；无前置时填写“无”")
            else:
                dependencies, problems = parse_dependencies(cells[2])
                errors.extend(f"roadmap.md 第{i}行: {p}" for p in problems)
                if number in dependencies:
                    errors.append(f"roadmap.md 第{i}行: 模块不能依赖自身")
            note = parse_note_link(cells[5])
            if "<" in cells[5]:
                errors.append(f"roadmap.md 第{i}行: 笔记链接仍是模板占位符")
                note = None
            if note:
                m = re.match(r"notes/(\d{2,})-", note)
                if m and int(m.group(1)) != number:
                    warns.append(f"roadmap.md 第{i}行: 笔记序号 {m.group(1)} 与模块编号 #{number} 不一致")
            rows.append({"line": i, "number": number, "status": glyph, "note": note, "dependencies": dependencies})

    if not rows:
        errors.append("roadmap.md: 模块表没有数据行")
    numbers = [row["number"] for row in rows]
    duplicates = sorted({n for n in numbers if numbers.count(n) > 1})
    if duplicates:
        errors.append(f"roadmap.md: 模块编号重复: {', '.join(f'#{n}' for n in duplicates)}")
    number_set = set(numbers)
    for row in rows:
        for dependency in row["dependencies"]:
            if dependency not in number_set:
                errors.append(f"roadmap.md 第{row['line']}行: 前置模块 #{dependency} 不存在")

    graph = {row["number"]: row["dependencies"] for row in rows}
    visiting, visited, reported = set(), set(), set()

    def visit(number: int) -> None:
        if number in visiting:
            if number not in reported:
                errors.append(f"roadmap.md: 前置依赖存在循环（涉及模块 #{number}）")
                reported.add(number)
            return
        if number in visited:
            return
        visiting.add(number)
        for dependency in graph.get(number, []):
            if dependency in graph and dependency != number:
                visit(dependency)
        visiting.remove(number)
        visited.add(number)

    for number in graph:
        visit(number)
    return rows


def check_research_notes(path: Path, errors: list, warns: list) -> None:
    labels = ("问题/主张", "来源名称与发布方", "链接/书目信息", "适用范围", "发布或生效日期", "核对日期", "支持的结论与局限")
    rows = 0
    for _, header, table_rows in iter_tables(path.read_text(encoding="utf-8")):
        if len(header) != 8 or header[0].strip() != "#":
            continue
        for line_number, cells in table_rows:
            if len(cells) != 8:
                errors.append(f"research-notes.md 第{line_number}行: 信源表应有 8 列，实际为 {len(cells)} 列（单元格内竖线请写成 \\|）")
                continue
            if not cells[0].isdigit():
                continue
            rows += 1
            values = cells[1:]
            for label, value in zip(labels, values):
                if is_placeholder(value):
                    errors.append(f"research-notes.md 第{line_number}行: {label} 为空或仍是模板占位符")
            if not is_placeholder(values[5]) and not valid_date(values[5]):
                errors.append(f"research-notes.md 第{line_number}行: 核对日期应为有效日期 YYYY-MM-DD")
            unconfirmed = {"未确认", "unconfirmed", "unknown", "tbd"}
            if values[3].strip('"\'“”').lower() in unconfirmed:
                warns.append(f"research-notes.md 第{line_number}行: 尚未确认来源的适用范围")
            if values[4].strip('"\'“”').lower() in unconfirmed:
                warns.append(f"research-notes.md 第{line_number}行: 尚未确认来源的发布日期或生效日期")
    if not rows:
        warns.append("research-notes.md: 未找到已填写的信源表格记录（未开展外部调研时可不创建该文件）")


def check_notes(root: Path, errors: list, warns: list, roadmap_rows: list) -> None:
    notes_dir = root / "notes"
    started_rows = [row for row in roadmap_rows if row["status"] in ("🔵", "✅", "⚠️")]
    if not notes_dir.is_dir():
        if started_rows:
            warns.append("存在已开始/完成的模块，但缺少 notes/ 目录")
        return
    notes = {p.relative_to(root).as_posix(): p for p in sorted(notes_dir.glob("*.md"))}
    stems = {p.stem for p in notes.values()}
    roadmap_by_note = {}
    for row in roadmap_rows:
        if not row["note"]:
            continue
        if row["note"] in roadmap_by_note:
            prev = roadmap_by_note[row["note"]]
            errors.append(
                f"roadmap.md 第{row['line']}行: 笔记链接 {row['note']} 与第{prev['line']}行重复"
            )
            continue
        roadmap_by_note[row["note"]] = row
        if row["note"] not in notes and row["status"] not in ("🔲", "⏭️"):
            warns.append(f"roadmap.md 第{row['line']}行: 已开始/完成模块的笔记文件不存在: {row['note']}")
    planned_stems = {Path(rel).stem for rel, row in roadmap_by_note.items() if row["status"] == "🔲"}

    for relative, p in notes.items():
        if not re.match(r"^\d{2,}-", p.stem):
            warns.append(f"{relative}: 文件名缺两位序号前缀（规范: <序号>-<模块slug>.md，序号=roadmap #）")
        m_number = re.match(r"^(\d{2,})-", p.name)
        if m_number:
            matching = [row for row in roadmap_rows if row["number"] == int(m_number.group(1))]
            if not matching:
                warns.append(f"{relative}: 序号 {m_number.group(1)} 未出现在 roadmap.md")
            elif len(matching) == 1 and matching[0]["note"] and matching[0]["note"] != relative:
                errors.append(f"{relative}: 文件序号与 roadmap.md 第{matching[0]['line']}行的笔记链接不一致")
        if relative not in roadmap_by_note:
            warns.append(f"{relative}: 没有对应的 roadmap.md 笔记链接")

        content = p.read_text(encoding="utf-8")
        fm = parse_frontmatter(content)
        if fm is None:
            errors.append(f"{relative}: 缺少 YAML frontmatter")
            continue
        note_status = fm.get("status")
        if note_status is None:
            errors.append(f"{relative}: frontmatter 缺少 status")
            note_status = None
        elif note_status not in VALID_NOTE_STATUS:
            errors.append(f"{relative}: 非法 status '{note_status}'（合法: {'/'.join(sorted(VALID_NOTE_STATUS))}）")
            note_status = None
        for field in ("domain", "module", "created", "review_due"):
            if field not in fm:
                errors.append(f"{relative}: frontmatter 缺少字段 {field}")
        for field in ("domain", "module", "created"):
            if field in fm and is_placeholder(fm[field]):
                errors.append(f"{relative}: frontmatter 字段 {field} 为空或仍是模板占位符")
        created_val = fm.get("created")
        created_dt = None
        if "created" in fm and not is_placeholder(created_val):
            if not valid_date(created_val):
                errors.append(f"{relative}: created 应为有效日期 YYYY-MM-DD")
            else:
                created_dt = date.fromisoformat(created_val.strip())

        row = roadmap_by_note.get(relative)
        if note_status and row and row["status"] and row["status"] != "⏭️":
            expected = NOTE_TO_ROADMAP[note_status]
            if row["status"] != expected:
                errors.append(f"{relative}: status={note_status} 与 roadmap.md 第{row['line']}行状态 {row['status']} 不一致（应为 {expected}）")

        last_reviewed = fm.get("last_reviewed")
        last_reviewed_dt = None
        if last_reviewed is not None and not is_null(last_reviewed):
            if not valid_date(last_reviewed):
                errors.append(f"{relative}: last_reviewed 应为 YYYY-MM-DD 或 null")
            else:
                last_reviewed_dt = date.fromisoformat(last_reviewed.strip())
                if created_dt and last_reviewed_dt < created_dt:
                    errors.append(
                        f"{relative}: last_reviewed ({last_reviewed.strip()}) 早于创建日期 created ({created_val.strip()})"
                    )

        due = fm.get("review_due")
        due_dt = None
        if due is not None and not is_null(due):
            if not valid_date(due):
                errors.append(f"{relative}: review_due 应为 YYYY-MM-DD 或 null")
            else:
                due_dt = date.fromisoformat(due.strip())
                if created_dt and due_dt < created_dt:
                    errors.append(
                        f"{relative}: review_due ({due.strip()}) 早于创建日期 created ({created_val.strip()})；请以实际完成当天为起点计算复习间隔"
                    )
                if last_reviewed_dt and due_dt <= last_reviewed_dt:
                    errors.append(
                        f"{relative}: review_due ({due.strip()}) 早于或等于最近复习日期 last_reviewed ({last_reviewed.strip()})；请以本次实际复习当天为起点加间隔，不要基于旧 review_due 顺延"
                    )
        if note_status == "mastered" and not is_null(due):
            errors.append(f"{relative}: mastered 状态的 review_due 必须为 null")
        if note_status in ("done", "review") and is_null(due):
            warns.append(f"{relative}: status={note_status} 但 review_due 为空；建议按 review.md 安排下次复习")
        for field, allowed in (("review_stage", {"1", "2", "3", "4"}), ("passes_in_stage", {"0", "1"})):
            value = fm.get(field)
            if value is None or is_null(value):
                if field == "review_stage" and note_status in ("done", "review"):
                    warns.append(f"{relative}: 建议补充 review_stage 以持久化复习进度")
                continue
            if value not in allowed:
                errors.append(f"{relative}: {field} 值非法: '{value}'（合法: {'/'.join(sorted(allowed))}）")
            elif field == "review_stage" and value in {"2", "3", "4"} and last_reviewed_dt is None and note_status in ("done", "review"):
                warns.append(
                    f"{relative}: review_stage={value} 但缺少 last_reviewed；建议记录最近实际复习日期（YYYY-MM-DD），便于核验 review_due 是否以实际复习当天起算"
                )

        for embed, inner in WIKILINK.findall(content):
            target = wikilink_target(inner)
            if not target or "<" in target or embed:
                continue
            suffix = Path(target).suffix
            if suffix and suffix != ".md":
                continue
            if target.startswith("notes/"):
                rel_target = note_relpath(target)
                planned_row = roadmap_by_note.get(rel_target)
                if rel_target not in notes and not (planned_row and planned_row["status"] == "🔲"):
                    warns.append(f"{relative}: 双链目标不存在: {rel_target}")
            elif re.match(r"^\d{2,}-", Path(target).name) and Path(target).stem not in stems and Path(target).stem not in planned_stems:
                warns.append(f"{relative}: 双链目标不存在: {target}（建议统一写成 [[notes/<序号>-<模块slug>]]）")


def check_location(root: Path, warns: list) -> None:
    skill_dir = Path(__file__).resolve().parent.parent
    try:
        root.resolve().relative_to(skill_dir)
    except ValueError:
        return
    warns.append(f"学习目录位于 skill 目录 {skill_dir} 内；学习状态应放在用户工作区的 learning/ 下，避免升级/同步 skill 时覆盖或误提交")


def check_knowledge_map(path: Path, warns: list) -> None:
    text = path.read_text(encoding="utf-8")
    if "YYYY-MM-DD" in text or re.search(r"<(?:领域/细分|层级树 / 概念网)[^>]*>", text):
        warns.append("knowledge-map.md: 仍含模板占位符（P2 未开始可忽略）")


def ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    ensure_utf8_stdio()
    if len(sys.argv) != 2:
        sys.exit("用法: validate_structure.py <学习目录，如 <workspace>/learning/ops-dba>")
    root = Path(sys.argv[1])
    if not root.is_dir():
        sys.exit(f"目录不存在: {root}")

    errors: list = []
    warns: list = []
    check_location(root, warns)

    for f in ("profile.md", "roadmap.md"):
        if not (root / f).exists():
            errors.append(f"缺少必需文件: {f}")
    if (root / "knowledge-map.md").exists():
        check_knowledge_map(root / "knowledge-map.md", warns)
    else:
        warns.append("缺少 knowledge-map.md（P2 未开始可忽略）")
    if (root / "research-notes.md").exists():
        check_research_notes(root / "research-notes.md", errors, warns)
    if (root / "profile.md").exists():
        check_profile(root / "profile.md", errors, warns)
    roadmap_rows = check_roadmap(root / "roadmap.md", errors, warns) if (root / "roadmap.md").exists() else []
    check_notes(root, errors, warns, roadmap_rows)

    for w in warns:
        print(f"[WARN] {w}")
    for e in errors:
        print(f"[ERROR] {e}")
    print(f"\n校验结果: {len(errors)} 个错误, {len(warns)} 个警告 → {'FAIL' if errors else 'PASS'}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
