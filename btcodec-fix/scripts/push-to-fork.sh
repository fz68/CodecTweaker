#!/usr/bin/env bash
# 把魔改版推到你的 fork（需要 GitHub 凭据的机器，建议在 mini 上跑）
#
#   ./scripts/push-to-fork.sh [fork-url]
#
# 默认推到 https://github.com/fz68/CodecTweaker 的分支 oppo-lhdc-v5
set -euo pipefail

HERE="$(cd "$(dirname "$0")/.." && pwd)"
FORK="${1:-https://github.com/fz68/CodecTweaker}"
UPSTREAM="https://github.com/Halo0sama/CodecTweaker"
BRANCH="oppo-lhdc-v5"
WORK="${WORK:-/tmp/CodecTweaker-push}"

echo "==> clone 上游并打补丁"
rm -rf "$WORK"
git clone --depth 1 "$UPSTREAM" "$WORK"
cd "$WORK"
git apply "$HERE/src/0001-oppo-lhdc-v5-mid500.patch"
git checkout -b "$BRANCH"
git -c user.name="${GIT_NAME:-$(git config user.name)}" \
    -c user.email="${GIT_EMAIL:-$(git config user.email)}" \
    commit -am "OPPO/ColorOS: LHDC V5 96kHz/24bit + MID 500kbps

- codecSpecific1 低位为 quality index: 0x06=MID(500k) / 0x09=ABR
- codecSpecific3 必须为 0x5C000000，否则栈拒收配置并回退 ABR
- prio 20001, 采样率固定 96000Hz"

echo "==> 推到 $FORK ($BRANCH)"
git remote add fork "$FORK" 2>/dev/null || git remote set-url fork "$FORK"
git push fork "$BRANCH:$BRANCH"
echo "==> 完成。以后 build.sh 会直接用 fork 的 $BRANCH 分支。"
