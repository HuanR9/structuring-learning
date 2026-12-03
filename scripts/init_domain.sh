#!/usr/bin/env bash
# init_domain.sh — 初始化一个学习目标的状态目录骨架
# 用法: <skill_dir>/scripts/init_domain.sh <目标slug> [用户工作区根目录，默认当前目录]
# 示例: <skill_dir>/scripts/init_domain.sh ops-dba            → ./learning/ops-dba/
#       <skill_dir>/scripts/init_domain.sh dev-backend /path  → /path/learning/dev-backend/
set -euo pipefail

SLUG="${1:?用法: init_domain.sh <目标slug> [用户工作区根目录]}"
ROOT="${2:-.}"
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
ROOT_ABS="$(cd "$ROOT" 2>/dev/null && pwd -P || { echo "学习根目录不存在: $ROOT" >&2; exit 1; })"
TARGET="$ROOT_ABS/learning/$SLUG"
TODAY="$(date +%F)"

# slug 合法性：小写字母/数字/连字符
if [[ ! "$SLUG" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]; then
  echo "非法 slug: ${SLUG}（仅允许小写字母、数字、连字符）" >&2
  exit 1
fi

# 防止在 skill 安装目录内误建学习状态目录
if [[ "$ROOT_ABS" == "$SKILL_DIR" || "$ROOT_ABS" == "$SKILL_DIR/"* ]]; then
  echo "拒绝在 skill 目录内初始化学习状态: $TARGET" >&2
  echo "请切换到用户工作区运行，或显式传入工作区路径：init_domain.sh $SLUG /path/to/workspace" >&2
  exit 1
fi

if [[ -d "$TARGET" ]]; then
  echo "目录已存在，拒绝覆盖: $TARGET" >&2
  exit 1
fi

mkdir -p "$TARGET/notes"

sed -e "s/YYYY-MM-DD/$TODAY/g" "$SKILL_DIR/templates/domain-profile.md" > "$TARGET/profile.md"
sed -e "s/YYYY-MM-DD/$TODAY/g" -e "s/<领域slug>/$SLUG/g" "$SKILL_DIR/templates/roadmap.md" > "$TARGET/roadmap.md"
sed -e "s/YYYY-MM-DD/$TODAY/g" "$SKILL_DIR/templates/knowledge-map.md" > "$TARGET/knowledge-map.md"
sed -e "s/YYYY-MM-DD/$TODAY/g" -e "s/<领域slug>/$SLUG/g" "$SKILL_DIR/templates/review-log.md" > "$TARGET/review-log.md"

echo "已初始化: $TARGET"
echo "请先填写 profile.md 与 roadmap.md 中的占位信息，再运行 $SKILL_DIR/scripts/validate_structure.py \"$TARGET\"。"
find "$TARGET" -type f | sort
