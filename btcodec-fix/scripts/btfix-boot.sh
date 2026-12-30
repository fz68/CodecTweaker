#!/system/bin/sh
# 开机自启：等蓝牙就绪后启动 LHDC 96k/500k 自动修复守护
# 由 Magisk service.d 在开机时拉起
sleep 60
sh /data/local/tmp/btfix.sh >/dev/null 2>&1 &
