# 分析工具

逆向 OPPO 蓝牙栈时写的几个小脚本（纯 Python 3，无依赖）。

| 脚本 | 用途 |
|---|---|
| `dexm.py` | 列出 dex 里的类和方法（按类分组） |
| `dexdis.py` | 反汇编 dex 中指定方法的 dalvik 指令 |
| `rgen2.py` | 从 dex 里提取 `R` 类静态字段值，生成 `R.java` |

典型用法：

```bash
python3 tools/dexm.py some.dex | grep -i codec
python3 tools/dexdis.py some.dex 'Lcom/foo/Bar;' someMethod
```

排查蓝牙栈行为的入口（需要 root）：

```bash
su -c 'cat $(ls -t /data/misc/bluetooth/logs/*.log | head -1)' | grep -a "quality mode"
```
