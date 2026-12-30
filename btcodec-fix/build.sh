#!/usr/bin/env bash
# 编译魔改版 CodecTweaker（OPPO / ColorOS LHDC V5 适配）
#
#   ./build.sh [输出目录]
#
# 源：优先用自己 fork 的 oppo-lhdc-v5 分支；没有就回落到上游并应用本地补丁。
# 依赖：JDK 17、Android SDK (platform 36 + build-tools 36)、能跑 gradle 的机器
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${1:-$HERE/dist}"
FORK="https://github.com/fz68/CodecTweaker.git"
UPSTREAM="https://github.com/Halo0sama/CodecTweaker.git"
BRANCH="oppo-lhdc-v5"
WORK="${WORK:-/tmp/CodecTweaker-build}"

echo "==> clone"
rm -rf "$WORK"
if git clone --depth 1 --branch "$BRANCH" "$FORK" "$WORK" 2>/dev/null; then
  echo "    用 fork 的 $BRANCH 分支"
else
  git clone --depth 1 "$UPSTREAM" "$WORK"
  echo "    用上游 + 本地补丁"
  cd "$WORK"
  git apply "$HERE/src/0001-oppo-lhdc-v5-mid500.patch"
fi

echo "==> 编译"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
export JAVA_HOME="${JAVA_HOME:-$(/usr/libexec/java_home -v 17)}"
[ -f local.properties ] || echo "sdk.dir=$ANDROID_HOME" > local.properties
cd "$WORK/app"
./gradlew :app:assembleDebug

APK="$WORK/app/app/build/outputs/apk/debug/app-debug.apk"
mkdir -p "$OUT"
cp "$APK" "$OUT/lhdcprobe-oppo-debug.apk"
echo "==> 完成: $OUT/lhdcprobe-oppo-debug.apk"
