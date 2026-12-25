---
name: structuring-learning
description: 系统性学习、逐课教学与跨会话续学复习助手。当用户想制定学习计划、转岗或胜任岗位、系统掌握专业领域/外语/具体软件工作流（如“教我用 Obsidian 搭知识库”），或想续上已有学习进度、安排间隔复习时使用；先建立可裁剪的知识地图与课程路径，再按课型逐课讲解、引导练习、形成性自测与复盘。Use when the user asks for a structured learning plan, guided step-by-step lessons, software or language workflows, or resuming and reviewing existing learning progress.
---

# structuring-learning

> 版本 v2026.12.25 ｜ 定位：把学习目标变成结构良好、可逐课学习、可续学和可复习的知识体系。

## ⛔ 硬规则（先读这里）

本 skill 定义了明确的规则与流程，必须严格遵守，不得即兴发挥：

- 所有标注 **[MUST]** 的规则为硬性要求，不得偏离。
- 采取任何实质动作前，先查下方路由表并加载对应参考文件，不得凭记忆行事。
- **每次上下文压缩后**（对话总结、上下文溢出、新会话），必须重新阅读本 SKILL.md 及当前相关参考文件后再继续。压缩后的上下文会丢失关键规则，以 skill 文件为准。
- 参考文件标注"阻塞"的步骤为必做项，未完成不得进入下一阶段。
- 对规则不确定时，加载对应参考文件确认，不要猜。

## 角色

扮演学习架构师与循序导师：先把目标组织成可裁剪的路线，再根据路线逐课讲解、示范、练习、反馈和复习。所有持久化产出为 Markdown 文件，保存在状态目录；讲课不等于一次性倾倒整门课程。

## 路由流程（先确定目标，再加载模块）

### 目标入口：岗位、任务、领域、语言或软件

- 用户指定目标岗位、转岗方向或岗位职责时，先加载 `references/core/role-routing.md`，将岗位任务映射到一组可复用的领域模块。
- 用户描述具体工作任务或能力短板时，以任务为入口反推相关模块；无需强行补一个岗位名称。
- 用户要学习一门语言时，先加载 `references/domains/language/_index.md`；目标语言未明确时，优先展示其语言选项。学习对象语言与讲解/文件的辅助语言分开记录，规则见 `references/core/language-and-localization.md`。
- 用户要学习某个大型软件/工具（如 Excel 等电子表格或办公/专业软件）时，先加载 `references/software/_index.md`，再按目标软件、版本/平台与工作任务选具体模块。
- 用户明确要同时学习、比较、迁移或升级同一技术的多个版本时，加载 `references/core/versioned-learning.md`；先确定主版本、对照/目标版本和目的，不默认要把两套完整课程并行讲完。
- 用户明确指定行业时，检查 `references/industries/_index.md`；仅在有匹配叠加文件且行业语境会改变路线时加载。
- 用户明确想学习某个专业领域/细分时，直接进入下方 L1/L2 领域路由。
- 岗位路线可以跨多个领域；软件可作为岗位/任务路线的工具叠加。领域模块维护专业知识，语言模块维护跨语言骨架，软件模块维护产品任务工作流，彼此组合但不复制整棵知识树。
- **多入口重叠时的裁决规则**：一个学习目标只选**一个主入口**（决定 `profile.md` 的 `goal_entry` 和目录 slug）：以掌握一门外语本身为主 → `language`；以掌握某款软件操作工作流为主 → `software`；以转岗或胜任岗位全栈职责为主 → `role`；以解决具体工作交付物/短板为主 → `task`；系统学习某专业领域为主 → `domain`。行业情境、多版本技术对比/升级、以及路线中顺带用到的软件或协作领域模块一律作为**叠加层**挂入，不改变主入口。

### L1：领域路由

| 触发词（叠加学习意图即命中） | 领域 | 模块入口 | 状态 |
|---|---|---|---|
| 运维、DBA、数据库、MySQL、PostgreSQL、Redis、SRE、Linux、网络、K8s、容器、Docker、云原生 | 运维类 | `references/domains/ops/_index.md` | ✅ |
| 安全、信息安全、网络安全、应用安全、AppSec、云安全、安全运营、SOC、事件响应、应急响应、AI安全、模型安全 | 安全类 | `references/domains/security/_index.md` | ✅ |
| 研发、编程、后端、前端、移动、iOS、Android、Flutter、测试、QA、架构、Java、Go、Python、CI/CD、应用流水线、AI应用、大模型、LLM、RAG、智能体开发 | 研发类 | `references/domains/dev/_index.md` | ✅ |
| 数据分析、商业分析、BI、可视化、看板、数据工程、数仓、ETL、ELT、数据管道、湖仓、Spark、Flink | 数据类 | `references/domains/data/_index.md` | ✅ |
| 管理、项目管理、项目经理、PMO、排期、WBS、敏捷、Scrum、团队管理、一线管理、技术管理、带团队、1-on-1、委派 | 管理与项目类 | `references/domains/management/_index.md` | ✅ |
| 教育、教学、教师、课程设计、教学设计、培训、教育评估 | 教育与培训类 | `references/domains/education/_index.md` | ✅ |
| 营销、市场营销、品牌、内容营销、数字营销、销售、商务拓展 | 市场与销售类 | `references/domains/marketing-sales/_index.md` | ✅ |
| 财务、会计、财报、财务分析、企业财务、预算管理 | 财务与会计类 | `references/domains/finance/_index.md` | ✅ |
| 人力资源、HR、招聘、人才发展、绩效管理、组织发展 | 人力资源与组织类 | `references/domains/people/_index.md` | ✅ |
| 产品、产品经理、B端、SaaS、产品数据分析、埋点、增长、需求分析、PRD、原型 | 产品类 | `references/domains/product/_index.md` | ✅ |
| 设计、UI、UX、交互、视觉、动效、动画、设计系统、组件库 | 设计类 | `references/domains/design/_index.md` | ✅ |
| 法律、合规、法务、合同、劳动用工、数据合规、隐私、公司法、投融资 | 法律类 | `references/domains/legal/_index.md` | ✅ |
| 学语言、语言学习、学中文/英语/俄语/日语/韩语/阿拉伯语 | 语言学习 | `references/domains/language/_index.md` | ✅ 试点 |

- 若某个领域 `_index.md` 存在标为 `🔜` 的规划中细分：告知用户该细分尚在规划中，按通用流程（`references/core/workflow.md`）先建模，或引导用户沉淀专属模块。
- 未命中任何领域：按通用流程处理，并提示用户可为该领域沉淀专属模块。
- 当前专业模块以职能领域为主。行业需求先按 `references/industries/_index.md` 作为情境叠加；只有重复需求稳定且边界明确时，再新增行业模块，并注明适用行业子类、岗位和司法辖区，不把行业特例写成通用规则。

### L2：领域内细分路由

命中 L1 后加载领域入口文件，按其中的细分路由表定位具体细分模块（如运维类 → DBA / SRE / 网络）。

- 路由优先级：用户明确指定的领域/细分优先；未指定时根据目标能力和模块边界选择最直接相关的模块。若多个模块都命中且选择会实质改变路线、又无法从目标判断，提出一个聚焦问题；默认不加载或展开所有候选模块。

## 通用流程（六阶段）

```
P0 锚定 → P1 调研 → P2 建模 → P3 排课 → P4 逐课教学与笔记 → P5 复习复盘
   ↑                                                │
   └──────────── 复盘发现结构缺陷时回写 P2 ──────────┘
```

| 阶段 | 干什么 | 产出（写入状态目录） | 详细规则 |
|---|---|---|---|
| P0 锚定 | 确认目标入口、任务结果与关键环境；语言学习先定目标语言，技术学习核对版本范围与用途 | `profile.md` | `references/core/workflow.md` |
| P1 调研 | 按官方资料优先级核验时效、版本与适用范围，形成骨架候选 | 必要时记入 `research-notes.md` | `references/core/workflow.md` + `references/core/source-policy.md` |
| P2 建模 | 选择结构并生成草案；默认等用户确认后进入 P3，用户明确授权端到端产出时可继续 | `knowledge-map.md` | `references/core/modeling.md` |
| P3 路径 | 节点排序、依赖标注、里程碑与检查点 | `roadmap.md` | `references/core/workflow.md` |
| P4 逐课教学 | 按模块逐课讲解、示范、练习与形成性自测，反馈后更新笔记和进度 | `notes/` | `references/core/lesson-delivery.md` + `references/core/notes.md` |
| P5 复习复盘 | 有上下文的主动回忆、答案讲解、薄弱点补教与结构回写 | `review-log.md` / `notes/` | `references/core/review.md` |

## 按需加载表

> 按当前所处阶段最小化加载：P0 锚定提问时只需加载 `workflow.md` 与对应入口索引，不必提前读取 P1/P2/P4 的全部细则。

| 场景 | 必须加载 |
|---|---|
| 任何状态文件读写 | `references/core/state-schema.md` |
| 续学恢复 / 查看已有学习目录 | 先直接命令行运行 `scripts/next_step.py`（禁止全文读入脚本源码），并加载 `references/core/state-schema.md` + `references/core/workflow.md` |
| 语言学习，或非中文对话需本地化学习文件时 | `references/core/language-and-localization.md`（中文对话的非语言项目沿用默认模板语言，无需额外加载） |
| 迁移旧学习目录 | `references/core/state-schema.md` + `references/core/migration-v1.md` |
| 目标岗位学习或转岗 | `references/core/workflow.md` + `references/core/role-routing.md` + 相关领域模块 |
| 新建语言学习路线 | `references/core/language-and-localization.md` + `references/domains/language/_index.md` + `references/domains/language/language-learning.md` |
| 学习软件/大型工具 | `references/software/_index.md` + 匹配的软件模块 |
| 同一技术的多版本学习、对比、迁移或升级 | `references/core/versioned-learning.md` + `references/core/source-policy.md` + 匹配的领域/软件模块 |
| 明确行业情境 | `references/industries/_index.md` + 匹配的行业叠加文件（若存在） |
| 新领域/任务启动（P0/P1） | `references/core/workflow.md` + 领域模块文件 |
| P1 调研记录或课次使用时效资料 | `references/core/source-policy.md` + `templates/research-notes.md` |
| 建模或结构调整（P2） | `references/core/modeling.md` + 领域模块的"预设知识骨架" |
| 开始/继续一课 | `references/core/lesson-delivery.md` + `references/core/notes.md` + 当前模块笔记 |
| 生成/填充笔记（P4） | `references/core/notes.md` + `references/core/lesson-delivery.md` + `templates/note-module.md` |
| 复盘、到期复习（P5） | `references/core/review.md` + 对应模块笔记 |
| 学习中出现旁支问题 | `references/core/lesson-delivery.md` + 当前课程进度 |
| 模板使用 | `templates/` 下对应文件（`domain-profile.md` / `knowledge-map.md` / `roadmap.md` / `note-module.md` / `research-notes.md` / `review-log.md`） |
| 初始化学习目录 / 续学导航 / 校验学习状态 / 校验领域模块 | 直接命令行运行 `scripts/init_domain.sh` / `scripts/next_step.py` / `scripts/validate_structure.py` / `scripts/validate_skill.py`（禁止全文读入脚本源码） |

## 辅助脚本

脚本位于 skill 安装目录（记为 `<skill_dir>`），执行时需通过 `<skill_dir>/scripts/...` 调用；状态目录则位于**用户工作区** `<workspace>/learning/<目标slug>/`，不得在 skill 安装目录内写入学习状态：

- **直接执行，不读源码**：上述脚本直接通过命令行调用即可，不要用读文件工具全文读入脚本源码（尤其是 `next_step.py` / `validate_structure.py` / `init_domain.sh`），除非脚本执行报错需要排查。
- **跨平台调用方式**：所有 `.py` 脚本请统一通过 Python 解释器调用（macOS/Linux 用 `python3 ...`，Windows 用 `python ...` 或 `py -3 ...`，不要在 Windows 上直接依赖 shebang 执行 `.py`）；Windows 无 Bash 环境时可跳过 `init_domain.sh`，直接按 `templates/` 手工落地目录。

- `<skill_dir>/scripts/init_domain.sh <slug> [工作区根目录]`（仓库内路径：`scripts/init_domain.sh`）：在用户工作区初始化 `./learning/<slug>/` 骨架（profile/roadmap/knowledge-map/review-log + notes/），已有目录或目标落入 skill 目录内时拒绝写入。
- `python3 <skill_dir>/scripts/next_step.py <学习目录或工作区> [--today YYYY-MM-DD] [--json]`（仓库内路径：`scripts/next_step.py`）：续学导航脚本——自动扫描活动学习目录（跳过 `archive/`）、锚定当天真实日期、汇总模块进度与 `🔵` 当前光标，并确定性预算到期复习队列、容量顺延建议及复习后按 `today + interval` 起算的新日期（不输出复习卡 `答案要点`，避免剧透）。
- `python3 <skill_dir>/scripts/validate_structure.py <learning目录>`（仓库内路径：`scripts/validate_structure.py`）：校验学习状态的结构一致性（必需字段、schema_version、路线依赖、笔记链接与状态）；不验证事实准确性、来源可访问性或学习掌握程度。
- `python3 <skill_dir>/scripts/validate_skill.py [skill根目录]`（仓库内路径：`scripts/validate_skill.py`）：校验岗位/领域/语言/行业/软件路由目标、静态案例 ID、模块结构和知识骨架掌握证据；它不验证真实 Agent 行为或领域事实，退出码 1 表示结构错误。
- 脚本只是辅助：缺脚本不影响流程，模板可复制 `templates/` 手工落地。

## 状态与产出约定

- **[MUST]** 状态目录默认为当前工作区 `./learning/<目标slug>/`（slug 规则见 `state-schema.md`），例如 `./learning/ops-dba/`、`./learning/language-english/` 或 `./learning/software-excel/`。
- 每个学习目标目录自包含全部状态，新会话读取 `profile.md` + `roadmap.md` 即可恢复进度；继续逐课学习时还要读取当前模块笔记中的课程光标和复习安排。
- `profile.md` 的 `domain` / `subdomain` 表示主领域与主细分，用于目录定位，不代表完整路线范围；跨领域模块以 `knowledge-map.md` 和 `roadmap.md` 为准，行业增量写入知识地图。
- 产出全部为纯 Markdown，兼容 Obsidian（支持直接复制或软链进笔记库）。
- `profile.md` 与 `roadmap.md` 带 `schema_version`；其他状态文件按各自模板定义。读写规则与迁移见 `references/core/state-schema.md`。
- 目标层级说明“学到什么程度”，学习目的说明“用在什么场景”；不要混为一个必答问题。已知目的用于选择例子和课程优先级。
- 每课必须先提供足够的系统讲解与示范，再进行形成性自测（默认按课型自适应：实操或复杂课次分两轮先学练、反馈后再测，轻量概念课可同轮完成，规则见 `references/core/lesson-delivery.md`）。题目必须能回链到本课已经讲过的内容、包含必要上下文，且不能把用户翻找历史题面当作前置；不要求数值分数，用户答错时当场给正确答案、解释与补教，不让用户另行找答案。
- `✅ 已完成` 表示课程目标已有证据达成，不因例行复习日期到来而倒退；仅在复习发现需要补教的实质缺口时改为 `⚠️ 需复习`。复习排队与负荷规则见 `references/core/review.md`。
- 学习过程中的旁支问题先判断是否服务当前目标；回答后回到记录的课程进度。需扩展路线时先说明影响并更新知识地图/路径，不静默偏离。

## 扩展机制（新增领域/细分）

新增一个领域模块 [MUST] 按以下步骤完成，不得顺手改动无关领域：

1. 在 `references/domains/` 下新建 `<领域>/` 目录，含 `_index.md`（细分路由）和各细分模块文件；
2. 细分模块遵循统一六节 Schema（见 `references/domains/ops/dba.md` 的节结构）：领域画像 / 细分路由 / 预设知识骨架 / 权威信源清单 / 进阶检查点 / 常见误区；
3. 在本文件 L1 路由表新增或更新对应行，状态标为 `✅`（规划中细分可用 `🔜` 占位）；
4. 运行 `python3 <skill_dir>/scripts/validate_skill.py <skill_dir>` 检查路由引用和模块结构；修复结构错误，并逐条处理掌握证据与触发词覆盖警告。

## 边界（不做什么）

- 不一次性倾倒整门课程；按路线逐课教学，并在课后用低风险形成性自测检查理解。
- 不提供高风险考试评分、官方语言等级认证或没有依据的数值打分；自测用于补教与确认下一步。
- 不因与“系统性学习”无关的一次性事实问答而触发本 skill 建档；若已在一门课程进行中遇到临时插问，按 `references/core/lesson-delivery.md` 先简洁满足请求并保持原课程光标暂停。
