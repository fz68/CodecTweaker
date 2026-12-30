# 排查记录

按时间顺序记录怎么定位到根因的，避免以后重复走弯路。

## 1. 现象

- 开发者选项（OPPO 的「LHDC 播放质量」/ 采样率）手动设成 96 kHz + 500 kbps 后**生效**
- 耳机一重连，采样率掉回 48 kHz，码率掉回「自适应」
- 系统 UI 里**手动重新选 500** 也只维持约 3 秒，又跳回自适应

## 2. 走过的弯路

| 猜测 | 为什么错 |
|---|---|
| LHDC V5 不支持 96 kHz | 耳机 capability 明确有 96 kHz；且手动设 96 kHz 确实生效 |
| 写 s1 就能持久 | 栈日志显示写 s1 时 `final quality mode(0x06) = MID (500 Kbps)` 且编码器真跑在 `MID_500(6)`，但 1 秒后被回写 |
| s1 需要带上 0x8000 之外的标记 | 小米的 `0x8000|index` 表在 OPPO 上完全不通用（写 0x8000~0x8003 一律落到 900 kbps） |
| 系统有独立的「质量档位」API | framework 只有 `setCodecConfigPreference`；`BluetoothCodecConfig.Builder` 有 `setCodecSpecific3` 但没人用 |

## 3. 有效的观测手段

```bash
# 蓝牙栈完整日志（含 a2dp / codec_config 细节），需要 root
su -c 'cat $(ls -t /data/misc/bluetooth/logs/*.log | head -1)'

# 当前生效的编码器配置
su -c 'dumpsys bluetooth_manager | grep -m1 mCodecConfig:'
```

日志里的关键行：

```
setCodecConfig: setCodecConfig: => final quality mode(0x06) = MID (500 Kbps)
a2dp_vendor_lhdcv5_encoder_update: (encode param) sample_rate=96000 pcm_fmt=24
    peer_mtu=667 mtu=665 maxBitRateIdx=8 minBitRateIdx=0 isLLEnabled=0 quality_mode=MID_500(6)
soc_bta_av_update_codec_config: target codec: ... codec_specific_1: 32774 codec_specific_3: 0
soc_bta_av_update_codec_config: false
```

## 4. 定位到的两件事

### 4.1 码率档位在 codecSpecific1 低位

枚举 s1 低位 0x00..0x12 并读栈日志 `final quality mode(0xNN)`，得到完整映射表
（见 README 第一节）。

### 4.2 codecSpecific3 = 0x5C000000 是必需项

`soc_bta_av_update_codec_config` 打印的 target / current 对比：

```
TARGET : codec_specific_1: 32774  codec_specific_3: 0
CURRENT: codec_specific_1: 32777  codec_specific_3: 1543503872
```

`current` 的 s3 是栈自己合成上报的（`mCodecSpecific3: 1543503872`），但**写进去的必须也是它**，
否则 target 与 current 不匹配 → 返回 false → 拒绝 → 回退 ABR。

带上 s3 后重测：

```
CLI write codec=19 prio=20001 rate=0x8 bits=0x2 s1=0x8006 -> null
mCodecSpecific1:32774   x8 次采样不再回退
encode param) sample_rate=96000 ... quality_mode=MID_500(6)
```

## 5. 为什么必须每次重连都重写

栈在 A2DP 会话重启时（`btif_a2dp_source_start_session`）会用**持久化的上一次配置**回写：

```
bta_av_co.cc: SetCodecUserConfig: peer_address=... codec_user_config=codec: LHDC ... codec_specific_1: 32777
```

而持久化值来自上一次成功的写入。所以写一次 → 生效 → 下次重连被旧值覆盖 → 必须每次连接后重写。

这也解释了为什么「开发者选项里改」不能持久：设置页面写的 s1 缺少 s3，同样被拒，
所以 UI 里选的档位几秒后也回退。

## 6. 复现命令

```bash
# 写（s3 必须带上）
su -c 'content call --uri content://com.lhdcprobe.cli --method write --arg \
  "codec=19;prio=20001;rate=0x8;bits=0x2;ch=0x2;s1=0x8006;s3=1543503872"'

# 读
su -c 'dumpsys bluetooth_manager | grep -m1 mCodecConfig:'
```
