#!/usr/bin/env python3
"""Unit tests for scripts/next_step.py and validate_structure.py original_goal handling."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
NEXT_STEP = REPO_ROOT / "scripts/next_step.py"
VALIDATE_STRUCTURE = REPO_ROOT / "scripts/validate_structure.py"


def write_profile(
    ldir: Path,
    *,
    goal_entry: str = "domain",
    domain: str = "ops",
    subdomain: str = "dba",
    target_role: str = "不适用",
    study_language: str = "不适用",
    software_product: str = "不适用",
    goal_level: str = "usable",
    lesson_pacing: str = "",
    review_session_limit: str = "",
    extra_fields: str = "",
) -> None:
    ldir.mkdir(parents=True, exist_ok=True)
    extra_lines = []
    if lesson_pacing:
        extra_lines.append(f'lesson_pacing: "{lesson_pacing}"')
    if review_session_limit:
        extra_lines.append(f'review_session_limit: "{review_session_limit}"')
    if extra_fields.strip():
        extra_lines.append(extra_fields.strip())
    extra = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
    (ldir / "profile.md").write_text(
        f"""---
schema_version: 1
goal_entry: "{goal_entry}"
domain: "{domain}"
subdomain: "{subdomain}"
target_role: "{target_role}"
study_language: "{study_language}"
software_product: "{software_product}"
goal_level: "{goal_level}"
baseline: "有基础 SQL 经验"
created: "2026-10-01"
updated: "2026-11-15"{extra}
---

# 学习者档案：{ldir.name}
""",
        encoding="utf-8",
    )


def write_roadmap(ldir: Path, rows: list[tuple[int, str, str, str, str, str]]) -> None:
    ldir.mkdir(parents=True, exist_ok=True)
    table_lines = [
        "| # | 模块 | 前置 | 状态 | 掌握证据 | 笔记 |",
        "|---|---|---|---|---|---|",
    ]
    for num, title, deps, status, evidence, note_link in rows:
        table_lines.append(f"| {num} | {title} | {deps} | {status} | {evidence} | {note_link} |")
    (ldir / "roadmap.md").write_text(
        f"""---
schema_version: 1
domain: "{ldir.name}"
created: "2026-10-01"
updated: "2026-11-15"
---

# 学习路径：{ldir.name}

## 模块表

{chr(10).join(table_lines)}
""",
        encoding="utf-8",
    )


def write_note(
    ldir: Path,
    relpath: str,
    *,
    frontmatter: str,
    body: str,
) -> Path:
    path = ldir / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"""---
{frontmatter.strip()}
---

{body.strip()}
""",
        encoding="utf-8",
    )
    return path


class NextStepTests(unittest.TestCase):
    def run_next_step(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(NEXT_STEP), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def run_validate(self, ldir: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(VALIDATE_STRUCTURE), str(ldir)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_python_invocation_and_help(self):
        r_help = self.run_next_step("--help")
        self.assertEqual(r_help.returncode, 0, r_help.stdout + r_help.stderr)
        self.assertIn("next_step.py", r_help.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_next_step(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(date.today().isoformat(), r.stdout)

    @unittest.skipIf(os.name == "nt", "Direct shebang execution and POSIX executable bit apply to POSIX platforms only")
    def test_posix_executable_permission_and_direct_invocation(self):
        self.assertTrue(os.access(NEXT_STEP, os.X_OK), "scripts/next_step.py must be executable on POSIX")
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([str(NEXT_STEP), tmp], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(date.today().isoformat(), r.stdout)

    def test_today_validation_and_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            r_default = self.run_next_step(tmp)
            self.assertEqual(r_default.returncode, 0, r_default.stdout + r_default.stderr)
            self.assertIn(date.today().isoformat(), r_default.stdout)

            r_override = self.run_next_step(tmp, "--today", "2026-12-21", "--json")
            self.assertEqual(r_override.returncode, 0, r_override.stdout + r_override.stderr)
            data = json.loads(r_override.stdout)
            self.assertEqual(data["today"], "2026-12-21")

            for bad_date in ("2026-13-01", "2026/12/21", "2026-2-3", "invalid"):
                r_bad = self.run_next_step(tmp, "--today", bad_date)
                self.assertEqual(r_bad.returncode, 1, f"expected exit 1 for {bad_date}")

    def test_missing_or_unparseable_files_in_single_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            only_profile = ws / "learning" / "only-profile"
            write_profile(only_profile)
            r1 = self.run_next_step(str(only_profile))
            self.assertEqual(r1.returncode, 1)
            self.assertIn("roadmap.md", r1.stdout + r1.stderr)

            only_roadmap = ws / "learning" / "only-roadmap"
            write_roadmap(only_roadmap, [(1, "模块一", "无", "🔲 未开始", "证据", "[[notes/01-m1]]")])
            r2 = self.run_next_step(str(only_roadmap))
            self.assertEqual(r2.returncode, 1)
            self.assertIn("profile.md", r2.stdout + r2.stderr)

            bad_fm = ws / "learning" / "bad-fm"
            bad_fm.mkdir(parents=True)
            (bad_fm / "profile.md").write_text("# No YAML frontmatter\n", encoding="utf-8")
            write_roadmap(bad_fm, [(1, "模块一", "无", "🔲 未开始", "证据", "[[notes/01-m1]]")])
            r3 = self.run_next_step(str(bad_fm))
            self.assertEqual(r3.returncode, 1)
            self.assertIn("frontmatter", r3.stdout + r3.stderr)

            r_missing = self.run_next_step(str(ws / "does-not-exist"))
            self.assertEqual(r_missing.returncode, 1)

    def test_workspace_resolution_zero_one_many_and_skip_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            # Always put an active-looking dir inside learning/archive/ to verify archive/ is skipped.
            archived = ws / "learning" / "archive" / "old-topic"
            write_profile(archived, domain="old", subdomain="topic")
            write_roadmap(archived, [(1, "旧模块", "无", "✅ 已完成", "证据", "[[notes/01-old]]")])

            # 0 active dirs -> exit 0, recommend P0 / workflow.md
            r0 = self.run_next_step(str(ws), "--today", "2026-12-21")
            self.assertEqual(r0.returncode, 0, r0.stdout + r0.stderr)
            self.assertIn("references/core/workflow.md", r0.stdout)
            self.assertIn("P0", r0.stdout)
            self.assertIn("2026-12-21", r0.stdout)
            self.assertNotIn("old-topic", r0.stdout)

            # 1 active dir -> auto-select and output full resume brief
            dba = ws / "learning" / "ops-dba"
            write_profile(
                dba,
                goal_entry="domain",
                domain="ops",
                subdomain="dba",
                extra_fields='original_goal: "能独立排查 MySQL 慢查询和死锁"',
            )
            write_roadmap(dba, [(1, "执行计划", "无", "✅ 已完成", "能读懂 EXPLAIN", "[[notes/01-explain]]")])
            r1 = self.run_next_step(str(ws), "--today", "2026-12-21", "--json")
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            d1 = json.loads(r1.stdout)
            self.assertEqual(d1["mode"], "resume")
            self.assertEqual(d1["slug"], "ops-dba")
            self.assertEqual(d1["profile"]["original_goal"], "能独立排查 MySQL 慢查询和死锁")

            # >1 active dirs -> exit 0, list candidates
            jp = ws / "learning" / "language-japanese"
            write_profile(
                jp,
                goal_entry="language",
                domain="language",
                subdomain="japanese",
                study_language="日本語",
            )
            write_roadmap(
                jp,
                [
                    (1, "五十音", "无", "✅ 已完成", "能拼读假名", "[[notes/01-kana]]"),
                    (2, "基础助词", "#1", "🔲 未开始", "能区分 は/が", "[[notes/02-particles]]"),
                ],
            )
            r2 = self.run_next_step(str(ws), "--today", "2026-12-21")
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            self.assertIn("ops-dba", r2.stdout)
            self.assertIn("language-japanese", r2.stdout)
            self.assertIn("✅1/1", r2.stdout)
            self.assertIn("✅1/2", r2.stdout)
            self.assertIn("日本語", r2.stdout)
            self.assertNotIn("old-topic", r2.stdout)

            r2_json = self.run_next_step(str(ws / "learning"), "--today", "2026-12-21", "--json")
            d2 = json.loads(r2_json.stdout)
            self.assertEqual(d2["mode"], "candidates")
            self.assertEqual(d2["active_dirs_count"], 2)

    def test_due_review_priority_capacity_anti_spoiler_and_post_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            ldir = Path(tmp) / "learning" / "ops-dba"
            write_profile(
                ldir,
                goal_entry="role",
                domain="ops",
                subdomain="dba",
                target_role="MySQL DBA",
                lesson_pacing="two-step",
                review_session_limit="3 张卡 / 20 分钟 / 2 个模块",
                extra_fields='original_goal: "转岗做生产环境 MySQL DBA"',
            )
            write_roadmap(
                ldir,
                [
                    (1, "索引原理", "无", "✅ 已完成", "能设计联合索引", "[[notes/01-index]]"),
                    (2, "锁与并发", "#1", "⚠️ 需复习", "能分析常见锁等待", "[[notes/02-locks]]"),
                    (3, "备份与恢复", "#1", "✅ 已完成", "能执行 PITR 恢复", "[[notes/03-backup]]"),
                    (4, "参数调优", "#2", "✅ 已完成", "能调整缓冲池", "[[notes/04-params]]"),
                    (5, "复制架构", "#3", "🔵 进行中", "能搭主从复制", "[[notes/05-repl]]"),
                    (6, "高可用切换", "#5", "🔲 未开始", "能完成切换演练", "[[notes/06-ha]]"),
                    (7, "冷门工具", "无", "⏭️ 跳过", "按需跳过", "[[notes/07-skip]]"),
                ],
            )

            secret_token_1 = "SECRET_ANSWER_TOKEN_ALPHA_991"
            secret_token_2 = "SECRET_ANSWER_TOKEN_BETA_882"
            secret_token_3 = "SECRET_ANSWER_TOKEN_GAMMA_773"

            # Module 1: status=done, review_due <= today (must NOT downgrade ✅ in progress!), stage 2 -> +7d
            # Card 1a: 已通过 R2 (must skip)
            # Card 1b: 普通待测 (priority 3), 8 分钟
            write_note(
                ldir,
                "notes/01-index.md",
                frontmatter="""
domain: "ops-dba"
module: "index"
status: done
created: "2026-10-01"
last_reviewed: "2026-10-15"
review_due: "2026-10-20"
review_stage: 2
""",
                body=f"""
# 索引原理

## 复习卡片

### 第 1 课：最左前缀
- 状态：已通过 R2
- 上下文：联合索引匹配顺序
- 预计用时：5 分钟
- 提示问题：什么时候失效？
- 答案要点：{secret_token_1}
- 回链：[[notes/01-index#第 1 课]]

### 第 2 课：回表成本
- 状态：待测
- 上下文：二级索引查询回表
- 预计用时：8 分钟
- 提示问题：为什么扫描行数多时优化器改走全表扫描？
- 答案要点：{secret_token_1}
  - 隐含要点：{secret_token_1}_NESTED
- 回链：[[notes/01-index#第 2 课]]
""",
            )

            # Module 2: status=review with review_due: null (must be treated as due, null sorts oldest!)
            # Card 2a: ⚠️ 需补测 (priority 0), 7 分钟
            write_note(
                ldir,
                "notes/02-locks.md",
                frontmatter="""
domain: "ops-dba"
module: "locks"
status: review
created: "2026-10-05"
last_reviewed: "2026-11-01"
review_due: null
review_stage: 1
""",
                body=f"""
# 锁与并发

## 复习卡片

### 第 1 课：死锁处理
- 状态：⚠️ 需补测
- 上下文：线上事务更新冲突
- 预计用时：7 分钟
- 提示问题：遇到死锁告警后先查什么视图，如何避免生产长事务扩大锁范围？
  请分两步说明。
- 答案要点：{secret_token_2}
  ```sql
  -- {secret_token_2}_CODE
  SHOW ENGINE INNODB STATUS;
  ```
- 回链：[[notes/02-locks#第 1 课]]
""",
            )

            # Module 3: status=done, review_due=2026-11-05 (<= today), stage 3 -> +14d
            # Card 3a: safety-critical ("PITR"), priority 1, 6 分钟
            write_note(
                ldir,
                "notes/03-backup.md",
                frontmatter="""
domain: "ops-dba"
module: "backup"
status: done
created: "2026-10-10"
last_reviewed: "2026-10-20"
review_due: "2026-11-05"
review_stage: 3
""",
                body=f"""
# 备份与恢复

## 复习卡片

### 第 1 课：PITR 时间点恢复
- 状态：待测
- 上下文：误删表后的全备 + binlog 恢复
- 预计用时：6 分钟
- 提示问题：执行 PITR 恢复时如何避免重放误删 SQL？
- 答案要点：{secret_token_3}
- 回链：[[notes/03-backup#第 1 课]]
""",
            )

            # Module 4: status=done, review_due=2026-11-01, Card 4a: ⏳ 因容量顺延 (priority 2), 5 分钟
            write_note(
                ldir,
                "notes/04-params.md",
                frontmatter="""
domain: "ops-dba"
module: "params"
status: done
created: "2026-10-12"
last_reviewed: "2026-10-20"
review_due: "2026-11-01"
review_stage: 4
""",
                body=f"""
# 参数调优

## 复习卡片

### 第 1 课：innodb_buffer_pool_size
- 状态：⏳ 因容量顺延
- 上下文：内存规划
- 预计用时：5 分钟
- 提示问题：该参数一般占物理内存多大比例？
- 答案要点：{secret_token_3}_BP
- 回链：[[notes/04-params#第 1 课]]
""",
            )

            # Module 5: 🔵 active lesson
            write_note(
                ldir,
                "notes/05-repl.md",
                frontmatter="""
domain: "ops-dba"
module: "repl"
status: learning
created: "2026-11-10"
last_reviewed: null
review_due: null
review_stage: null
""",
                body="""
# 复制架构

## 课程进度

- 当前课次：第 2 课——GTID 复制配置
- 当前环节：第 1 轮学练完成，待实操反馈
- 已完成：第 1 课（传统位点复制）
- 未解决问题：从库延迟排查步骤待演练
- 下一步：请用户贴出 SHOW REPLICA STATUS 输出后进入第 2 轮自测
""",
            )

            # Extra unlinked note in notes/ with future review_due (should NOT be due today)
            write_note(
                ldir,
                "notes/99-extra-future.md",
                frontmatter="""
domain: "ops-dba"
module: "extra"
status: done
created: "2026-12-01"
last_reviewed: "2026-12-18"
review_due: "2026-12-25"
review_stage: 1
""",
                body="""
# 额外笔记

## 复习卡片

### 未来卡片
- 状态：待测
- 上下文：未来才到期
- 预计用时：5 分钟
- 提示问题：不应今天出现
- 答案要点：FUTURE_SECRET
- 回链：[[notes/99-extra-future]]
""",
            )

            # Extra unlinked note in notes/ that IS due today (review_due == today)
            write_note(
                ldir,
                "notes/98-extra-due.md",
                frontmatter="""
domain: "ops-dba"
module: "extra-due"
status: done
created: "2026-11-01"
last_reviewed: "2026-12-14"
review_due: "2026-12-21"
review_stage: 1
""",
                body=f"""
# 额外到期笔记

## 复习卡片

### 额外卡
- 状态：待测
- 上下文：补充运维检查
- 预计用时：5 分钟
- 提示问题：如何核查磁盘空间？
- 答案要点：{secret_token_3}_EXTRA
- 回链：[[notes/98-extra-due]]
""",
            )

            r_text = self.run_next_step(str(ldir), "--today", "2026-12-21")
            r_json = self.run_next_step(str(ldir), "--today", "2026-12-21", "--json")
            self.assertEqual(r_text.returncode, 0, r_text.stdout + r_text.stderr)
            self.assertEqual(r_json.returncode, 0, r_json.stdout + r_json.stderr)

            # ANTI-SPOILER & NO-BLAMING-WORDS assertions on both stdout and JSON
            for out in (r_text.stdout, r_json.stdout):
                self.assertNotIn(secret_token_1, out)
                self.assertNotIn(secret_token_2, out)
                self.assertNotIn(secret_token_3, out)
                self.assertNotIn("答案要点", out)
                self.assertNotIn("逾期", out)

            data = json.loads(r_json.stdout)
            self.assertEqual(data["today"], "2026-12-21")
            # ✅ modules must NEVER be downgraded because review_due <= today
            self.assertEqual(data["progress"]["counts"]["✅"], 3)
            self.assertEqual(data["progress"]["counts"]["🔵"], 1)
            self.assertEqual(data["progress"]["counts"]["⚠️"], 1)
            self.assertEqual(data["progress"]["counts"]["🔲"], 1)
            self.assertEqual(data["progress"]["counts"]["⏭️"], 1)
            self.assertEqual(data["progress"]["summary"], "✅3/7")

            # Due cards order:
            # 0: #2 (⚠️ 需补测, priority 0)
            # 1: #3 (safety-critical PITR, priority 1)
            # 2: #4 (⏳ 因容量顺延, priority 2) -> deferred because max_modules=2!
            # 3: #1 (ordinary 待测, priority 3, review_due 2026-10-20) -> deferred because max_modules=2!
            # 4: #98 (ordinary 待测, priority 3, review_due 2026-12-21) -> deferred because max_modules=2!
            self.assertEqual(data["due_cards_total"], 5)
            sel = data["selected_queue"]
            self.assertEqual([c["module_number"] for c in sel], [2, 3])
            self.assertTrue(sel[0]["safety_critical"])  # 死锁 + 生产
            self.assertTrue(sel[1]["safety_critical"])  # PITR
            self.assertEqual(sel[0]["priority"], 0)
            self.assertEqual(sel[1]["priority"], 1)
            self.assertIn("请分两步说明。", sel[0]["prompt"])

            deff = data["deferred_queue"]
            self.assertEqual([c["module_number"] for c in deff], [4, 1, 98])

            # Post-pass schedules strictly anchored on today=2026-12-21
            sel_sched = {s["module_number"]: s for s in data["selected_module_schedules"]}
            self.assertEqual(sel_sched[2]["next_stage"], 2)
            self.assertEqual(sel_sched[2]["next_review_due"], "2026-12-24")  # +3d
            self.assertEqual(sel_sched[2]["retry_min_review_due"], "2026-12-22")  # +1d
            self.assertEqual(sel_sched[3]["next_stage"], 4)
            self.assertEqual(sel_sched[3]["next_review_due"], "2027-01-04")  # +14d
            self.assertEqual(sel_sched[3]["retry_min_review_due"], "2026-12-22")

            # Staggered suggested_review_due strictly from today (not stale 2026-11-01 / 2026-10-20)
            def_sched = data["deferred_module_schedules"]
            self.assertEqual(
                [(s["module_number"], s["suggested_review_due"]) for s in def_sched],
                [(4, "2026-12-22"), (1, "2026-12-23"), (98, "2026-12-24")],
            )

            # Active lesson cursor
            self.assertEqual(len(data["active_lessons"]), 1)
            cursor = data["active_lessons"][0]["cursor"]
            self.assertEqual(cursor["当前课次"], "第 2 课——GTID 复制配置")
            self.assertEqual(cursor["当前环节"], "第 1 轮学练完成，待实操反馈")
            self.assertIn("SHOW REPLICA STATUS", cursor["下一步"])
            self.assertEqual(cursor["未解决问题"], "从库延迟排查步骤待演练")

            # Prioritizes review references
            self.assertIn("references/core/review.md", data["recommended_references"])
            self.assertIn("references/core/lesson-delivery.md", data["recommended_references"])

    def test_first_card_exceeding_max_minutes_and_stage_transitions(self):
        with tempfile.TemporaryDirectory() as tmp:
            ldir = Path(tmp) / "learning" / "dev-go"
            write_profile(
                ldir,
                goal_entry="domain",
                domain="dev",
                subdomain="go",
                review_session_limit="3 张卡 / 10 分钟 / 2 个模块",
            )
            write_roadmap(
                ldir,
                [
                    (1, "并发模型", "无", "✅ 已完成", "能写 channel", "[[notes/01-conc]]"),
                    (2, "内存逃逸", "#1", "✅ 已完成", "能分析逃逸", "[[notes/02-escape]]"),
                ],
            )
            # Mod 1: stage 4 -> mastered (null), 15 min card (> max_minutes=10, must still be allowed as 1st card!)
            write_note(
                ldir,
                "notes/01-conc.md",
                frontmatter="""
domain: "dev-go"
module: "conc"
status: done
created: "2026-10-01"
last_reviewed: "2026-11-20"
review_due: "2026-12-04"
review_stage: 4
""",
                body="""
# 并发模型

## 复习卡片

### 卡片 A（大卡）
- 状态：待测
- 上下文：高风险并发退出
- 预计用时：15 分钟
- 提示问题：如何避免 goroutine 泄漏？
- 答案要点：SUPER_SECRET_1
- 回链：[[notes/01-conc]]

### 卡片 B（同模块顺延）
- 状态：待测
- 上下文：select 语义
- 预计用时：5 分钟
- 提示问题：多个 case 就绪时怎么选？
- 答案要点：SUPER_SECRET_2
- 回链：[[notes/01-conc]]
""",
            )
            # Mod 2: stage 1 -> R2 (+3d), null due sorts after priority 1? Here Mod 1 has "高风险" (prio 1), Mod 2 is prio 3.
            write_note(
                ldir,
                "notes/02-escape.md",
                frontmatter="""
domain: "dev-go"
module: "escape"
status: done
created: "2026-10-05"
last_reviewed: null
review_due: "2026-10-06"
review_stage: 1
""",
                body="""
# 内存逃逸

## 复习卡片

### 卡片 C
- 状态：待测
- 上下文：栈与堆分配
- 预计用时：5 分钟
- 提示问题：何时发生逃逸？
- 答案要点：SUPER_SECRET_3
- 回链：[[notes/02-escape]]
""",
            )

            r = self.run_next_step(str(ldir), "--today", "2026-12-21", "--json")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("SUPER_SECRET", r.stdout)
            data = json.loads(r.stdout)

            # 1st card allowed despite 15 > 10; 2nd (older review_due 2026-10-06) & 3rd (2026-12-04) deferred
            self.assertEqual(len(data["selected_queue"]), 1)
            self.assertEqual(data["selected_queue"][0]["title"], "卡片 A（大卡）")
            self.assertEqual(data["selected_queue"][0]["estimated_minutes"], 15)
            self.assertEqual([c["title"] for c in data["deferred_queue"]], ["卡片 C", "卡片 B（同模块顺延）"])

            # Mod 1 is in selected_queue AND has deferred card B -> not repeated in deferred_module_schedules
            sched1 = data["selected_module_schedules"][0]
            self.assertEqual(sched1["current_stage"], 4)
            self.assertEqual(sched1["next_status"], "mastered")
            self.assertIsNone(sched1["next_stage"])
            self.assertIsNone(sched1["next_review_due"])
            self.assertTrue(sched1["has_deferred_cards"])
            self.assertEqual(sched1["partial_defer_review_due"], "2026-12-22")

            # Only Mod 2 is deferred-only -> suggested_review_due = today + 1d
            self.assertEqual(len(data["deferred_module_schedules"]), 1)
            self.assertEqual(data["deferred_module_schedules"][0]["module_number"], 2)
            self.assertEqual(data["deferred_module_schedules"][0]["suggested_review_due"], "2026-12-22")

    def test_tie_break_order_and_next_planned_module_with_prerequisites(self):
        with tempfile.TemporaryDirectory() as tmp:
            ldir = Path(tmp) / "learning" / "language-en"
            write_profile(
                ldir,
                goal_entry="language",
                domain="language",
                subdomain="english",
                study_language="English",
            )
            write_roadmap(
                ldir,
                [
                    (1, "语音基础", "无", "✅ 已完成", "能读音标", "[[notes/01-phonetics]]"),
                    (2, "跳过模块", "无", "⏭️ 跳过", "已掌握跳过", "[[notes/02-skip]]"),
                    (3, "未满足前置的高阶", "#1, #4", "🔲 未开始", "需要前置4", "[[notes/03-adv]]"),
                    (4, "核心句型", "#1, #2", "🔲 未开始", "能造常用句", "[[notes/04-core]]"),
                ],
            )
            # No due reviews, no 🔵 -> should identify #4 (first 🔲 with satisfied deps #1 ✅ and #2 ⏭️)
            write_note(
                ldir,
                "notes/01-phonetics.md",
                frontmatter="""
domain: "language-en"
module: "phonetics"
status: mastered
created: "2026-10-01"
last_reviewed: "2026-12-01"
review_due: null
review_stage: 4
""",
                body="# 语音基础\n",
            )
            r = self.run_next_step(str(ldir), "--today", "2026-12-21", "--json")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(data["due_cards_total"], 0)
            self.assertEqual(data["active_lessons"], [])
            self.assertIsNotNone(data["next_planned_module"])
            self.assertEqual(data["next_planned_module"]["module_number"], 4)
            self.assertIn("references/core/lesson-delivery.md", data["recommended_references"])
            self.assertIn("references/core/notes.md", data["recommended_references"])
            self.assertIn("references/core/language-and-localization.md", data["recommended_references"])

    def test_null_review_due_sorts_oldest_and_safety_keywords_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            ldir = Path(tmp) / "learning" / "sec-app"
            write_profile(ldir, domain="security", subdomain="appsec")
            write_roadmap(
                ldir,
                [
                    (1, "模块一", "无", "⚠️ 需复习", "证据", "[[notes/01-m1]]"),
                    (2, "模块二", "无", "⚠️ 需复习", "证据", "[[notes/02-m2]]"),
                ],
            )
            # Mod 1 has explicit review_due=2026-12-01; Mod 2 has review_due=null -> Mod 2 must sort before Mod 1!
            write_note(
                ldir,
                "notes/01-m1.md",
                frontmatter="""
domain: "sec-app"
module: "m1"
status: review
created: "2026-10-01"
review_due: "2026-12-01"
review_stage: 1
""",
                body="""
# 模块一

## 复习卡片

### 普通卡
- 状态：⚠️ 需补测
- 上下文：常规概念
- 预计用时：没有写数字
- 提示问题：解释概念
- 答案要点：SECRET_M1
- 回链：[[notes/01-m1]]
""",
            )
            write_note(
                ldir,
                "notes/02-m2.md",
                frontmatter="""
domain: "sec-app"
module: "m2"
status: review
created: "2026-10-01"
review_due: null
review_stage: 2
""",
                body="""
# 模块二

## 复习卡片

### 红线检查
- 状态：⚠️ 需补测
- 上下文：权限校验
- 预计用时：4 分钟
- 提示问题：为什么这是安全关键操作？
- 答案要点：SECRET_M2
- 回链：[[notes/02-m2]]
""",
            )
            r = self.run_next_step(str(ldir), "--today", "2026-12-21", "--json")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(r.stdout)
            sel = data["selected_queue"]
            self.assertEqual([c["module_number"] for c in sel], [2, 1])
            self.assertTrue(sel[0]["safety_critical"])
            self.assertFalse(sel[1]["safety_critical"])
            self.assertEqual(sel[1]["estimated_minutes"], 5)  # default when unparseable

    def test_validate_structure_original_goal_placeholder_and_backward_compat(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            # 1. Legacy profile without original_goal stays valid
            legacy = ws / "learning" / "legacy"
            write_profile(legacy)
            write_roadmap(legacy, [(1, "模块一", "无", "🔲 未开始", "能完成操作", "[[notes/01-m1]]")])
            r_legacy = self.run_validate(legacy)
            self.assertEqual(r_legacy.returncode, 0, r_legacy.stdout + r_legacy.stderr)

            # 2. Filled original_goal passes
            filled = ws / "learning" / "filled"
            write_profile(filled, extra_fields='original_goal: "我想系统学会 PostgreSQL 索引与备份"')
            write_roadmap(filled, [(1, "模块一", "无", "🔲 未开始", "能完成操作", "[[notes/01-m1]]")])
            r_filled = self.run_validate(filled)
            self.assertEqual(r_filled.returncode, 0, r_filled.stdout + r_filled.stderr)

            # 3. Template placeholder original_goal fails
            placeholder = ws / "learning" / "placeholder"
            write_profile(placeholder, extra_fields='original_goal: "<用户首次提出学习目标时的原话>"')
            write_roadmap(placeholder, [(1, "模块一", "无", "🔲 未开始", "能完成操作", "[[notes/01-m1]]")])
            r_ph = self.run_validate(placeholder)
            self.assertEqual(r_ph.returncode, 1, r_ph.stdout + r_ph.stderr)
            self.assertIn("original_goal", r_ph.stdout)

    def test_direct_subdirs_without_learning_folder_and_misconception_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            # Direct subdirs without learning/ wrapper, plus archive/
            write_profile(ws / "archive" / "old", domain="old", subdomain="x")
            write_roadmap(ws / "archive" / "old", [(1, "旧", "无", "✅ 已完成", "证据", "[[notes/01-old]]")])

            a = ws / "alpha"
            write_profile(a, goal_entry="software", domain="dev", subdomain="tools", software_product="Excel")
            write_roadmap(a, [(1, "透视表", "无", "✅ 已完成", "能建透视表", "[[notes/01-pivot]]")])
            write_note(
                a,
                "notes/01-pivot.md",
                frontmatter="""
domain: "alpha"
module: "pivot"
status: done
created: "2026-10-01"
last_reviewed: "2026-11-01"
review_due: "2026-11-04"
review_stage: 1
""",
                body="""
# 透视表

## 复习卡片

### 第 1 课：分组统计
- 状态：待测
- 上下文：按月份聚合销售明细
- 预计用时：3 分钟
- 提示问题：为什么日期列不能直接按月分组？
- 对应误区/边界：文本型日期看似日期实则无法触发自动分组
- 答案要点：SECRET_PIVOT_ANSWER
- 回链：[[notes/01-pivot#第 1 课]]
""",
            )
            # Single direct subdir auto-selected
            r_single = self.run_next_step(str(ws), "--today", "2026-12-21", "--json")
            self.assertEqual(r_single.returncode, 0, r_single.stdout + r_single.stderr)
            self.assertNotIn("SECRET_PIVOT_ANSWER", r_single.stdout)
            d = json.loads(r_single.stdout)
            self.assertEqual(d["mode"], "resume")
            self.assertEqual(d["slug"], "alpha")
            card = d["selected_queue"][0]
            self.assertEqual(card["estimated_minutes"], 3)
            self.assertEqual(card["prompt"], "为什么日期列不能直接按月分组？")
            self.assertEqual(card["backlink"], "[[notes/01-pivot#第 1 课]]")
            self.assertNotIn("文本型日期", card["prompt"])
            # R1 -> R2 (+3d)
            self.assertEqual(d["selected_module_schedules"][0]["next_review_due"], "2026-12-24")

            # Add second direct subdir -> candidates mode
            b = ws / "beta"
            write_profile(b, goal_entry="domain", domain="ops", subdomain="net")
            write_roadmap(b, [(1, "TCP", "无", "🔲 未开始", "能抓包", "[[notes/01-tcp]]")])
            r_multi = self.run_next_step(str(ws), "--today", "2026-12-21", "--json")
            self.assertEqual(r_multi.returncode, 0, r_multi.stdout + r_multi.stderr)
            dm = json.loads(r_multi.stdout)
            self.assertEqual(dm["mode"], "candidates")
            self.assertEqual([c["slug"] for c in dm["candidates"]], ["alpha", "beta"])


if __name__ == "__main__":
    unittest.main()
