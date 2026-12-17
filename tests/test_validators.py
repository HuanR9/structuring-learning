#!/usr/bin/env python3
"""Guardrail unit tests for validate_skill.py and validate_structure.py."""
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
    def run_cmd(self, script: Path, target: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(script), str(target)],
            capture_output=True,
            text=True,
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


if __name__ == "__main__":
    unittest.main()
