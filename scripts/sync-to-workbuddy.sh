#!/bin/bash
# sync-to-workbuddy.sh — 将本仓库（权威源）同步到已安装的 skill 目录（默认 WorkBuddy）
#
# 用法：
#   ./scripts/sync-to-workbuddy.sh                         # 只预览差异（默认）
#   ./scripts/sync-to-workbuddy.sh --apply                 # 实际同步，不删除目标独有文件
#   ./scripts/sync-to-workbuddy.sh --apply --prune         # 同步并删除目标独有文件
#   ./scripts/sync-to-workbuddy.sh --target <目标目录> ...  # 同步到其他 Agent 工具的 skill 目录
#
# 默认保护目标中的 learning/ 用户数据，并跳过开发态与缓存文件（.git/、.gitignore、本同步脚本、缓存文件）。
# --prune 仅在明确指定时删除源中不存在的文件。

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd -P)"
TARGET_DIR="$HOME/.workbuddy/skills/structuring-learning"

MODE="dry-run"
PRUNE="false"
APPLY_SEEN="false"
DRY_RUN_SEEN="false"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      [[ "$APPLY_SEEN" == "true" || "$DRY_RUN_SEEN" == "true" ]] && { echo "--dry-run 与 --apply 不能重复或同时使用" >&2; exit 2; }
      MODE="dry-run"
      DRY_RUN_SEEN="true"
      shift
      ;;
    --apply)
      [[ "$APPLY_SEEN" == "true" || "$DRY_RUN_SEEN" == "true" ]] && { echo "--dry-run 与 --apply 不能重复或同时使用" >&2; exit 2; }
      MODE="apply"
      APPLY_SEEN="true"
      shift
      ;;
    --prune)
      PRUNE="true"
      shift
      ;;
    --target)
      [[ $# -lt 2 || -z "$2" ]] && { echo "--target 需要指定目标目录路径" >&2; exit 2; }
      TARGET_DIR="$2"
      shift 2
      ;;
    --target=*)
      TARGET_DIR="${1#--target=}"
      [[ -z "$TARGET_DIR" ]] && { echo "--target 需要指定目标目录路径" >&2; exit 2; }
      shift
      ;;
    --help|-h)
      sed -n '4,11p' "$0"
      exit 0
      ;;
    *)
      echo "未知参数: $1" >&2
      echo "用法: $0 [--dry-run | --apply] [--prune] [--target <目标目录>]" >&2
      exit 2
      ;;
  esac
done

if [[ "$PRUNE" == "true" && "$MODE" != "apply" ]]; then
  echo "--prune 只能与 --apply 一起使用" >&2
  exit 2
fi

# 去掉末尾斜杠（根路径 / 除外），避免 POSIX 下 [[ -L dir/ ]] 被解引用绕过软链检查
if [[ "$TARGET_DIR" != "/" ]]; then
  TARGET_DIR="${TARGET_DIR%/}"
fi

if [[ -L "$TARGET_DIR" ]]; then
  echo "目标目录是符号链接，拒绝同步: ${TARGET_DIR}" >&2
  exit 1
fi

if [[ ! -d "$TARGET_DIR" ]]; then
  echo "目标目录不存在: ${TARGET_DIR}" >&2
  echo "请确认目标 Agent 工具已安装且对应 skills 目录存在，或通过 --target 指定路径。" >&2
  exit 1
fi

TARGET_REAL="$(cd "$TARGET_DIR" && pwd -P)"
if [[ "$TARGET_REAL" == "$REPO_DIR" ]]; then
  echo "目标目录与源仓库相同，拒绝同步: ${TARGET_REAL}" >&2
  exit 1
fi

echo "源: ${REPO_DIR}"
echo "目标: ${TARGET_DIR}"
if [[ "$MODE" == "dry-run" ]]; then
  echo "模式: 仅预览（不会写入）"
else
  echo "模式: 实际同步"
fi
if [[ "$PRUNE" == "true" ]]; then
  echo "清理: 删除目标中源仓库不存在的文件"
else
  echo "清理: 保留目标独有文件"
fi
echo "保护/排除: learning/、.git/、.gitignore、.DS_Store、__pycache__/、*.py[cod]、sync-to-workbuddy.sh"
echo

RSYNC_ARGS=(
  -a
  --itemize-changes
  --exclude='.DS_Store'
  --exclude='._*'
  --exclude='__pycache__/'
  --exclude='*.py[cod]'
  --exclude='/.git/'
  --exclude='/.gitignore'
  --exclude='/learning/'
  --exclude='/scripts/sync-to-workbuddy.sh'
)
if [[ "$MODE" == "dry-run" ]]; then
  RSYNC_ARGS+=(--dry-run)
fi
if [[ "$PRUNE" == "true" ]]; then
  RSYNC_ARGS+=(--delete)
fi

rsync "${RSYNC_ARGS[@]}" "$REPO_DIR/" "$TARGET_DIR/"

if [[ "$MODE" == "apply" ]]; then
  echo
  echo "同步完成。建议在新会话中验证 skill 生效。"
fi
