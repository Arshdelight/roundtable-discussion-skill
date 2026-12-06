#!/usr/bin/env bash
# roundtable-discussion-skill 安装/更新脚本
# 用法：
#   ./install.sh                       安装/更新到 ~/.agents/skills（默认）
#   ./install.sh --target <目录>       安装/更新到指定 skills 目录
#   ./install.sh --ref <tag|分支>      安装指定版本（默认最新 main）
#   ./install.sh --uninstall           卸载
set -euo pipefail

REPO_SLUG="Arshdelight/roundtable-discussion-skill"
REPO_URL="https://github.com/${REPO_SLUG}.git"
SKILL_NAME="roundtable-discussion"
CACHE_DIR="${HOME}/.cache/roundtable-discussion-skill"
TARGET="${HOME}/.agents/skills"
REF=""

usage() {
  sed -n '2,8p' "$0"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="${2:?缺少目录参数}"; shift 2 ;;
    --ref) REF="${2:?缺少版本参数}"; shift 2 ;;
    --uninstall) UNINSTALL=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "未知参数: $1（用 --help 查看用法）"; exit 1 ;;
  esac
done

if ! command -v git >/dev/null 2>&1; then
  echo "错误：未找到 git，请先安装 git。" >&2
  exit 1
fi

if [ "${UNINSTALL:-0}" = 1 ]; then
  rm -rf "${TARGET:?}/${SKILL_NAME}"
  echo "✅ 已卸载：${TARGET}/${SKILL_NAME}（缓存副本保留在 ${CACHE_DIR}，可手动删除）"
  exit 0
fi

# 1) 准备仓库副本：有缓存就更新，没缓存就克隆；指定 --ref 时总是全新克隆
if [ -n "$REF" ]; then
  rm -rf "$CACHE_DIR"
  git clone --depth 1 --branch "$REF" "$REPO_URL" "$CACHE_DIR"
elif [ -d "$CACHE_DIR/.git" ]; then
  git -C "$CACHE_DIR" fetch --depth 1 origin main
  git -C "$CACHE_DIR" reset --hard FETCH_HEAD
else
  git clone --depth 1 "$REPO_URL" "$CACHE_DIR"
fi

# 2) 校验 skill 存在
SKILL_SRC="$CACHE_DIR/skills/$SKILL_NAME"
if [ ! -f "$SKILL_SRC/SKILL.md" ]; then
  echo "错误：仓库里找不到 skills/$SKILL_NAME/SKILL.md" >&2
  exit 1
fi

# 3) 覆盖式安装（重复执行即更新；会覆盖本地已有的同名 skill）
mkdir -p "$TARGET"
rm -rf "$TARGET/$SKILL_NAME"
cp -R "$SKILL_SRC" "$TARGET/$SKILL_NAME"

VERSION=$(tr -d ' \r\n' < "$CACHE_DIR/VERSION" 2>/dev/null || echo "unknown")
echo "✅ $SKILL_NAME v$VERSION 已安装到 $TARGET/$SKILL_NAME"
echo "   更新：重新运行本脚本即可拉取最新版本。"
