#!/bin/bash
# 自动发版脚本 — 用法: ./release.sh [tag] [说明]
# 不传参数时自动计算版本号和生成更新说明

set -e

TAG="${1}"
MSG="${2}"

# 自动检测版本号：取最新 tag +1
if [ -z "$TAG" ]; then
  LATEST=$(git tag -l 'v*' --sort=-v:refname | grep -v stable | head -1)
  if [ -z "$LATEST" ]; then
    TAG="v0.1.0"
  else
    MAJOR=$(echo "$LATEST" | cut -d. -f1 | tr -d 'v')
    MINOR=$(echo "$LATEST" | cut -d. -f2)
    PATCH=$(echo "$LATEST" | cut -d. -f3)
    TAG="v${MAJOR}.${MINOR}.$((PATCH + 1))"
  fi
  echo "自动版本号: $TAG"
fi

# 自动生成更新说明
if [ -z "$MSG" ]; then
  LATEST=$(git tag -l 'v*' --sort=-v:refname | grep -v stable | head -1)
  if [ -n "$LATEST" ]; then
    MSG=$(git log "$LATEST"..HEAD --format="%s" | head -1)
  else
    MSG=$(git log --format="%s" | head -1)
  fi
  echo "自动更新说明: $MSG"
fi

echo "1. 提交当前工作区..."
git add -A
if git diff --cached --quiet; then
  echo "  无新变更，跳过 commit"
else
  git commit -m "$TAG: $MSG"
fi

echo "2. 创建 tag: $TAG"
git tag -a "$TAG" -m "$MSG"

echo "3. 推送到 GitHub..."
git push origin $(git branch --show-current)
git push origin "$TAG"

echo ""
echo "✓ 完成！GitHub 将自动创建 Release。"
echo "  仓库: $(git remote get-url origin)"
echo "  版本: $TAG"
