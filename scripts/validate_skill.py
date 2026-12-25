#!/usr/bin/env python3
"""校验 Skill 的路由、引用、静态案例、模块结构和掌握证据。

用法: validate_skill.py [skill 根目录，默认当前目录] [--require-date YYYY-MM-DD|today]
退出码: 0=结构通过（允许内容警告），1=有结构错误

只检查文件结构与引用一致性；不验证真实 Agent 行为、领域事实或掌握证据是否充分。
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DOMAIN_SECTIONS = (
    "① 领域画像",
    "② 细分路由",
    "③ 预设知识骨架",
    "④ 权威信源清单",
    "⑤ 进阶检查点",
    "⑥ 常见误区",
)
# 软件模块按产品任务、版本和平台组织：①② 可自定义，后四节必须存在。
SOFTWARE_SECTIONS = DOMAIN_SECTIONS[2:]
INDUSTRY_SECTIONS = ("适用范围", "组合现有专业模块", "信源与时效", "情境限制")
EVIDENCE_HINTS = re.compile(
    r"(?:^|[；，：。—(（])\s*(?:能(?!力|耗|源)(?:够)?|可以|可独立|可用|会(?!计|议|员))(?:[，：；、\s]|[\u4e00-\u9fff])"
)
TREE_BRANCH = re.compile(r"^((?:(?:│   )|(?:    ))*)(?:├──|└──)\s*(.+)$")
PATH_REF = re.compile(r"`((?:references|templates|scripts|docs)/[^`\s]+)`")
TRIGGER_SPLIT = re.compile(r"[、，,/]")


def split_cells(line: str) -> List[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def routed_rows(path: Path) -> List[Tuple[int, List[str]]]:
    """返回第 3 列是 `xxx.md` 的路由表行。"""
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip().startswith("|"):
            continue
        cells = split_cells(line)
        if len(cells) >= 3 and re.fullmatch(r"`[^`]+\.md`", cells[2]):
            rows.append((line_number, cells))
    return rows


def is_planned(cells: List[str]) -> bool:
    return len(cells) >= 4 and "🔜" in cells[3]


def check_module(path: Path, errors: list, warns: list, sections=DOMAIN_SECTIONS) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    for heading in sections:
        matches = [i for i, line in enumerate(lines) if line.strip() == f"## {heading}"]
        if not matches:
            errors.append(f"{path}: 缺少章节标题 '## {heading}'")
        elif len(matches) > 1:
            errors.append(f"{path}: 章节标题重复 '## {heading}'")

    start = next((i for i, line in enumerate(lines) if line.strip() == "## ③ 预设知识骨架"), None)
    if start is None:
        return
    end = next((i for i, line in enumerate(lines[start + 1:], start + 1) if line.startswith("## ")), len(lines))
    section = lines[start:end]
    fences = [i for i, line in enumerate(section) if line.strip().startswith("```")]
    if len(fences) < 2:
        errors.append(f"{path}: ③ 预设知识骨架中未找到代码块包裹的树")
        return
    first_tree_line = start + fences[0] + 2
    tree_lines, roots = [], []
    for offset, line in enumerate(section[fences[0] + 1:fences[1]]):
        line_number = first_tree_line + offset
        if not line.strip():
            continue
        match = TREE_BRANCH.match(line)
        if match:
            depth = len(match.group(1)) // 4
            if depth >= 6:
                errors.append(f"{path}:{line_number}: 知识骨架超过 6 层")
            tree_lines.append((line_number, depth, match.group(2).strip()))
        elif "├──" in line or "└──" in line:
            errors.append(f"{path}:{line_number}: 树节点缩进格式无法识别")
        else:
            roots.append((line_number, line.strip()))
    if len(roots) != 1:
        where = "、".join(f"第{n}行「{t}」" for n, t in roots) or "无"
        errors.append(f"{path}: 知识骨架应恰好有一个根节点，其余节点用 ├──/└── 挂在根下；当前根/裸文本行: {where}")
    if not tree_lines:
        errors.append(f"{path}: ③ 预设知识骨架中未找到可识别的树状节点")
        return

    leaves = 0
    for index, (line_number, depth, content) in enumerate(tree_lines):
        nxt = tree_lines[index + 1] if index + 1 < len(tree_lines) else None
        if nxt and nxt[1] > depth:
            continue
        leaves += 1
        if not EVIDENCE_HINTS.search(content):
            warns.append(f"{path}:{line_number}: 叶子节点缺少明确的能力证据（建议用“能/可以/会”写出可观察的表现）：{content}")
    if not leaves:
        errors.append(f"{path}: 知识骨架没有可识别的叶子节点")


def check_industry(path: Path, errors: list) -> None:
    headings = {line.strip()[3:] for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("## ")}
    for heading in INDUSTRY_SECTIONS:
        if heading not in headings:
            errors.append(f"{path}: 行业叠加缺少章节 '## {heading}'")


def tokens(cell: str) -> List[str]:
    return [t.strip().lower() for t in TRIGGER_SPLIT.split(cell) if t.strip()]


def parse_version_date(pattern: str, text: str, multiline: bool = False) -> Tuple[Optional[str], Optional[str]]:
    """提取 `vYYYY.MM.DD` 版本号并校验证书日历日期有效性，返回 (vYYYY.MM.DD, error_detail)。"""
    flags = re.M if multiline else 0
    m = re.search(pattern, text, flags)
    if not m:
        return None, "missing"
    y, mo, d = m.groups()
    try:
        date(int(y), int(mo), int(d))
    except ValueError:
        return None, f"invalid_date:v{y}.{mo}.{d}"
    return f"v{y}.{mo}.{d}", None


def ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="校验 Structuring-Learning Skill 结构与发布一致性")
    parser.add_argument("root", nargs="?", default=".", help="skill 根目录（默认当前目录）")
    parser.add_argument(
        "--require-date",
        default=None,
        help="强制要求 SKILL.md 与 README.md 版本等于指定日期（YYYY-MM-DD 或 today）",
    )
    args = parser.parse_args()
    root = Path(args.root)
    if not root.is_dir():
        sys.exit(f"目录不存在: {root}")

    expected_ver: Optional[str] = None
    if args.require_date is not None:
        if args.require_date.lower() == "today":
            expected_date = date.today()
        else:
            try:
                expected_date = date.fromisoformat(args.require_date)
            except ValueError:
                sys.exit(f"--require-date 格式无效 '{args.require_date}'（应为 YYYY-MM-DD 或 today）")
        expected_ver = f"v{expected_date.strftime('%Y.%m.%d')}"

    errors, warns = [], []
    skill_file = root / "SKILL.md"
    domains_root = root / "references/domains"
    role_routes_file = root / "references/core/role-routing.md"
    industries_root = root / "references/industries"
    industry_index = industries_root / "_index.md"
    software_root = root / "references/software"
    software_index = software_root / "_index.md"
    routing_evals = root / "docs/evals/role-routing.md"
    web_chat_prompt = root / "docs/web-chat-prompt.md"
    for path, label in (
        (skill_file, "SKILL.md"),
        (domains_root, "references/domains/"),
        (role_routes_file, "references/core/role-routing.md"),
        (industry_index, "references/industries/_index.md"),
        (software_index, "references/software/_index.md"),
        (routing_evals, "docs/evals/role-routing.md"),
        (web_chat_prompt, "docs/web-chat-prompt.md"),
    ):
        if not path.exists():
            errors.append(f"缺少 {label}")
    if errors:
        for error in errors:
            print(f"[ERROR] {error}")
        return 1

    # 0. SKILL.md frontmatter 与版本日期同步检查
    skill_text = skill_file.read_text(encoding="utf-8")
    readme_file = root / "README.md"
    readme_text = readme_file.read_text(encoding="utf-8") if readme_file.is_file() else ""
    skill_ver, skill_ver_err = parse_version_date(r"^>\s*版本\s+v(\d{4})\.(\d{2})\.(\d{2})\b", skill_text, multiline=True)
    readme_ver, readme_ver_err = parse_version_date(r"当前版本\s+\*\*v(\d{4})\.(\d{2})\.(\d{2})\*\*", readme_text)
    if skill_ver_err == "missing":
        errors.append("SKILL.md: 缺少日期版本号（应包含 `> 版本 vYYYY.MM.DD ｜ ...`）")
    elif skill_ver_err:
        errors.append(f"SKILL.md: 版本日期非法（{skill_ver_err.split(':', 1)[1]}）")
    if readme_ver_err == "missing":
        errors.append("README.md: 缺少日期版本号（应包含 `当前版本 **vYYYY.MM.DD**`）")
    elif readme_ver_err:
        errors.append(f"README.md: 版本日期非法（{readme_ver_err.split(':', 1)[1]}）")
    if skill_ver and readme_ver and skill_ver != readme_ver:
        errors.append(f"版本不一致: SKILL.md 为 {skill_ver}，README.md 为 {readme_ver}；请同步两者版本号")
    if expected_ver and skill_ver and readme_ver and skill_ver == readme_ver and skill_ver != expected_ver:
        errors.append(f"版本日期未更新为目标发布日: 当前 {skill_ver}，要求 {expected_ver}；请同步更新 SKILL.md 与 README.md")
    fm_match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", skill_text, re.S)
    if not fm_match:
        errors.append("SKILL.md: 缺少 YAML frontmatter")
    else:
        fm = fm_match.group(1)
        name_m = re.search(r"^name:\s*(.+?)\s*$", fm, re.M)
        desc_m = re.search(r"^description:\s*(.*?)(?:\n((?:[ \t]+.*\n?)*))?$", fm, re.M)
        if not name_m or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name_m.group(1).strip('"\'')):
            errors.append("SKILL.md: frontmatter 缺少合法的小写连字符 name")
        if not desc_m:
            errors.append("SKILL.md: frontmatter 缺少 description")
        else:
            first_line = desc_m.group(1).strip('"\' ')
            block_body = (desc_m.group(2) or "").strip()
            desc_val = block_body if first_line in ("", ">", ">-", "|", "|-") else first_line
            if not desc_val:
                errors.append("SKILL.md: frontmatter 缺少 description")
            else:
                if len(desc_val) > 1024:
                    errors.append(f"SKILL.md: frontmatter description 长度 {len(desc_val)} 超过 1024 字符上限")
                if "<" in desc_val or ">" in desc_val:
                    errors.append("SKILL.md: frontmatter description 不能包含尖括号 '<' 或 '>'")

    # 0b. 模板完整性与核心教学/防漂移规则一致性守卫
    required_templates = (
        "domain-profile.md",
        "knowledge-map.md",
        "roadmap.md",
        "note-module.md",
        "research-notes.md",
        "review-log.md",
    )
    for tpl in required_templates:
        if not (root / "templates" / tpl).is_file():
            errors.append(f"templates/{tpl}: 缺少核心状态模板文件（请补齐或与 init_domain.sh 保持同步）")
    init_script = root / "scripts/init_domain.sh"
    if init_script.is_file():
        for tpl_ref in re.findall(r"templates/([A-Za-z0-9._-]+\.md)", init_script.read_text(encoding="utf-8")):
            if not (root / "templates" / tpl_ref).is_file():
                errors.append(f"scripts/init_domain.sh: 引用了不存在的模板 templates/{tpl_ref}")
    next_step_script = root / "scripts/next_step.py"
    if not next_step_script.is_file():
        errors.append("scripts/next_step.py: 缺少续学导航脚本")
    legacy_pacing = re.compile(r"1[–-]3\s*道形成性自测")
    for rel_doc in ("templates/roadmap.md", "references/core/workflow.md", "docs/web-chat-prompt.md"):
        doc_path = root / rel_doc
        if doc_path.is_file() and legacy_pacing.search(doc_path.read_text(encoding="utf-8")):
            errors.append(f"{rel_doc}: 仍含旧版单轮节奏措辞“1–3 道形成性自测”，请改为与 references/core/lesson-delivery.md 一致的自适应两轮/单轮规则")
    if web_chat_prompt.is_file():
        web_lines = web_chat_prompt.read_text(encoding="utf-8").splitlines()
        prompt_start = next((i for i, line in enumerate(web_lines) if line.strip() == "## 可直接复制的提示词"), None)
        if prompt_start is None:
            errors.append("docs/web-chat-prompt.md: 缺少“## 可直接复制的提示词”章节")
        else:
            prompt_end = next(
                (i for i, line in enumerate(web_lines[prompt_start + 1:], prompt_start + 1) if line.startswith("## ")),
                len(web_lines),
            )
            prompt_section = web_lines[prompt_start:prompt_end]
            prompt_fences = [i for i, line in enumerate(prompt_section) if line.strip().startswith("```")]
            if len(prompt_fences) < 2:
                errors.append("docs/web-chat-prompt.md: “## 可直接复制的提示词”章节中未找到代码块包裹的可复制提示词")
            else:
                prompt_body = "\n".join(prompt_section[prompt_fences[0] + 1:prompt_fences[1]]).strip()
                if not prompt_body:
                    errors.append("docs/web-chat-prompt.md: 可复制提示词代码块为空")
                else:
                    missing_markers = [m for m in ("【学习进度存档】", "【存档结束】") if m not in prompt_body]
                    if missing_markers:
                        errors.append(
                            f"docs/web-chat-prompt.md: 可复制提示词缺少跨窗口存档标记（{'、'.join(missing_markers)}）"
                        )
                    required_snapshot_fields = (
                        "- 当前课次光标与环节：",
                        "- 当前未完成任务原文：",
                        "- 最近练习证据与反馈：",
                    )
                    missing_snapshot_fields = [field for field in required_snapshot_fields if field not in prompt_body]
                    if missing_snapshot_fields:
                        errors.append(
                            "docs/web-chat-prompt.md: 存档模板缺少续学所需字段（"
                            + "、".join(field.replace("- ", "").rstrip("：") for field in missing_snapshot_fields)
                            + "）"
                        )
                    missing_web_pedagogy = [kw for kw in ("边界", "反例", "简化", "误区") if kw not in prompt_body]
                    if missing_web_pedagogy:
                        errors.append(
                            f"docs/web-chat-prompt.md: 可复制提示词缺少教学设计关键词（{'、'.join(missing_web_pedagogy)}）"
                        )
                    review_doc_path = root / "references/core/review.md"
                    if review_doc_path.is_file():
                        review_text_for_schedule = review_doc_path.read_text(encoding="utf-8")
                        canonical_intervals = [
                            (int(stage), int(days))
                            for stage, days in re.findall(
                                r"^\|\s*(\d+)\s*\|\s*(\d+)\s*天\s*\|$",
                                review_text_for_schedule,
                                re.M,
                            )
                        ]
                        web_intervals = [
                            (int(stage), int(days))
                            for stage, days in re.findall(r"R(\d+)\s*\+\s*(\d+)\s*天", prompt_body)
                        ]
                        if canonical_intervals and web_intervals != canonical_intervals:
                            errors.append(
                                "docs/web-chat-prompt.md: 复习轮次/间隔与 references/core/review.md 不一致；"
                                f"完整版={canonical_intervals}，网页版={web_intervals}"
                            )
                    local_only_tokens = (
                        "init_domain.sh",
                        "next_step.py",
                        "validate_structure.py",
                        "validate_skill.py",
                        "./learning/",
                    )
                    leaked = [tok for tok in local_only_tokens if tok in prompt_body]
                    if leaked:
                        errors.append(
                            f"docs/web-chat-prompt.md: 可复制提示词中包含本地 Agent 专用脚本或目录指令（{'、'.join(leaked)}），网页对话版提示词应保持纯对话协议"
                        )
    profile_tpl = root / "templates/domain-profile.md"
    if profile_tpl.is_file() and "original_goal:" not in profile_tpl.read_text(encoding="utf-8"):
        errors.append("templates/domain-profile.md: 缺少 original_goal 字段（用于冻结保存用户原始目标、防止复盘漂移）")
    note_tpl = root / "templates/note-module.md"
    if note_tpl.is_file() and "last_reviewed:" not in note_tpl.read_text(encoding="utf-8"):
        errors.append("templates/note-module.md: 缺少 last_reviewed 字段（用于守卫复习日期以实际复习当天起算）")
    lesson_doc = root / "references/core/lesson-delivery.md"
    if lesson_doc.is_file():
        lesson_text = lesson_doc.read_text(encoding="utf-8")
        missing_pedagogy = [kw for kw in ("边界", "反例", "简化", "误区") if kw not in lesson_text]
        if missing_pedagogy:
            errors.append(
                f"references/core/lesson-delivery.md: 缺少教学设计守卫关键词（{'、'.join(missing_pedagogy)}），请确保包含常规与边界/反例对照、教学简化声明及诱人误区自测要求"
            )
    review_doc = root / "references/core/review.md"
    if review_doc.is_file():
        review_text = review_doc.read_text(encoding="utf-8")
        if "last_reviewed" not in review_text:
            errors.append("references/core/review.md: 缺少 last_reviewed 与复习日期起算基准说明")
        if "original_goal" not in review_text:
            errors.append("references/core/review.md: 缺少 original_goal 防漂移核对要求")

    # 1. 所有文档中反引号包裹的 skill 内部路径必须存在
    reference_docs = [skill_file, root / "README.md"]
    for folder in ("references", "templates", "docs"):
        reference_docs.extend(sorted((root / folder).rglob("*.md")))
    for doc in reference_docs:
        if not doc.is_file():
            continue
        for ref in PATH_REF.findall(doc.read_text(encoding="utf-8")):
            ref = ref.rstrip("/")
            if any(ch in ref for ch in "<*{"):
                continue
            if not (root / ref).exists():
                errors.append(f"{doc.relative_to(root)}: 引用路径不存在: {ref}")

    # 1b. references/core/*.md 均应在 SKILL.md 中可到达
    core_root = root / "references/core"
    if core_root.is_dir():
        for core_doc in sorted(core_root.glob("*.md")):
            rel_core = core_doc.relative_to(root).as_posix()
            if rel_core not in skill_text:
                warns.append(f"{rel_core}: 未在 SKILL.md 中引用，Agent 可能无法按需发现")

    # 2. L1 领域路由表
    l1_triggers: Dict[str, str] = {}
    for line_number, line in enumerate(skill_text.splitlines(), 1):
        if not line.strip().startswith("|"):
            continue
        cells = split_cells(line)
        if len(cells) >= 3:
            m = re.fullmatch(r"`(references/domains/[^`]+/_index\.md)`", cells[2])
            if m:
                if m.group(1) in l1_triggers:
                    errors.append(f"SKILL.md:{line_number}: L1 领域路由重复: {m.group(1)}")
                l1_triggers[m.group(1)] = cells[0]
    if not l1_triggers:
        errors.append("SKILL.md: 未找到 L1 领域路由表")

    # 3. 岗位/行业/软件/静态案例中的跨目录路由目标
    routing_docs = [role_routes_file, industry_index, routing_evals, software_index]
    routing_docs.extend(p for p in industries_root.glob("*.md") if p.name != "_index.md")
    routing_docs.extend(p for p in software_root.glob("*.md") if p.name != "_index.md")
    for doc in routing_docs:
        for route in re.findall(r"`((?:references/(?:domains|industries|software)/)[^`]+\.md)`", doc.read_text(encoding="utf-8")):
            if not (root / route).is_file():
                errors.append(f"{doc.relative_to(root)}: 路由目标不存在: {route}")

    # 4. 行业叠加索引与模块
    industry_modules = set()
    for line_number, cells in routed_rows(industry_index):
        name = cells[2].strip("`")
        if is_planned(cells):
            continue
        path = industries_root / name
        if not path.is_file():
            errors.append(f"{industry_index}:{line_number}: 行业叠加目标不存在: {name}")
            continue
        if name in industry_modules:
            errors.append(f"{industry_index}:{line_number}: 行业叠加重复: {name}")
        industry_modules.add(name)
        check_industry(path, errors)
    for path in sorted(industries_root.glob("*.md")):
        if path.name != "_index.md" and path.name not in industry_modules:
            warns.append(f"{path}: 行业叠加未在 _index.md 中注册")

    # 5. 静态路由案例
    eval_text = routing_evals.read_text(encoding="utf-8")
    definitions, _, walkthrough = eval_text.partition("## 走查结果记录")
    case_ids = re.findall(r"^\| (RR-\d+) \|", definitions, re.M)
    walked_ids = re.findall(r"^\| (RR-\d+) \|", walkthrough, re.M)
    if len(case_ids) < 5:
        errors.append(f"{routing_evals}: 静态路由案例少于 5 个")
    if len(case_ids) != len(set(case_ids)):
        errors.append(f"{routing_evals}: 静态路由案例 ID 重复")
    missing_walk = sorted(set(case_ids) - set(walked_ids))
    extra_walk = sorted(set(walked_ids) - set(case_ids))
    if missing_walk:
        errors.append(f"{routing_evals}: 走查结果缺少案例: {', '.join(missing_walk)}")
    if extra_walk:
        errors.append(f"{routing_evals}: 走查结果包含未定义案例: {', '.join(extra_walk)}")

    # 6. 软件模块
    software_modules = set()
    for line_number, cells in routed_rows(software_index):
        name = cells[2].strip("`")
        if is_planned(cells):
            continue
        path = software_root / name
        if not path.is_file():
            errors.append(f"{software_index}:{line_number}: 软件模块不存在: {name}")
            continue
        if name in software_modules:
            errors.append(f"{software_index}:{line_number}: 软件模块重复: {name}")
        software_modules.add(name)
        check_module(path, errors, warns, SOFTWARE_SECTIONS)
    for path in sorted(software_root.glob("*.md")):
        if path.name != "_index.md" and path.name not in software_modules:
            warns.append(f"{path}: 软件模块未在 _index.md 中注册")

    # 7. 领域 L2 路由与模块结构；L2 触发词应能从 L1 触发词进入
    for index in sorted(domains_root.glob("*/_index.md")):
        rel_index = index.relative_to(root).as_posix()
        if rel_index not in l1_triggers:
            warns.append(f"{index}: 未在 SKILL.md 的 L1 路由表中引用")
        l1_tokens = tokens(l1_triggers.get(rel_index, ""))
        routed_files = set()
        for line_number, cells in routed_rows(index):
            name = cells[2].strip("`")
            l2_tokens = tokens(cells[0])
            if l1_tokens and not any(a in b or b in a for a in l1_tokens for b in l2_tokens):
                warns.append(f"{index}:{line_number}: 细分 {name} 的触发词与 SKILL.md L1 触发词无交集，用户直接说这些词时可能无法命中")
            if is_planned(cells):
                continue
            path = index.parent / name
            if not path.is_file():
                errors.append(f"{index}:{line_number}: L2 路由目标不存在: {name}（规划中的细分请把状态标为 🔜）")
                continue
            if name in routed_files:
                errors.append(f"{index}:{line_number}: L2 路由目标重复: {name}")
            routed_files.add(name)
            check_module(path, errors, warns)
        for path in sorted(index.parent.glob("*.md")):
            if path.name != "_index.md" and path.name not in routed_files:
                warns.append(f"{path}: 模块文件未在 _index.md 中注册")

    for warning in warns:
        print(f"[WARN] {warning}")
    for error in errors:
        print(f"[ERROR] {error}")
    print(f"\n校验结果: {len(errors)} 个结构错误, {len(warns)} 个内容警告 → {'FAIL' if errors else 'PASS'}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
