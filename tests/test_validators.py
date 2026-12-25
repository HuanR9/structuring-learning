#!/usr/bin/env python3
"""Guardrail unit tests for validate_skill.py and validate_structure.py."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATE_SKILL = REPO_ROOT / "scripts/validate_skill.py"
VALIDATE_STRUCTURE = REPO_ROOT / "scripts/validate_structure.py"


def make_learning_dir(root: Path, note_frontmatter: str, roadmap_status: str = "✅ 已完成") -> Path:
    ldir = root / "learning" / "ops-dba"
    (ldir / "notes").mkdir(parents=True, exist_ok=True)
    (ldir / "profile.md").write_text(
        """---
schema_version: 1
goal_entry: "domain"
domain: "ops"
subdomain: "dba"
goal_level: "usable"
baseline: "有基础 SQL 经验"
created: "2026-11-15"
updated: "2026-12-17"
---

# 学习者档案：MySQL DBA
""",
        encoding="utf-8",
    )
    (ldir / "knowledge-map.md").write_text(
        """# 知识地图：MySQL DBA

> 结构模式：层级树 ｜ 生成日期：2026-11-15 ｜ 版本：v1

## 结构

```text
MySQL DBA
└── L1 基础（能独立定位慢查询）
```
""",
        encoding="utf-8",
    )
    (ldir / "roadmap.md").write_text(
        f"""---
schema_version: 1
domain: "ops-dba"
created: "2026-11-15"
updated: "2026-12-17"
---

# 学习路径：MySQL DBA

## 模块表

| # | 模块 | 前置 | 状态 | 掌握证据 | 笔记 |
|---|---|---|---|---|---|
| 1 | SQL 执行计划 | 无 | {roadmap_status} | 能读懂 EXPLAIN 输出定位慢 SQL | [[notes/01-explain]] |
""",
        encoding="utf-8",
    )
    (ldir / "review-log.md").write_text(
        "# 复盘日志：ops-dba\n\n> 追加写，不覆盖。\n",
        encoding="utf-8",
    )
    (ldir / "notes" / "01-explain.md").write_text(
        f"""---
{note_frontmatter.strip()}
---

# SQL 执行计划

## 课程进度
- 当前课次：第 1 课
- 当前环节：本模块已完成
""",
        encoding="utf-8",
    )
    return ldir


class ValidatorTests(unittest.TestCase):
    def run_cmd(self, script: Path, target: Path, *extra_args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(script), str(target), *extra_args],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_validate_skill_passes_cleanly(self):
        r = self.run_cmd(VALIDATE_SKILL, REPO_ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("0 个结构错误, 0 个内容警告", r.stdout)

    def test_overdue_unreviewed_note_remains_valid(self):
        """A note completed a month ago and not yet reviewed must remain valid before resuming."""
        with tempfile.TemporaryDirectory() as tmp:
            ldir = make_learning_dir(
                Path(tmp),
                """
domain: "ops-dba"
module: "explain"
status: done
created: "2026-11-15"
last_reviewed: null
review_due: "2026-11-18"
review_stage: 2
""",
            )
            r = self.run_cmd(VALIDATE_STRUCTURE, ldir)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_rejects_review_due_computed_from_stale_date_after_month_gap(self):
        """Regression: reviewing on 2026-12-17 must NOT schedule review_due based on old 2026-11-18."""
        with tempfile.TemporaryDirectory() as tmp:
            ldir = make_learning_dir(
                Path(tmp),
                """
domain: "ops-dba"
module: "explain"
status: done
created: "2026-11-15"
last_reviewed: "2026-12-17"
review_due: "2026-11-25"
review_stage: 3
""",
            )
            r = self.run_cmd(VALIDATE_STRUCTURE, ldir)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("review_due (2026-11-25) 早于或等于最近复习日期 last_reviewed (2026-12-17)", r.stdout)

    def test_rejects_review_due_equal_to_last_reviewed(self):
        with tempfile.TemporaryDirectory() as tmp:
            ldir = make_learning_dir(
                Path(tmp),
                """
domain: "ops-dba"
module: "explain"
status: review
created: "2026-11-15"
last_reviewed: "2026-12-17"
review_due: "2026-12-17"
review_stage: 2
""",
                roadmap_status="⚠️ 需复习",
            )
            r = self.run_cmd(VALIDATE_STRUCTURE, ldir)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("早于或等于最近复习日期 last_reviewed", r.stdout)

    def test_rejects_dates_before_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            ldir = make_learning_dir(
                Path(tmp),
                """
domain: "ops-dba"
module: "explain"
status: done
created: "2026-11-15"
last_reviewed: "2026-11-10"
review_due: "2026-11-12"
review_stage: 1
""",
            )
            r = self.run_cmd(VALIDATE_STRUCTURE, ldir)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("last_reviewed (2026-11-10) 早于创建日期 created (2026-11-15)", r.stdout)
            self.assertIn("review_due (2026-11-12) 早于创建日期 created (2026-11-15)", r.stdout)

    def test_accepts_post_hiatus_review_anchored_on_today(self):
        """Passing R2 review on 2026-12-17 advances to R3 with review_due = 2026-12-24."""
        with tempfile.TemporaryDirectory() as tmp:
            ldir = make_learning_dir(
                Path(tmp),
                """
domain: "ops-dba"
module: "explain"
status: done
created: "2026-11-15"
last_reviewed: "2026-12-17"
review_due: "2026-12-24"
review_stage: 3
""",
            )
            r = self.run_cmd(VALIDATE_STRUCTURE, ldir)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("0 个错误, 0 个警告 → PASS", r.stdout)

    def test_legacy_note_without_last_reviewed_remains_backward_compatible(self):
        with tempfile.TemporaryDirectory() as tmp:
            ldir = make_learning_dir(
                Path(tmp),
                """
domain: "ops-dba"
module: "explain"
status: done
created: "2026-11-15"
review_due: "2026-11-18"
review_stage: 2
""",
            )
            r = self.run_cmd(VALIDATE_STRUCTURE, ldir)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("缺少 last_reviewed", r.stdout)


    def test_validate_skill_rejects_version_mismatch_and_stale_release_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "repo"
            shutil.copytree(REPO_ROOT, copy_root, ignore=shutil.ignore_patterns(".git", "__pycache__"))

            # 1) Mismatch between SKILL.md and README.md must fail
            readme_p = copy_root / "README.md"
            orig_readme = readme_p.read_text(encoding="utf-8")
            m = re.search(r"当前版本\s+\*\*v(\d{4})\.(\d{2})\.(\d{2})\*\*", orig_readme)
            self.assertIsNotNone(m, "README.md missing version line")
            cur_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
            readme_p.write_text(
                re.sub(r"当前版本\s+\*\*v\d{4}\.\d{2}\.\d{2}\*\*", "当前版本 **v2000.01.01**", orig_readme),
                encoding="utf-8",
            )
            r_mismatch = self.run_cmd(copy_root / "scripts/validate_skill.py", copy_root)
            self.assertEqual(r_mismatch.returncode, 1, r_mismatch.stdout + r_mismatch.stderr)
            self.assertIn("版本不一致", r_mismatch.stdout)

            # 2) Restore matching version: passes matching --require-date, fails stale date
            readme_p.write_text(orig_readme, encoding="utf-8")
            r_match = self.run_cmd(copy_root / "scripts/validate_skill.py", copy_root, "--require-date", cur_date)
            self.assertEqual(r_match.returncode, 0, r_match.stdout + r_match.stderr)

            r_stale = self.run_cmd(copy_root / "scripts/validate_skill.py", copy_root, "--require-date", "2099-01-01")
            self.assertEqual(r_stale.returncode, 1, r_stale.stdout + r_stale.stderr)
            self.assertIn("版本日期未更新为目标发布日", r_stale.stdout)

    def test_validate_skill_guards_web_chat_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "repo"
            shutil.copytree(REPO_ROOT, copy_root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            web_doc = copy_root / "docs/web-chat-prompt.md"

            orig_web = web_doc.read_text(encoding="utf-8")

            # 1) Review intervals must stay aligned with the canonical review schedule
            web_doc.write_text(orig_web.replace("R4 +14 天", "R4 +30 天", 1), encoding="utf-8")
            r_interval = self.run_cmd(copy_root / "scripts/validate_skill.py", copy_root)
            self.assertEqual(r_interval.returncode, 1, r_interval.stdout + r_interval.stderr)
            self.assertIn("复习轮次/间隔与 references/core/review.md 不一致", r_interval.stdout)

            # 2) A pending lesson task must be preserved in the resume snapshot template
            web_doc.write_text(orig_web.replace("- 当前未完成任务原文：", ""), encoding="utf-8")
            r_snapshot = self.run_cmd(copy_root / "scripts/validate_skill.py", copy_root)
            self.assertEqual(r_snapshot.returncode, 1, r_snapshot.stdout + r_snapshot.stderr)
            self.assertIn("存档模板缺少续学所需字段", r_snapshot.stdout)
            self.assertIn("当前未完成任务原文", r_snapshot.stdout)

            # 3) Leaking local-agent-only script inside copyable prompt block must fail
            web_doc.write_text(
                orig_web.replace("【存档结束】", "请先运行 scripts/next_step.py\n【存档结束】", 1),
                encoding="utf-8",
            )
            r_leak = self.run_cmd(copy_root / "scripts/validate_skill.py", copy_root)
            self.assertEqual(r_leak.returncode, 1, r_leak.stdout + r_leak.stderr)
            self.assertIn("可复制提示词中包含本地 Agent 专用脚本或目录指令", r_leak.stdout)
            self.assertIn("next_step.py", r_leak.stdout)

            # 4) Removing docs/web-chat-prompt.md must fail
            web_doc.unlink()
            r_missing = self.run_cmd(copy_root / "scripts/validate_skill.py", copy_root)
            self.assertEqual(r_missing.returncode, 1, r_missing.stdout + r_missing.stderr)
            self.assertIn("缺少 docs/web-chat-prompt.md", r_missing.stdout)


if __name__ == "__main__":
    unittest.main()
