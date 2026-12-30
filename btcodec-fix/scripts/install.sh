#!/system/bin/sh
# 在手机（root）上安装：魔改版 APK + 守护脚本 + 开机自启
#
#   su -c 'sh /path/to/install.sh'
#
# 前置：APK 已在 /data/local/tmp/lhdcprobe-oppo-debug.apk
set -e

APK=/data/local/tmp/lhdcprobe-oppo-debug.apk
PKG=com.lhdcprobe
MAC=9C:DE:F0:91:5B:E5          # 改成你自己的耳机 MAC

echo "==> 安装 APK"
pm uninstall $PKG >/dev/null 2>&1 || true
pm install -r -g "$APK"

echo "==> 授权"
pm grant $PKG android.permission.BLUETOOTH_CONNECT
pm grant $PKG android.permission.BLUETOOTH_SCAN
pm grant $PKG android.permission.ACCESS_FINE_LOCATION

echo "==> 建立 CDM 关联（app 读状态需要；栈重启后会丢，需重跑）"
cmd companiondevice associate 0 $PKG $MAC

echo "==> 安装守护脚本"
# 本文件与 btfix.sh 同目录时直接复制；否则用 /data/local/tmp 里的那份
if [ -f "$(dirname "$0")/btfix.sh" ]; then
  cp "$(dirname "$0")/btfix.sh" /data/local/tmp/btfix.sh
else
  cp /data/local/tmp/btfix.sh /data/local/tmp/btfix.sh
fi
chmod 755 /data/local/tmp/btfix.sh

echo "==> 开机自启（Magisk service.d）"
cat > /data/adb/service.d/btfix.sh <<'EOF'
#!/system/bin/sh
sleep 90
sh /data/local/tmp/btfix.sh >/dev/null 2>&1 &
EOF
chmod 755 /data/adb/service.d/btfix.sh

echo "==> 启动守护"
sh /data/local/tmp/btfix.sh >/dev/null 2>&1 &

echo "==> 状态"
dumpsys bluetooth_manager | grep -m1 mCodecConfig:
echo "完成。日志: /data/local/tmp/btfix.log"
