# btcodec-fix

让 OPPO / ColorOS 机型在蓝牙耳机**每次重连后自动恢复** LHDC V5 / 96 kHz / 24-bit / 500 kbps（固定码率，非自适应）。

问题表现：开发者选项里把 LHDC 采样率改成 96 kHz、播放质量改成 500 kbps 后，只要耳机重连一次，采样率就掉回 48 kHz、码率掉回「自适应」，必须再手动改一次。

本项目把这一步自动化。

---

## 一、结论（本机实测，非推测）

| 项 | 值 |
|---|---|
| 设备 | OPPO Find X8s+，ColorOS，Android 17 |
| 耳机 | OPPO Enco Air4 Pro，LHDC V5（codecType = 19） |
| 重连后实际值 | `sample_rate=48000`，`codecSpecific1=32777`（= ABR 自适应） |
| 目标值 | `sample_rate=96000`、`bits=24`、`codecSpecific1=32774`（= MID 500 kbps） |

### OPPO 的两个关键编码规则

**1. 码率档位编码在 `codecSpecific1` 的低位**（不是小米那套 `0x8000|index` 表）：

| s1 | quality mode | 码率 |
|---|---|---|
| `0x8003` | `0x03` LOW3 | 256 kbps |
| `0x8004` | `0x04` LOW4 | 320 kbps |
| `0x8005` | `0x05` LOW | 400 kbps |
| **`0x8006`** | **`0x06` MID** | **500 kbps** ← 本项目目标 |
| `0x8007` | `0x07` HIGH | 900 kbps |
| `0x8009` | `0x09` ABR | 自适应 |

栈日志证据：`setCodecConfig: => final quality mode(0x06) = MID (500 Kbps)`、
`encoder_update: ... sample_rate=96000 pcm_fmt=24 ... quality_mode=MID_500(6)`。

**2. `codecSpecific3` 必须是 `0x5C000000`（1543503872）**。

这是整个问题里最隐蔽的一点：**只写 s1 而漏了 s3，栈会拒收整份配置并回退 ABR**：

```
soc_bta_av_update_codec_config: target codec: ... codec_specific_1: 32774 codec_specific_3: 0
soc_bta_av_update_codec_config: false          <-- 拒收
```

系统 UI 显示的 `codec_specific_3: 1543503872` 是栈自己合成的，不是用户设置的——所以从
「设置」页面改码率档位同样会在几秒后回退到自适应。

---

## 二、原理

栈侧只有一条写入口：`BluetoothA2dp.setCodecConfigPreference(device, BluetoothCodecConfig)`（隐藏 API）。

写完之后：

1. 栈解析出 `quality mode` 并下发给编码器 → 短暂生效（能看到 `quality_mode=MID_500(6)`）
2. A2DP 会话重启时，栈用**上一次持久化的配置**回写（`SetCodecUserConfig`）→ 覆盖成 ABR

所以必须**一次写全**（s1 + s3 + 采样率 + 位深 + 优先级），并且在每次连接后重写。

---

## 三、组件

```
btcodec-fix/
├── README.md
├── build.sh                 # 在有 Android SDK 的机器上编译魔改版 APK
├── src/
│   ├── 0001-oppo-lhdc-v5-mid500.patch   # 相对上游的补丁（唯一需要维护的代码改动）
│   └── DirectorCore.java                # 补丁后的文件，方便直接看
├── scripts/
│   ├── btfix.sh              # 守护：3s 轮询，偏差就修（重试 5 次）
│   ├── btfix-boot.sh         # 开机拉起守护
│   └── install.sh            # 手机上一键安装
├── dist/
│   └── lhdcprobe-oppo-debug.apk        # 已编译好的魔改版
├── tools/                    # 逆向/分析用的小工具（可选）
├── docs/NOTES.md             # 排查过程记录
└── LICENSE                   # 上游 GPLv3
```

魔改版基于上游 [CodecTweaker](https://github.com/Halo0sama/CodecTweaker)（GPLv3，作者 Halosama），
只改了 `DirectorCore.java`：加 `s3` 参数、改成 OPPO 的 s1 映射表、`prio` 改 20001、采样率固定 96 kHz。

本 fork：[fz68/CodecTweaker](https://github.com/fz68/CodecTweaker)，魔改在分支 `oppo-lhdc-v5`。

---

## 四、使用

### 手机（root）

```bash
# 1. 把 APK 和脚本放到 /data/local/tmp
cp dist/lhdcprobe-oppo-debug.apk /data/local/tmp/
cp scripts/btfix.sh scripts/btfix-boot.sh /data/local/tmp/

# 2. 安装
su -c 'sh /data/local/tmp/install.sh'      # scripts/install.sh

# 3. 手动启动守护（开机自启用 Magisk service.d，已配好）
su -c 'sh /data/local/tmp/btfix.sh >/dev/null 2>&1 &'
```

### 小布指令 / Tasker

连接耳机后执行一次：

```bash
su -c 'sh /data/local/tmp/btfix.sh once'
```

### 查看状态

```bash
su -c 'dumpsys bluetooth_manager | grep -m1 mCodecConfig:'
# 期望：mSampleRate:0x8(96000) ... mCodecSpecific1:32774 ... mCodecSpecific3:1543503872

su -c 'tail -20 /data/local/tmp/btfix.log'
```

### 重新编译魔改版 APK

```bash
./build.sh          # 需要 JDK 17 + Android SDK 36 + 能跑 gradle 的机器
```

`build.sh` 优先 clone 自己 fork 的 `oppo-lhdc-v5` 分支；分支不存在时回落到上游并应用
`src/0001-oppo-lhdc-v5-mid500.patch`。

### 把魔改推到 fork

```bash
./scripts/push-to-fork.sh          # 需要 GitHub 凭据的机器（mini 上需 gh auth login）
```

---

## 五、已知限制

- 耳机重启后到修好之间（约 3–10 s）是 48 kHz/ABR，之后才是 96 kHz/500 kbps
- `codecSpecific1` 只在栈里显示 32774，**耳机端实际码率读不回来**（`lhdcBT_get_bitrate: Handle is NULL`），
  只能靠听感或第三方 App 验证
- CDM 关联在蓝牙栈重启后会丢，需要重跑 `cmd companiondevice associate 0 com.lhdcprobe <MAC>`
- 参数是 OPPO/ColorOS 专属的；换机型 / 换 ROM 需要重新用
  `/data/misc/bluetooth/logs/*.log` 里的 `final quality mode(0xNN)` 重新标定

---

## 六、许可

魔改部分遵循上游 [CodecTweaker](https://github.com/Halo0sama/CodecTweaker) 的 GPLv3（见 `LICENSE`）。
脚本部分同样按 GPLv3 发布。
