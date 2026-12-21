# 状态文件 Schema（读写前必读）

## 目录结构

```
./learning/<学习目标slug>/
├── profile.md          # 学习者档案（P0 产出）
├── research-notes.md   # 调研记录（P1 产出，可选）
├── knowledge-map.md    # 知识地图（P2 产出）
├── roadmap.md          # 学习路径（P3 产出，进度唯一权威来源）
├── notes/              # 模块笔记（P4）
│   └── <序号>-<模块slug>.md
└── review-log.md       # 复盘日志（P5，追加写）
```

## 命名规则

- **学习目标slug**：小写连字符；普通领域路线如 `ops-dba`、`dev-backend`，语言路线如 `language-english`，软件路线如 `software-excel`；岗位/任务路线遇到同一主领域下的目录冲突时，可追加简短目标 slug，如 `dev-backend-data-analyst`。无细分时用主目标名。
- **模块slug**：模块名英文化小写连字符，如 `innodb-storage`；无法英文化时用拼音。
- **笔记文件**：`notes/<两位序号>-<模块slug>.md`，序号取 `roadmap.md` 模块表 `#` 列（重排联动规则见 `notes.md`）。

## schema_version

- 当前版本：`1`。
- `profile.md` 与 `roadmap.md` 的 YAML frontmatter [MUST] 含 `schema_version: 1`。
- `knowledge-map.md`、`research-notes.md`、`notes/*.md` 与 `review-log.md` 不使用 `schema_version`；它们按各自内容规范维护。
- 读到的版本低于当前版本时，先按迁移规则升级再写入；高于当前版本时停止写入并提示用户 skill 需要升级。
- Schema 字段的版本迁移规则：v1 为首版，目前没有旧 schema 的自动迁移；后续版本变更在此追加说明。
- 旧学习目录的状态与复习字段人工迁移见 `references/core/migration-v1.md`。

## 各文件关键字段

### profile.md（frontmatter）

| 字段 | 含义 |
|---|---|
| `schema_version` | 固定 1 |
| `goal_entry` | 目标入口：`role` / `task` / `domain` / `language` / `software`；旧档案可省略 |
| `original_goal` | 用户首次提出学习目标时的原话，冻结保留（仅在用户明确改目标时更新），用于复盘或调路线时对照防漂移；可选，旧档案缺少仍有效 |
| `domain` / `subdomain` | 主领域 / 主细分，用于目录定位；不表示跨领域路线的完整范围 |
| `target_role` | 目标岗位/岗位族；无明确岗位目标时可省略或填 `不适用` |
| `industry_context` | 目标行业或业务情境；仅在会改变能力结构时填写，否则可省略 |
| `study_language` | 语言学习路线的目标语言；其他路线可省略 |
| `support_language` | 讲解与文件正文的辅助语言；语言学习默认当前对话语言，可由用户指定 |
| `learning_purpose` | 学习用途/真实场景；可选，不等同目标层级 |
| `software_product` / `software_version` / `software_platform` | 软件路线的产品与环境；未知版本可按明确标注的假设处理 |
| `primary_version` / `comparison_versions` / `version_purpose` | 多版本技术路线的主版本、对照/目标版本与学习目的（日常运维/对比理解/迁移或升级）；单版本路线可省略，规则见 `references/core/versioned-learning.md` |
| `goal_level` | `aware`（了解）/ `usable`（能用）/ `master`（精通） |
| `baseline` | 现有基础描述 |
| `time_budget` | 每周可投入时长；可选，未提供时写 `未提供` 或省略，不估算周期 |
| `review_session_limit` | 单次复习容量上限（如 `3 张卡 / 20 分钟`）；可选，省略时按 `references/core/review.md` 默认上限执行 |
| `lesson_pacing` | 课次交互节奏：`auto`（默认，按课型自适应）/ `two-step`（固定两轮：先学练再自测）/ `single-step`（固定单轮）；可选，规则见 `references/core/lesson-delivery.md` |
| `jurisdiction` | 法律、监管等强辖区差异主题的适用国家/地区；其他主题可省略 |
| `created` / `updated` | 日期（YYYY-MM-DD） |

### research-notes.md（P1 调研记录）

按 `templates/research-notes.md` 与 `references/core/source-policy.md` 逐条记录信源类别、来源名称、可访问链接或书目信息、适用领域/版本/司法辖区、核对日期，以及该来源支持的具体结论；历史官方资料需记录原版本和存档出处。无法确认的发布日期或适用范围明确写“未确认”，不得猜测。

### roadmap.md（模块状态表）

- 每个模块一行（共 6 列，表头首列固定为 `#`）：`| # | 模块 | 前置 | 状态 | 掌握证据 | 笔记 |`
- `前置` 填 `无`（本地化可写 `None` / `N/A`）或模块编号列表/范围（如 `#1, #2`、`#1–#3`）；依赖必须指向存在的模块，且不能形成循环。
- 状态枚举（以图标作为机器可读前缀，后面可留空或接任意 `support_language` 标签）：`🔲 未开始` / `🔵 进行中` / `✅ 已完成` / `⚠️ 需复习` / `⏭️ 跳过`
- **roadmap.md 是进度的唯一权威来源**，任何进度变化必须更新它，不得只在对话中口头记录。
- 笔记状态与路线表映射：`planned` → `🔲`；`learning` → `🔵`；`done` 与 `mastered` → `✅`；`review` → `⚠️`。路线表为权威来源，笔记状态是同步副本；`⏭️` 模块不要求保留笔记。
- **`✅ 已完成` 不因例行复习日期到来而降级**：`review_due` 到期时仍保持 `done` / `✅` 并进入复习队列；因单次容量上限顺延也不降级；只有复习中发现需补教的实质缺口时，才改为 `review` / `⚠️`。
- `done` / `review` 笔记的 frontmatter 用 `review_stage`（1–4）、`last_reviewed`（最近一次实际复习日期 `YYYY-MM-DD`，首次复习前为 `null`，旧笔记可省略）与 `review_due`（下一次计划复习日期）记录**模块级**复习进度；模块内各张卡片的通过/需补测/顺延状态记在 `## 复习卡片` 的卡片条目上，全部卡片通过当前轮次才推进 `review_stage`。新的 `review_due` 一律以实际完成学习/复习/续学当天为起点加间隔，不得早于 `created`，也不得早于或等于 `last_reviewed`（严禁基于旧的过期 `review_due` 累加）。`planned` / `learning` 阶段上述复习字段填 `null` 或省略；`passes_in_stage` 是旧版可选字段，新建笔记不需要它。

## 一致性规则 [MUST]

- `target_role` 与 `industry_context` 是可选字段；旧档案缺少它们仍可读取和续学，不要求批量迁移。
- 新增的目标入口、`original_goal`（原始目标原话）、目标/辅助语言、学习目的和软件环境字段均为可选字段；旧档案仍可读取，继续沿用已存的目标与领域信息。
- 跨领域、语言或软件路线的完整模块清单只维护在 `knowledge-map.md` 与 `roadmap.md`；`profile.md` 记录目标和主入口，不重复维护模块列表。续学时综合岗位、任务、目标语言、软件产品和主领域匹配。
- 同一用户有不同岗位或任务目标时，分别维护独立学习目录；不得因主领域相同而合并路线或覆盖原档案。
- 不因路线完成、长期未更新或新目标出现而自动归档。用户明确要求归档时，将整目录移至 `./learning/archive/<slug>/` 并保留内部文件；默认续学匹配只检索 `./learning/` 下的活动目录，只有用户明确要恢复归档路线时才检索 `archive/`。
- 写状态文件前确认路径与 schema_version 正确。
- 同一信息只存一处（如模块状态只在 roadmap.md，笔记 frontmatter 的 `status` 与其保持同步）。
- 发现两处不一致时，以 roadmap.md 为准修正另一处，并在 review-log.md 记录。

## 隐私与敏感材料边界

- 不把密码、访问令牌、私钥、Cookie、个人身份信息或完整的机密内部文档写入学习状态文件。
- 学习确需使用受限材料时，只记录脱敏后的必要结论、材料标题和用户可访问的位置；不要把原文复制到 `research-notes.md`。
- 未经用户明确要求，不把学习状态或内部材料发送到外部服务；使用联网信源时只查询完成任务所需的最少信息。
