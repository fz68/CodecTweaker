#!/system/bin/sh
# 蓝牙耳机连接后自动恢复 LHDC V5 / 96000Hz / 24bit / MID 500kbps
#
# 用法:
#   守护:  su -c 'sh /data/local/tmp/btfix.sh &'
#   单次:  su -c 'sh /data/local/tmp/btfix.sh once'
#
# 小布/Tasker 可调用单次模式。
#
# OPPO/ColorOS 实测参数（勿照抄小米的表）：
#   codecType=19 (LHDC V5), prio=20001
#   rate=0x8 (96000), bits=0x2 (24), ch=0x2
#   s1=0x8006  -> quality mode 0x06 = MID (500 Kbps)   [s1 低位即 quality index]
#   s3=0x5C000000 (1543503872) -> LHDC V5 标记，缺了栈会拒收整份配置并回退 ABR
CLI="content call --uri content://com.lhdcprobe.cli --method write --arg codec=19;prio=20001;rate=0x8;bits=0x2;ch=0x2;s1=0x8006;s3=1543503872"
LOG=/data/local/tmp/btfix.log

log() { echo "$(date +%H:%M:%S) $*" >> $LOG; }

cfg_of() { dumpsys bluetooth_manager 2>/dev/null | grep -m1 "mCodecConfig:"; }

is_ok() {
  case "$1" in
    *"0x8(96000)"*"mCodecSpecific1:32774"*"mCodecSpecific3:1543503872"*) return 0 ;;
    *) return 1 ;;
  esac
}

fix_once() {
  i=1
  while [ $i -le 5 ]; do
    $CLI >/dev/null 2>&1
    sleep 1
    c=$(cfg_of)
    if is_ok "$c"; then
      log "修复成功(第${i}次)"
      return 0
    fi
    i=$((i + 1))
    sleep 1
  done
  log "修复失败: $(cfg_of)"
  return 1
}

if [ "$1" = "once" ]; then
  c=$(cfg_of)
  case "$c" in
    *"codecName:LHDC V5"*)
      is_ok "$c" && { log "单次: 已达标"; exit 0; }
      log "单次: 修复中"
      fix_once ;;
    *) log "单次: 无 LHDC V5 连接"; exit 1 ;;
  esac
  exit 0
fi

log "守护启动"
last="none"
while true; do
  c=$(cfg_of)
  case "$c" in
    *"codecName:LHDC V5"*)
      if is_ok "$c"; then
        [ "$last" != "ok" ] && { log "已达标 96k/500k"; last="ok"; }
      else
        log "检测到偏差，修复中: $c"
        fix_once && last="ok" || last="bad"
      fi
      ;;
    *)
      [ "$last" != "none" ] && { log "无 LHDC V5 活动连接"; last="none"; }
      ;;
  esac
  sleep 3
done
