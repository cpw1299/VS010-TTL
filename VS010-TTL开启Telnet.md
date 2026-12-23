# 联通 VS010（AX3000）TTL 开 Telnet 实操手册

> 资料整理自本机 `Z:\路由器\vs010刷机方法.zip`（含原作者刷机说明与实拍图）、acwifi 拆机文、OpenWrt 论坛 VS010 线程，以及同平台 IPQ5018 的通用做法。
> 本机配套文件：`VS010_v1.0.1_20211108_R1088_ROOT.img`（FIT 格式，内含 "Only rootfs UBI image"）、tftpd64、超级终端。

---

## 一、先搞清楚这台机器的底子

| 项目 | 参数 |
| --- | --- |
| SoC | 高通 IPQ5018（2×Cortex-A53 @1GHz，256MB DDR3），联通标称 IPQ5000 |
| 5GHz | QCN6102 / QCN6122（2×2 Wi-Fi6，2402Mbps） |
| 2.4GHz | IPQ5018 内置（574Mbps） |
| 交换机 | QCA8337-AL3C（4 个千兆 LAN）；WAN 走 SoC 内部 GE PHY |
| 闪存 | 128MB SPI-NAND（DS35M1GA / F50D1G41LB），2KB 页，128KB 擦除块 |
| 调试串口 | GPIO28/29 → blsp1_uart1，**115200 8N1，无流控** |
| Bootloader | U-Boot 2016.01（QSDK 定制），中断后提示符 `5018#` |

分区（`cat /proc/mtd` 顺序，注意双 rootfs 是救砖的关键）：

```
mtd0 0:SBL1        mtd10 0:APPSBLENV    mtd15 rootfs_1  (0x2840000)
mtd1 0:MIBIB       mtd11 0:APPSBL       mtd16 rootfs    (0x2840000)
mtd2 0:BOOTCONFIG  mtd12 0:APPSBL_1     mtd17 plugins
mtd3 0:BOOTCONFIG1 mtd13 0:ART          mtd18 kernel
mtd4 0:QSEE        mtd14 0:TRAINING      mtd19 wifi_fw
mtd5 0:QSEE_1                           mtd20 bt_fw
mtd6 0:DEVCFG                           mtd21 ubi_rootfs
mtd7 0:DEVCFG_1                         mtd22 rootfs_data
mtd8 0:CDT                              mtd23 cu-apps
mtd9 0:CDT_1
```

要点：`rootfs` 与 `rootfs_1` 互为备份，刷坏一份还能从另一份启动，这就是刷机敢动手的底气。`0:ART` 存射频校准，**千万别覆盖**。

---

## 二、要准备的东西

- USB 转 TTL 模块（CH340 / CP2102，**选 3.3V 档，不要 5V**）
- 杜邦线 3 根（母头对焊盘针脚），或 2.54 排针 + 电烙铁
- 网线 1 根、12V/1A 原装电源
- 串口软件：PuTTY / MobaXterm / SecureCRT（压缩包里的 hypertrm 也行）
- TFTP 服务：压缩包自带 tftpd64
- 十字螺丝刀、撬片

---

## 三、拆机与接线（最关键的一步）

1. 断电拆壳，翻到底部撕开标签找螺丝，其余是卡扣。
2. TTL 焊盘在**网口那一侧、靠近黄色网络变压器**，是 4 个过孔，丝印 `T R G V`（未装排针，可焊 2.54 排针或用细探针顶住）。

![TTL 焊盘线序](01-TTL焊盘线序.png)

3. 接线规则（交叉接，**只接 3 根**）：

| 路由器焊盘 | USB-TTL 模块 |
| --- | --- |
| T（TX） | RXD |
| R（RX） | TXD |
| G（GND） | GND |
| V（VCC） | **不接** |

4. 图上 `V` 脚旁标注 **1.8V**：这是板载 IO 电平，不要拿模块的 VCC 去供电，也不要用 5V 模块。手头只有 3.3V 的 CH340 时，只接 T/R/G 一般能正常收发；想稳妥就串 1kΩ 电阻或加 1.8V/3.3V 电平转换板。

---

## 四、串口与网络

串口参数（照抄即可）：

- 波特率 115200 / 数据位 8 / 校验 无 / 停止位 1 / 流控 无

![串口参数设置](02-串口参数.png)

网络：网线插**复位键旁边的网口**，电脑网卡手工设固定 IP `192.168.2.2`（不要用 DHCP）。

TFTP：tftpd64 的 Server interface 选 `192.168.2.2`，Current Directory 指向放固件的目录（建议就是 `E:\vs010\tftp` 这种纯英文路径）。

![tftpd64 设置](03-tftpd设置.png)

---

## 五、进 U-Boot（中断启动）

1. 串口窗口先开好、连上，确认能收到上电日志。
2. **按住 Ctrl+C 不松手**，再给路由器上电（不行就断电重来，或改成开机瞬间连按）。
3. 看到 `5018#` 即中断成功（有的版本会先出现 `Hit any key to stop autoboot`，按任意键同样能停）。

进不去多半是手速/时序问题，多试几次；还不行就先只观察一遍完整启动日志，确认串口本身通不通。

---

## 六、开 Telnet 的三条路子（按风险从低到高）

### 路线 A：先只看不改（侦察，0 风险）

在 `5018#` 下先摸清环境，再决定后面怎么走：

```
printenv                 # 记下 bootargs、bootcmd 原文，抄到记事本
version
mtdparts                # 或 mtd list，核对分区
```

断电重启，让它正常启动，观察完整日志：记录串口里有没有 `login:` 提示、有没有 `telnetd` / `dropbear` 启动行、管理口 IP 是多少。这一步决定了你其实需不需要刷机。

### 路线 B：临时 root shell（不写 flash）

```
setenv oldbootargs "$bootargs"
setenv bootargs "$oldbootargs init=/bin/sh"
bootipq                  # 或 run bootcmd
```

内核起来后串口会直接给一个 `#`，无需密码。此时可以：

```
cat /proc/mtd
cat /etc/inittab            # 看有没有现成的 telnet 行
ls /usr/sbin | grep -i telnet
```

想马上用起来（重启失效，但够你连上网络折腾）：

```
telnetd -l /bin/sh -p 23 &
# 或 busybox telnetd -l /bin/sh
```

注意：这个 shell 是 `init=/bin/sh` 起的，**overlay 没挂载，改 /etc 不落盘**。要恢复原状只要 `setenv bootargs "$oldbootargs"`，或直接断电重启（env 没 saveenv 就不会留）。

### 路线 C：刷 ROOT 固件（你手上这份文档的正路，一步到位）

在 `5018#` 下：

```
setenv serverip 192.168.2.2
setenv ipaddr 192.168.2.1
tftpboot 0x44000000 VS010_v1.0.1_20211108_R1088_ROOT.img
flash rootfs
bootipq
```

看到两次 `ok` 再 `bootipq`。如果提示未知命令，按社区集客教程的变体补参数：

```
flash rootfs 0x44000000 0x16A0383      # 长度用 tftpboot 回显的 Bytes transferred（hex）
```

刷完重启，串口日志里若出现 `telnetd` 起监听的行，直接 `telnet 路由器IP` 即可，账号 `root`（密码可能为空，或试 root/admin、admin/admin、路由管理密码）。

> 说明：这 23.7MB 的 img 内部是压缩的 squashfs，无法离线确认它是否已内置 telnetd。以串口日志和实际 `telnet` 结果为准。

### 路线 D（进阶）：保留原厂固件并持久化 telnet

同平台（IPQ5018 + QSDK + rootfs_data 分区）社区已有成熟做法：`init=/bin/sh` 进 shell → `ubinfo -a` 找到 `rootfs_data` 卷 → 挂成 overlay 的上层 → 把一份改过的 `/etc/inittab`（加 `::respawn:/usr/sbin/telnetd -l /bin/sh`）放进 overlay → 去掉原厂对 telnet/dropbear 的启动开关判断（常见是 `bdinfo factory` 之类）→ 恢复 bootargs、`saveenv` 后正常启动。
具体脚本路径要以你机器 `/etc/init.d/`、`/etc/inittab` 的实际内容为准，属于"改对了长期省事、改错了刷回 rootfs_1"的玩法。

---

## 七、排错对照表

| 现象 | 排查顺序 |
| --- | --- |
| 串口完全无输出 | T/R 对调、GND 共地、模块是否选对 COM 口、V 是否误接、波特率 |
| 输出乱码 | 波特率改 115200；电平不匹配（1.8V 板 + 5V 模块）；杜邦线接触不良 |
| 按不进 `5018#` | 断电→按住 Ctrl+C→上电；换连按；先看完整日志确认能收到 U-Boot 字样 |
| `tftpboot` 一直 `T T T T` 超时 | PC IP 是否 192.168.2.2、网线插复位键旁网口、tftpd64 是否启动且防火墙放行、文件名大小写 |
| `flash` 报错 | 先用 `flash rootfs`；不行补长度参数；再不行确认 load 地址 0x44000000 |
| 刷完不启动 | 断电重启；U-Boot 里切 `rootfs_1` 启动（`setenv` 相关 flag 或 `bootipq` 前改分区）；仍不行就重进 U-Boot 再刷一遍 |
| 彻底变砖 | 只要 U-Boot 还能进（`5018#`），就永远有救：重新 tftpboot 刷 rootfs |

---

## 八、风险提醒

- 全程断电接线，上电前再检查一遍有没有短路；V 脚一定空着。
- 刷写过程中不要断电、不要拔网线，NAND 写坏只能靠 TTL 重刷。
- 动 `0:ART`、`0:SBL1`、`0:QSEE` 这类分区等于自废武功，只碰 `rootfs` / `rootfs_1`。
- 若目的只是"远程 root shell"，串口本身就是一条常驻通道，先确认串口能不能直接 `login`，可能根本不用刷机。

---

## 九、参考资料

- 本机 `Z:\路由器\vs010刷机方法.zip` → 刷机说明.doc（TTL 线序、Ctrl+C 中断、tftpboot/flash 命令）
- acwifi 拆机：https://www.acwifi.net/22677.html
- OpenWrt 论坛 VS010 支持帖（DTS、分区表、串口 GPIO28/29）：https://forum.openwrt.org/t/china-unicom-vs010-support/255171
- 同平台持久化开启 telnet 案例（Cudy P4，IPQ5018/QSDK）：https://forum.openwrt.org/t/adding-support-for-cudy-p4/244548
- 集客 N3000 刷入命令变体（VS010）：https://www.bilibili.com/video/av568697638

---

## 十、恢复出厂后重新固化 Telnet / Root 密码（实测流程）

> 适用场景：长按 reset 恢复出厂后，overlay（rootfs_data）被清，telnet 开关、root 密码、Web 密码、WiFi/桥接配置全部回出厂默认。本流程在 reset 之后通过串口重新把它们设回去。

### 10.1 reset 前先备份当前配置

reset 会清 overlay，先把当前配置抄到电脑串口日志里保存：

```
uci show network
uci show wireless
uci show dhcp
cat /etc/shadow
```

重点记录：WiFi SSID/密钥、桥接/VLAN 配置、当前 Web 密码。这些 reset 后都会丢。

### 10.2 执行恢复出厂

- 断电状态接好 TTL（GND / TX / RX，VCC 不接，模块 1V8 档）；
- 上电后长按 reset 超过 5 秒（串口出现 `FACTORY RESET`），设备自动重启；
- 也可在 root shell 里执行 `ubus call ctcapd reset`，但优先用按键。

### 10.2a 串口命令行执行恢复出厂（bootipq 之后）

> 时序：`5018#` → `bootipq` 启动内核 → 回车登录 `root@VS010:/#` → 在系统 shell 里敲复位命令。`bootipq` 是 U-Boot 命令，重置动作发生在启动后的 Linux 层，不在 U-Boot 里做。

**先探测本机可用的复位命令**（运营商定制固件可能裁掉 `firstboot`）：

```sh
which firstboot jffs2reset ctcapd ubus reset
ubus list | grep -iE 'ctcapd|reset|system'
mount | grep -i overlay
df | grep ubi
```

**途径 1（首选，原厂通道）：ctcapd reset**（等同按键长按 5 秒）

```sh
ubus list | grep ctcapd          # 确认对象存在
ubus call ctcapd                 # 列出可用方法名（reset / reboot / factory）
ubus call ctcapd reset           # 触发恢复出厂，通常内部自动重启
```

方法名以第二条命令列出的为准；不叫 `reset` 时换成实际名（如 `factory`、`defaults`）。

**途径 2（OpenWrt 标准兜底）：firstboot / jffs2reset**（本机 Chaos Calmer 1.0.1，4.4.60）

```sh
firstboot -y        # 标记并清空 overlay（rootfs_data / ubi0_4）
reboot
# 若 firstboot: not found，试旧版：
jffs2reset -y
reboot
```

**途径 3（兜底，手动清 overlay）：仅前两条都不存在**

运行中 `/etc` 是 overlay 联合挂载，建议进单用户 `init=/bin/sh` 后做；正常 shell 下先核对上层设备（本机应为 `/dev/ubi0_4` 挂 `/overlay`）：

```sh
mount | grep -i overlay                       # 先记下上层设备
umount /etc /lib /data /cfg /ini /overlay 2>/dev/null

mkdir -p /tmp/ov
mount -t ubifs ubi0_4 /tmp/ov
rm -rf /tmp/ov/* /tmp/ov/.[!.]* /tmp/ov/..?*
umount /tmp/ov

reboot
```

**清除范围对照**（基于本机分区表实测）

| 途径 | overlay `ubi0_4`（shadow、UCI、telnet/SSH 开关、配置） | cu-apps `ubi1_0`（`/CuInform` 原厂应用数据） | rootfs / kernel / ART / SBL / QSEE |
| --- | --- | --- | --- |
| `ctcapd reset` | 清（模拟按键） | 范围以原厂脚本为准，未确认 | 不动 |
| `firstboot` / `jffs2reset` | 清 | 不动 | 不动 |
| 手动清 `/overlay` | 清 | 不动 | 不动 |

> 若要清的是 U-Boot 环境变量（bootargs/bootcmd 被改过），那在 `5018#`（bootipq 之前）做：`printenv` 查看；`setenv bootargs "$oldbootargs"` 恢复；`env default -a`（老 U-Boot 未必支持，命令名以 `help env` 为准）；`saveenv` 后 `bootipq`。

### 10.3 reset 后串口进系统

1. 串口参数不变：115200 / 8 / 无校验 / 1 停止位 / 无流控；
2. 正常启动，**不需要中断 U-Boot**（不用按 Ctrl+C）；
3. 等到 `Please press Enter to activate this console.` 按回车；
4. 登录：用户 `root`，密码为空（直接回车）。

### 10.4 固化 Telnet（重启保留）

```
uci set network.telnet.enable='1'
uci commit network
/etc/init.d/telnet enable
/etc/init.d/telnet restart
ps | grep -v grep | grep telnetd
```

最后一条能看到 `/usr/sbin/telnetd -F` 即成功。

### 10.5 设置 Root 密码（重启保留）

```
passwd root
```

按提示输入两次新密码。确认 shadow 已写入哈希：

```
cat /etc/shadow
```

`root:` 后面不再是空字段即生效。

### 10.6 设置 Web 管理员密码（可选）

登录入口只认 `user` 和 `admin` 两个账号，共用 UCI 里存的密码：

```
uci set network.bindcode.passwd='你的Web密码'
uci commit network
```

### 10.6a 开启 SSH（dropbear，重启保留）

出厂配置里 dropbear 是关闭的（`enable '0'`），手动打开：

```
uci set dropbear.dropbear.enable='1'
uci commit dropbear
/etc/init.d/dropbear enable
/etc/init.d/dropbear restart
netstat -tlnp | grep :22
```

正常应看到 `0.0.0.0:22 LISTEN` 和 `:::22 LISTEN`。首次启动会在 `/etc/dropbear/` 自动生成主机密钥。默认配置已开密码登录、root 密码登录、root 登录，无需额外改。

电脑连接：

```
ssh root@192.168.2.1
```

密码与 telnet/串口的 root 密码相同（共用 `/etc/shadow`）；首次连接确认指纹输 `yes`。

> 排查：22 端口已 LISTEN 仍连不上，先看防火墙 LAN 输入策略是否默认 ACCEPT；dropbear 与 telnet 共用 root 哈希，注意不要把 telnet 密码和 Web 密码搞混。

> 兼容问题（OpenSSH 9.x 客户端）：dropbear 只提供 `ssh-rsa`（SHA-1）主机密钥，OpenSSH 9.7 默认禁用，报错 `no matching host key type found. Their offer: ssh-rsa`。临时连接：
>
> ```
> ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa root@192.168.2.1
> ```
>
> 客户端永久配置：`~/.ssh/config` 加 `Host 192.168.2.1` 段，`HostKeyAlgorithms +ssh-rsa`、`PubkeyAcceptedAlgorithms +ssh-rsa`。
>
> 服务端补现代密钥：`dropbearkey -t ecdsa -f /etc/dropbear/dropbear_ecdsa_host_key` 后重启 dropbear。

### 10.7 重启验证

```
reboot
```

起来后逐项检查：

```
ps | grep -v grep | grep telnetd     # telnetd 自启
ps | grep -v grep | grep dropbear    # dropbear 自启
uci get network.telnet.enable        # 应为 1
uci get dropbear.dropbear.enable     # 应为 1
cat /etc/shadow                      # root 哈希仍在
```

电脑侧：reset 后回到出厂路由模式，LAN DHCP 恢复，电脑可自动获取；不通就手动配 `192.168.2.2/24`，访问 `http://192.168.2.1`，telnet `192.168.2.1`。

### 10.8 注意事项

- 以上改动都写在 overlay 里：**正常重启保留，再次长按 reset 会被清掉**；
- 若 reset 后发现 telnet 开关/root 密码仍被开机脚本覆盖，需进一步分析 ctcapd 二进制的 reset 清除范围；
- 串口线在第一次进系统前不要拆，万一 reset 后起不来，串口仍是第一条救砖通道。

---

## 十一、刷机前全分区备份（实测，2026-12-12）

> 刷 OpenWrt 之前先把 NAND 全部分区、配置和系统信息拉到本地。备份目录：`D:\DevelopWorkspace\DoubaoWork\VS010-TTL\backup\`。

### 11.1 备份方式

- 通道：plink SSH（`root@192.168.2.1`，密码 123456，需带 ssh-rsa 兼容参数）；
- 原始分区：远端 `dd if=/dev/mtdblockN` 经 SSH 标准输出流式落本地，**不落路由器临时盘**；
- 校验：每个分区远端 `md5sum` 与本地 `certutil -hashfile MD5` 逐分区比对，结果见 `manifest.csv`；
- 脚本：`backup.ps1`（raw 分区批量拉取）、`backup-overlay.ps1`（挂载分区打包）、`manifest.ps1`（清单与复核）；日志 `backup.log` / `backup-overlay.log` / `manifest.log`。

### 11.2 备份清单

**原始镜像（mtd0–mtd21，共 21 个，MD5 全部 match=True）**

| 分区 | 名称 | 说明 |
| --- | --- | --- |
| mtd0 | 0:SBL1 | 一级引导，**勿覆盖** |
| mtd1 | 0:MIBIB | 引导表，**勿覆盖** |
| mtd2/3 | 0:BOOTCONFIG / 1 | 引导配置双份 |
| mtd4/5 | 0:QSEE / 1 | 安全执行环境双份，**勿覆盖** |
| mtd6/7 | 0:DEVCFG / 1 | 设备配置双份 |
| mtd8/9 | 0:CDT / 1 | 设备树双份 |
| mtd10 | 0:APPSBLENV | U-Boot 环境变量 |
| mtd11/12 | 0:APPSBL / 1 | U-Boot 双份，**勿覆盖** |
| mtd13 | 0:ART | 射频校准，**刷机绝不碰** |
| mtd14 | 0:TRAINING | 校准训练数据 |
| mtd15/16 | rootfs_1 / rootfs | 原厂 rootfs 双份，互为救砖 |
| mtd17 | plugins | 原厂插件分区 |
| mtd18 | kernel | 内核（ubi0 vol0） |
| mtd19 | wifi_fw | Wi-Fi 固件（ubi0 vol1） |
| mtd20 | bt_fw | 蓝牙固件（ubi0 vol2） |
| mtd21 | ubi_rootfs | 根文件系统 UBI 卷（ubi0 vol3，squashfs 只读层） |

**挂载中的 UBIFS 卷（无法在线读原始 mtdblock，按文件系统打包）**

| 分区 | 名称 | 备份文件 | 说明 |
| --- | --- | --- | --- |
| mtd22 | rootfs_data | `mtd22_rootfs_data_overlay.tar.gz` | 挂载 `/overlay`，归档 etc/lib/cfg/ini/data 上层，含 shadow、passwd、dropbear 主机密钥、全部 UCI 配置 |
| mtd23 | cu-apps | `mtd23_cu-apps.tar.gz` | 挂载 `/CuInform`，35 项原厂应用数据 |

> 这两个卷在线时设备被占用（`Resource busy`），dd/md5sum 都打不开；如需原始 NAND 镜像，要在 U-Boot 阶段用 tftp 读取。当前文件级归档已够恢复原厂配置。

### 11.3 系统信息快照

`system-info.txt` 存了：内核版本（4.4.60 armv7l，Chaos Calmer 1.0.1）、`/proc/mtd`、ubinfo 卷布局、内存/磁盘占用、`uci show network/dropbear/dhcp/system`、`/etc/shadow`。刷机前再核对一遍。

### 11.4 备份恢复要点

- 救砖时优先用 `mtd15 rootfs_1` / `mtd16 rootfs` 回刷；`mtd13 ART` 只在射频校准丢失时才考虑写回；
- 回写分区在路由器上用 `mtd write <bin> <分区名>`，大分区务必接串口，写失败断电会丢镜像；
- 本机现网配置（桥接、DHCP、密码）以 `system-info.txt` 和 overlay 归档为准，刷机后照着重配。

---

## 十二、OpenWrt 自编译环境（114 主机，2026-12-12）

### 12.1 环境与路径

- 编译机：Ubuntu `192.168.1.114`，用户 `cpw`，12 核 / 30GB 内存 / 180GB 可用；
- 工作目录：`/home/cpw/DevelopWorkspace/openwrt-build/`
  - `openwrt/`：OpenWrt 主线源码（HEAD `4c0619b`，内核 6.18，target `qualcommax/ipq50xx`）
  - `patches/`：社区补丁与被替换前的社区版 DTS 备份
  - `build.log` / `build.rc`：编译日志与退出码
- 连接：本机密钥 `D:\DevelopEnv\SshKeygen\192.168.1.114\192.168.1.114_key`
  - `ssh -i <密钥> cpw@192.168.1.114`
- 本地对应仓库：`D:\DevelopWorkspace\GitHub\openwrt`、`D:\DevelopWorkspace\GitHub\vs010-openwrt`

### 12.2 已完成的设备集成

| 项目 | 落点 | 说明 |
| --- | --- | --- |
| 设备树 | `target/linux/qualcommax/dts/ipq5018-vs010.dts` | 按主线 `ipq5018-pz-l8.dts` 骨架重写；社区旧 QSDK 节点名（dp1/dp2/switch、crypto/cryptobam）在 6.18 主线不存在，已改为 gmac0/gmac1/switch1 等主线命名 |
| 设备定义 | `target/linux/qualcommax/image/ipq50xx.mk` | `Device/unicom_vs010`，config@mp02.1，ipq5018，128k/2048，factory.bin（qsdk-ipq-factory-nand） |
| 网口脚本 | `ipq50xx/base-files/etc/board.d/02_network` | `unicom,vs010` 归入 pz-l8 组：lan1-3→eth1、wan→eth0（conduit 映射）；原先误插 mr3000d-ci 组已修正 |
| 首启配置 | `files/etc/uci-defaults/99-vs010-*` | dropbear 开启、时区/主机名、smartdns、dnsmasq 上游 |
| feeds | packages / luci / routing 已 update + install | smartdns、luci-app-smartdns、https-dns-proxy、adblock、sqm、wireguard-tools、luci-proto-wireguard、kmod-wireguard 均可见 |

### 12.3 关键决策与待验证项

- **首版 Wi-Fi 关闭**：256MB 内存跑 ath11k 容易 OOM（主线 pz-l8 / rax3000q 同样关闭 Wi-Fi）。DTS 中 `&q6v5_wcss`、`&wifi`、`&wifi1` 均 `status = "disabled"`；有线/LuCI 验证通过后，把这三处改 `"okay"` 再编第二版。
- **MAC 布局**：ART+0x00 = gmac0(eth0) `…DC:7B`，+0x06 = gmac1(eth1) `…DC:7A`，已按 mac-base 偏移 0/1 绑定。
- **LED / 按键（暂为猜测，待校正）**：当前 DTS 写的是复位键 GPIO33、状态灯 GPIO35；论坛真机实测值见 12.6（按键 GPIO32/34、LED GPIO31/33），有线通后按实测值改。
- **待编译验证**：DTS 节点引用、以太网 PHY/交换口映射、factory 镜像打包是否一次通过；报错以 `build.log` 为准。

### 12.4 编译命令（在 114 上）

```bash
cd /home/cpw/DevelopWorkspace/openwrt-build/openwrt
# 配置已生成（.config 选 qualcommax/ipq50xx/unicom_vs010）
make defconfig
make -j12 V=s
```

产物：`bin/targets/qualcommax/ipq50xx/*vs010*`（factory.bin 出厂镜像、sysupgrade.bin 升级镜像）。首次编译需下载工具链/内核，耗时较长；GitHub 源偏慢属正常。

### 12.5 社区仓库 vs 主线的差异（踩坑记录）

- 社区 DTS 用 `qcom,ath11k-calibration-variant`，主线 6.18 为 `qcom,calibration-variant`；
- 社区 `.config` 里的 `CONFIG_ATH11K_MEM_PROFILE_256M` 符号在当前 ath11k 已废弃，内存模式改由 DTS 属性 `qcom,ath11k-fw-memory-mode` 控制，未写入 .config；
- 社区 `build.yml` 用 sed 锚点 `cmcc,mr3000d-ci` 插网口分组，导致 vs010 落错组，已手动改到 pz-l8 组。

### 12.6 首版 initramfs 只起 lo 的排查（2026-12-13，已定位并回灌补丁）

**现象**：initramfs 能进 OpenWrt shell（`BusyBox / OpenWrt SNAPSHOT r39247`，model `Unicom VS010`），但 `ip addr` 只有 `lo`；两路 gmac 反复 deferred。

**日志关键行**：

```
spi-nand spi0.0: unknown raw ID e521e52100
spi-nand spi0.0: probe with driver spi-nand failed with error -95
mdio_bus 90000.mdio-1:11: deferred probe pending: (reason unknown)
platform 39c00000.ethernet: deferred probe pending: ipq5018-gmac-dwmac: failed to parse stmmac dt parameters
platform 39d00000.ethernet: deferred probe pending: ipq5018-gmac-dwmac: failed to parse stmmac dt parameters
```

**因果链（已逐层核实源码）**：

1. 板载闪存为 **Dosilicon DS35M1GA**（SPI-NAND，MFR `0xE5`，ID 第二字节 `0x21`；读到的 `e5 21 e5 21 00` 即厂商+型号字节）；
2. 主线 6.18 的 `drivers/mtd/nand/spi/` 没有 Dosilicon 厂商驱动，spinand 厂商表匹配返回 `-EOPNOTSUPP(-95)` → NAND 控制器/ART 分区枚举不出来；
3. ART 分区的 nvmem-cell（`hw_mac_addr`）提供者缺失 → gmac 节点 `of_get_mac_address()` 返回 `-EPROBE_DEFER`；
4. 两路 gmac 都因取 MAC 被 defer，故有线接口一个都没起来。**DTS 的 gmac/mdio 拓扑本身与 pz-l8 一致，不是设备树节点错误。**

**处理**：回灌 Qualcomm QPIC SNAND 适配的 Dosilicon 驱动补丁（源自 OpenWrt PR #22656 / ImmortalWrt，含 DS35M1GA 条目）：

```
target/linux/qualcommax/patches-6.18/0402-mtd-spinand-add-dosilicon.patch
```

补丁内容：新增 `drivers/mtd/nand/spi/dosilicon.c`，并在 `Makefile`、`core.c` 厂商表、`include/linux/mtd/spinand.h` extern 声明中登记。`patch -p1 --dry-run` 全部 hunk 通过；重编时日志确认 `patching file drivers/mtd/nand/spi/dosilicon.c`，无 FAILED。

> 待第二版 DTS 核对的实测硬件事实（来自论坛真机提取的厂商固件 DTS，与当前按 pz-l8 猜的 GPIO/交换口有出入，见下）：
> - **按键**：WPS = GPIO34；复位 = GPIO32（厂商固件里长按复位）；
> - **LED**：电源红 = GPIO31，WAN 绿 = GPIO33；
> - **交换芯片 QCA8337（MDIO1，@17）**：口 `@2=wan`、`@3=lan1`、`@4=lan2`、`@6=CPU/SGMII→dp2`；PHY `@1=wan`、`@2=lan1`、`@3=lan2`；
> - **WAN 口**走 IPQ5018 内部 GE PHY（MDIO0 地址 7，gmac0），不经交换芯片；交换芯片只带 LAN。
>
> 首版先只修 NAND 驱动让有线起来；以太网能通后，再按上述实测值校正 DTS 的 LED/按键/交换口映射。

### 12.7 驱动补丁首版编译失败：操作宏不兼容 6.18（已修复，重编通过）

第一次 clean 重编到 `drivers/mtd/nand/spi/dosilicon.o` 时报错：旧 Rockchip/ImmortalWrt 文件用的操作宏在 6.18 已改名/改签名，编译器隐式声明后级联出 `initializer element is not constant`。

**6.18 现有宏签名**（对照内核 `include/linux/mtd/spinand.h` 与现存厂商驱动 `xtx.c`）：

- 读缓存变体（5 参，末尾 `freq` 传 0）：
  - `SPINAND_PAGE_READ_FROM_CACHE_1S_4S_4S_OP(addr, ndummy, buf, len, freq)`
  - `SPINAND_PAGE_READ_FROM_CACHE_1S_1S_4S_OP(addr, ndummy, buf, len, freq)`
  - `SPINAND_PAGE_READ_FROM_CACHE_1S_1S_1S_OP(addr, ndummy, buf, len, freq)`
- 编程加载变体（4 参，无 freq）：
  - `SPINAND_PROG_LOAD_1S_1S_1S_OP(reset, addr, buf, len)`，`reset=false` 时 opcode 取 `0x84`（QPIC SNAND 不支持 `0x02`，保留 `false`）。

**改动**：仅替换 `dosilicon.c` 顶部三个 `SPINAND_OP_VARIANTS`（read/write/update）；OOB 布局、ECC 状态判定、芯片表项用的 `SPINAND_INFO / NAND_MEMORG / NAND_ECCREQ / SPINAND_INFO_OP_VARIANTS / SPINAND_ECCINFO` 等 API 与 6.18 一致，无需改。改完重新生成 `0402-mtd-spinand-add-dosilicon.patch`（`dosilicon.c` 仍 276 行，hunk 头 `+1,276` 匹配）。

**结果**：`make target/linux/clean` 后 `make -j12 V=s` 重编 `build rc=0`，日志确认 `CC drivers/mtd/nand/spi/dosilicon.o` 通过、无 `error:`/`FAILED`，五个 `*vs010*` 产物于 20:43 重新生成（旧的 17.xM 产物是缺驱动那版，不可用于有线验证）。

> 下一步：用新的 `initramfs-uImage.itb` 经 U-Boot tftp 内存启动，看串口是否出现 Dosilicon/DS35M1GA 探测成功、MTD 分区枚举出来、两路 gmac 拿到 ART MAC 并起接口；再决定第二版 DTS 校正。

### 12.8 真机内存启动结果（2026-12-13，内核侧阻塞已解除）

新 `initramfs.itb`（18147764 字节，`bootm 0x44000000`）启动后，串口日志确认：

- **NAND 驱动生效**：`spi-nand spi0.0: dosilicon SPI NAND was found. 128 MiB, block 128 KiB, page 2048, OOB 64`；不再有 `unknown raw ID e521…` / `-95`。
- **18 个 MTD 分区枚举成功**，含 `0:art`（0x780000-0x880000）、`rootfs`、`rootfs_1`、`plugins` 等。
- **两路 gmac 不再 defer**：
  - `39d00000.ethernet eth1` → qca8k 交换芯片 `90000.mdio-1:11`，SGMII Link Up 1Gbps，捞出 `lan1/lan2/lan3` 与 `wan` 四个 DSA 口；
  - `39c00000.ethernet eth0` → IPQ5018 内部 PHY `88000.mdio-1:07`，Link Up 1Gbps。
- **br-lan 已桥接** `lan1/lan2/lan3`；网络分组：LAN=`lan1 lan2 lan3`（conduit eth1），WAN=`wan`（conduit eth0）。

仍待确认（日志未显示）：br-lan 是否拿到 `192.168.2.1`、eth0/eth1 是否取到 ART MAC、PC 能否 ping 通 / 进 LuCI。当前 DSA 口名与交换口/PHY 映射仍是按 pz-l8 猜的，属第二版校正项。

### 12.9 第二版：按论坛真机实测校正交换口/PHY/LED/按键（2026-12-13，待真机复测）

首版内存启动后所有 DSA 口 `NO-CARRIER`、br-lan DOWN，根因是首版 DTS 照搬 pz-l8 猜测的交换口/PHY 映射，与真机不符。从 OpenWrt 论坛 solved 帖取到真机 swconfig 实测拓扑，重写 `ipq5018-vs010.dts`，并把 02_network 中 vs010 从共享块拆出。

**校正后拓扑**

- `gmac0(eth0)` → IPQ5018 内部 GE PHY（mdio0 @7, ge_phy），最右网口，归 LAN 桥接成员；
- `gmac1(eth1)` → SGMII → QCA8337 port6（CPU 口，fixed-link 1000/full）；
- QCA8337（mdio1 @17）：port2=wan(phy@1)、port3=lan1(phy@2)、port4=lan2(phy@3)；port0/1/5 未用，不再注册 phy@0/phy@4；
- 按键：reset=GPIO32、WPS=GPIO34；LED：电源红=GPIO31(status,on)、WAN/绿=GPIO33(status,off)；wlan1 reset hog=GPIO27。

**DTS 反编译核对**（内核自带 dtc 反编译产出的 image dtb）：mdio1 仅 phy@1/@2/@3；switch@17 port2=wan / port3=lan1 / port4=lan2 / port6 ethernet=gmac1；keys reset/wps 在位。仅一条无害告警 `avoid_unnecessary_addr_size`。

**02_network vs010**：`lan1 lan2 eth0` 桥接 LAN，`wan` 为 WAN；conduit lan1/lan2/wan → eth1。

**LAN 固定 IP**：新增 `files/etc/uci-defaults/99-vs010-network`，把 `network.lan.ipaddr` 固定 `192.168.2.1/24`，与手册一致。

**重打包**：不 clean，`make -j12 V=s` 重打包 rootfs 与镜像，`repack rc=0`；新五件套已拉回本地 `D:\DevelopWorkspace\DoubaoWork\VS010-TTL\`，SHA256 与 114 远端逐一核对一致；短名副本 `initramfs.itb`（18150072 字节）已同步为新 itb。

**第二次真机内存启动结果（2026-12-13 13:26，日志 202612131326.log）**

- 已打通：NAND/ART 分区枚举正常；qca8k CPU SGMII Link Up 1Gbps；eth0（内部 GE PHY @7）Link Up 1Gbps 并进 br-lan 转发；`br-lan` 拿到 `192.168.2.1/24`，PC 可 ping 通、浏览器可进 LuCI 登录。校正 DTS 方向正确。
- 待验证：`lan1/lan2/wan` 三个交换口当前 `NO-CARRIER / LOWERLAYERDOWN`，原因是网线插在 eth0 内部 PHY 口、交换口未插线；需把网线依次插到 lan1/lan2 实测对应口是否 Up（见下）。
- MAC（已复核通过）：第三版内存启动（日志 202612131600.log）确认 `eth0=…7B`（ART+0x00）、`eth1=…7A`（ART+0x06），修正生效。四口回归：LAN3=eth0、LAN2=lan2、LAN1=lan1、WAN=wan 均按实测拓扑出链路；WAN 口不进 br-lan、br-lan DOWN 属预期。MAC 项闭环。

**交换口插线实测结果（2026-12-13 15:20，日志 202612131520.log）**：四嘴逐一插线，映射全部正确：

| 面板丝印 | 内核口 | 交换 PHY / 端口 | 实测链路 |
| --- | --- | --- | --- |
| LAN3（挨着 reset）| eth0 | IPQ5018 内部 GE PHY @7 | Link Up 1Gbps，br-lan 转发 ✓ |
| LAN2 | lan2 | phy@3 / switch port4 | Link Up 1Gbps，br-lan 转发 ✓ |
| LAN1 | lan1 | phy@2 / switch port3 | Link Up 1Gbps，br-lan 转发 ✓ |
| WAN | wan | phy@1 / switch port2 | Link Up 1Gbps；wan 不在 br-lan，故 br-lan DOWN 属预期 ✓ |

结论：QCA8337 三个交换口 + 内部 eth0 口全部工作，DTS 交换口/PHY/LED/按键映射与真机一致，主线有线链路验证通过。

---

## 十三、编译产物使用与刷写步骤（2026-12-13）

> 本地固件目录：`D:\DevelopWorkspace\DoubaoWork\VS010-TTL\`。5 个文件 SHA256 已与 114 远端 `sha256sums` 全部核对一致。首版 Wi-Fi 关闭，只验证有线 + LuCI + SSH。

### 13.1 五个产物的用途与选择

| 文件 | 本质 | 什么时候用 |
| --- | --- | --- |
| `...-initramfs-uImage.itb`（17.3M） | 内存镜像 FIT（内核 + 临时根文件系统），不含可写 Flash 层 | **第一步**：串口 tftp 加载到 RAM 启动验证，断电即还原，不写 NAND |
| `...-squashfs-sysupgrade.bin`（17.3M） | 系统升级包（内核 + UBI rootfs，不改分区布局） | **第二步**：在已运行的 OpenWrt（含 initramfs 内存运行）里 `sysupgrade` 写入 NAND |
| `...-squashfs-factory.ubi`（18.1M） | 纯 UBI 镜像（ubinize 产物，未做 FIT 封装） | U-Boot 阶段 `tftpboot` → `flash rootfs` 全新刷写；或 Linux 下 `ubiupdatevol` / `mtd write` |
| `...-squashfs-factory.bin`（18.1M） | factory.ubi 经 `mkimage` 打的 QSDK FIT 镜像（`qsdk-ipq-factory-nand`） | 原厂 Web 升级接口、或认 FIT 的 U-Boot `flash` 命令；与 `.ubi` **同源二选一，不要都刷** |
| `...manifest`（6.5K） | 软件包清单，核对用，**不刷** | 核对包版本 |

> factory.bin 与 factory.ubi 内容同源（都来自 `append-ubi`），差别仅在打包格式：`.ubi` 是裸 UBI，`.bin` 是 QSDK/U-Boot 认的 FIT 封装。

### 13.2 推荐路线（安全顺序）

1. **initramfs 内存试跑**：不写 Flash，先确认主线 6.18 内核能起、有线能通、LuCI/SSH 可连；
2. 内存验证通过后，**用 sysupgrade.bin 写入 NAND**（最标准，从运行中的 OpenWrt 执行）；
3. 仅当 sysupgrade 走不通、需要从 U-Boot 全新刷写时，才用 factory.ubi（或 factory.bin）。

### 13.3 第一步：initramfs 内存试跑（不写 Flash）

**电脑侧准备**

- 网线插路由器 LAN 口（复位键旁网口），电脑网卡固定 `192.168.2.2/24`，不用 DHCP；
- tftpd64 选 `192.168.2.2`，目录指向固件所在目录；建议把长文件名的 itb 改成短名（如 `initramfs.itb`），避免大小写/长名问题；
- 防火墙放行 TFTP（UDP 69）；串口 115200 8N1 已接好。

**串口进 U-Boot**（手册第五节）：上电中断 autoboot，提示符 `5018#`。

```
setenv serverip 192.168.2.2
setenv ipaddr 192.168.2.1
tftpboot 0x44000000 initramfs.itb
bootm 0x44000000
```

- 加载地址 `0x44000000` 为 QSDK/手册常用地址；若 `bootm` 报地址或加载错误，换 `0x4B000000` 重试（两条命令里的地址一起换）；
- `tftpboot` 回显 `Bytes transferred = ... (xxxx hex)` 记录长度，备用；
- 内核起来后，串口控制台或 SSH 连 `192.168.2.1`（OpenWrt 默认 root 首启无密码，LuCI 首次进入会要求设密码；首启 uci-defaults 已配好 dropbear）。

**内存版验证项**

```
ip a                 # 看 br-lan 192.168.2.1、eth0/eth1 是否 UP
logread              # 内核/服务日志，有无报错
ethtool eth0; ethtool eth1   # 看链路状态与速率
```

浏览器开 `http://192.168.2.1` 看 LuCI；插网线看对应网口灯与链路。这一阶段断电重启即回到原厂 Flash，不影响现有系统。

### 13.4 第二步：sysupgrade 写入 NAND

内存版（或 NAND 上的 OpenWrt）验证通过后，把 `sysupgrade.bin` 传到路由器 `/tmp`（scp / TFTP / U 盘均可）：

```
sysupgrade -n /tmp/openwrt-qualcommax-ipq50xx-unicom_vs010-squashfs-sysupgrade.bin
```

- `-n` 首刷不保留配置（干净安装）；想保留当前配置去掉 `-n`；
- 刷完自动重启，之后即从 NAND 启动 OpenWrt；
- **注意（2026-12-13 实测）**：本机是 vendor QSDK 引导，首次从原厂落盘不能用这个 sysupgrade tar（见 13.7）；首刷走 factory 镜像。`sysupgrade.bin` 只在 OpenWrt 已从 NAND 跑起来之后，用于后续升级。

### 13.5 备选：U-Boot 全新刷 factory.ubi / factory.bin

仅当 sysupgrade 路线不可用、需要在 U-Boot 阶段全新写入时使用（全程保留串口）：

```
setenv serverip 192.168.2.2
setenv ipaddr 192.168.2.1
tftpboot 0x44000000 openwrt-...-squashfs-factory.ubi
flash rootfs 0x44000000 0x<SIZE>
reset
```

- `<SIZE>` 用 `tftpboot` 回显 `Bytes transferred` 的十六进制值（如 `0xde0000`）；
- 若原厂 Web 升级接口可用（社区 flash.py / API `/admin/advance/upgrade`），则用 `factory.bin` 走 Web 上传；
- factory.bin 与 factory.ubi 二选一，切勿重复写入。

#### 13.5a 实测引导链与活动槽（2026-12-13，原厂系统内只读采集）

- **活动 rootfs 槽**：`/sys/class/ubi/ubi0/mtd_num=16`，即 mtd16 `rootfs` 为当前活动槽；mtd15 `rootfs_1` 为备份槽。
- **内核备份**：ubi0 卷 `kernel`（ubi0_0）与 mtd18 `kernel` 头部逐字节相同（FIT，大小 `0x42bd04`）。bootconfig(mtd2) 分区描述含 `0:HLOS`（内核分区）与 `rootfs`。
- **环境**：`bootcmd=bootipq`、`bootargs=console=ttyMSM0,115200n8`、`ipaddr=192.168.1.100`；env 中无显式选槽变量。
- **未决点**：stock `bootipq` 究竟从 HLOS/mtd18 还是从 rootfs UBI 的 `kernel` 卷取内核，需进 U-Boot shell `printenv`/`help flash` 确认。只写 rootfs UBI 若仍回落原厂，需把主线内核 FIT 补写到 HLOS/mtd18。
- **推荐顺序**：① 串口进 U-Boot 先侦察（命令、引导来源、选槽）→ ② 优先 U-Boot `flash rootfs` 写 factory.ubi；stock APPSBL 无 `flash` 命令时，改在原厂 shell 直写：
  ```
  # 路由器侧 TFTP 拉到 /tmp，先核对 sha256 与本地一致
  mtd write /tmp/factory.ubi rootfs      # 活动槽 mtd16；切勿写 mtd13 ART / mtd4 QSEE / mtd0 SBL1
  reboot
  ```
- **Web 路线**：本台 Web 为定制 QSDK（登录走 XHR 表单、CGI 在 uhttpd 模块内），账号/机型校验未核对；社区 flash.py 默认账号 `user`、密码 `mzxgfwlpt00`，与本机 Web 密码 `123456` 不同，走 Web 前需先试通登录。

### 13.6 风险与注意事项

- 原厂是 QSDK 双 rootfs 布局，主线 OpenWrt 的 UBI/分区布局与原厂不同；刷机前已备齐全分区备份（见第十一节，mtd0–mtd21 raw + overlay/cu-apps tarball），救砖可回刷；
- `0:ART`（mtd13）、SBL1、QSEE 等分区绝不覆盖；
- 首版 Wi-Fi 关闭，只验证有线；有线稳定后再把 DTS 三处 `status` 改 `"okay"` 编第二版开无线；
- 第一次刷写全程不要断电、不要拔网线；串口线在确认 OpenWrt 稳定启动前不要拆。

### 13.7 落盘实测：sysupgrade 首刷未从 NAND 启动（2026-12-13，根因定位）

**现象**：initramfs 内存版验证通过后，`sysupgrade -n /tmp/sysupgrade.bin` 提示 `Commencing upgrade. Closing all shell sessions.` 会话随即断开；重启后电脑网卡仍是 192.168.2.2/24、1Gbps Connected，但 `192.168.2.1` 不通；串口 `bootipq` 进的是原厂系统，SSH 可连。

**复核结论（SSH 进原厂后采集）**：

- 当前内核 `Linux 4.4.60 armv7l`，OpenWrt chaos_calmer 1.0.1，cmdline `ubi.mtd=rootfs root=mtd:ubi_rootfs rootfstype=squashfs`，board `ap-mp02.1`；
- 24 个原厂 MTD 分区齐全；ubi0 卷 `kernel / wifi_fw / bt_fw / ubi_rootfs / rootfs_data`，ubi1 卷 `cu-apps`；
- mtd15(rootfs_1)、mtd16(rootfs) 两槽附加后卷名仍是原厂同一套；mtd18 kernel 头部为 FIT 魔数 `d0 0d fe ed`（原厂内核 FIT 完好）；ART(mtd13)、QSEE 未动 → **未砖，原厂可正常启动**。

**根因（镜像格式对照）**：

- 本机 `sysupgrade.bin` 头部是 `sysupgrade-unico…`（tar 归档），`UbiFit` 为 `KERNEL_IN_UBI`，内核放在 UBI 卷内，**不含 vendor 引导/升级程序要的裸 FIT 内核**；它面向"已在跑 OpenWrt 的机器"做升级，不负责写 vendor 独立 kernel 分区。
- 社区 vs010 首刷产物 `factory.img = append-ubi | qsdk-ipq-factory-nand`（FIT，头部 `d0 0d fe ed`，内含 `ubi` 段），与我们的 `factory.bin` 是**同一套流水线，仅扩展名不同**；vendor Web 升级接口或 U-Boot `flash rootfs` 认的是这个 factory FIT/UBI，不认 sysupgrade tar。
- 因此首刷 OEM→OpenWrt 应走 factory 镜像（见 13.5 / 14.7）；`sysupgrade.bin` 只在 OpenWrt 已从 NAND 跑起来之后，用于后续升级。

**证据**：

- 五件套头部魔数：sysupgrade.bin `73 79 73 75…`（sysupgrade tar）；factory.bin `d0 0d fe ed`（FIT）；factory.ubi `55 42 49 23`（UBI#）。
- 社区仓库 `D:\DevelopWorkspace\GitHub\vs010-openwrt`：`FLASHING.md`（Web API `/api/;stok=…/admin/advance/upgrade` 与 U-Boot `flash rootfs` 两条路）、`flash.py`、`.github/workflows/build.yml` 第 61–62 行 `factory.img := append-ubi | qsdk-ipq-factory-nand`。

**补充**：ubi0 卷 `kernel`（ubi0_0）与 mtd18 `kernel` 头部逐字节相同（同为 FIT 镜像、大小 `0x42bd04`），二者互为内核备份。因此 stock APPSBL 到底从 UBI 内核卷还是从 mtd18 取内核，决定了只写 rootfs UBI 能否起来；若走 U-Boot 直写 factory.ubi 后仍回落原厂，需再把主线内核 FIT 写到 mtd18。

**APPSBL 环境（只读解析 mtd10 APPSBLENV）**：`bootcmd=bootipq`、`bootargs=console=ttyMSM0,115200n8`、`ipaddr=192.168.1.100`。`bootipq` 是 stock APPSBL 内置命令（不在 env 里），具体从哪个分区/卷取内核需进 U-Boot shell `printenv`/`mtd list` 复核；串口 COM3 当前被 PuTTY(PID 7608) 占用。

**待办**：

1. ~~用 factory.bin（Web 通道）或 factory.ubi（U-Boot 通道）按 13.5 全新刷写~~（已完成，见 13.8）；
2. 下次若再在内存版跑 sysupgrade，必须把刷写全程日志落盘（串口 tee 或 SSH 重定向到文件），核对 ubiformat / 写卷是否真的成功；
3. 落盘成功后复核 eth0/eth1 MAC（…7B / …7A）与四口链路。

### 13.8 落盘成功记录（2026-12-13，U-Boot `flash rootfs` 路线）

**操作**：U-Boot shell 下 `tftpboot 0x44000000 factory.ubi`（19005440 字节，`0x1220000`）→ `flash rootfs 0x44000000 0x1220000`。擦除 offset `0x3140000`、size `0x2840000`（活动槽 mtd16 rootfs），`19005440 bytes written: OK`。

**引导链结论（实测）**：`bootipq` 附加 mtd15(rootfs)，从 UBI **`kernel` 卷**读取 FIT 到 `0x44000000` 并加载（日志 `Read 0 bytes from volume kernel` → `Loading kernel from FIT Image at 44000000`）。**只写 rootfs UBI 即可，不需要补写 mtd18/HLOS**；之前"内核双备份"的担忧已排除。

**启动成功证据**（串口日志 `202612131829.log`）：

- `Linux version 6.18.67 (cpw@ubuntupc)`、`Machine model: Unicom VS010`；
- `Mounted root (squashfs filesystem) readonly`，UBIFS `rootfs_data` overlay 挂载；
- eth1 SGMII→QCA8337 Link Up 1Gbps；eth0（内部 GE PHY）Link Up 1Gbps，进 br-lan forwarding；
- 落到 `OpenWrt SNAPSHOT, r39247-4c0619be56`，`root@VS010:~#`；
- 电脑侧：以太网 `192.168.2.2/24`，ARP 学到 `d8:3d:cc:a2:dc:7a`（eth1 …7A），22/80 端口通；LuCI `http://192.168.2.1/` HTTP 200。

**落盘后复核（2026-12-13，SSH 进主线采集）**：

- 系统：`OpenWrt SNAPSHOT r39247-4c0619be56`，`qualcommax/ipq50xx`，`aarch64_cortex-a53`；
- 地址：br-lan `192.168.2.1/24`；电脑以太网 `192.168.2.2/24`，22/80 通（ICMP 被防火墙挡，ping 不通属正常）；
- MAC：eth0 `d8:3d:cc:a2:dc:7b`（…7B）、eth1 `d8:3d:cc:a2:dc:7a`（…7A），闭环正确；
- 无线：`/sys/class/ieee80211` 为空、`iw dev` 无设备，确认三处 `status="disabled"` 生效；
- 端口 carrier：eth0=1（内部 PHY 面板口，电脑当前插此口）；DSA 口 wan/lan1/lan2=0（未插线）。
- 主线分区枚举 18 个 MTD：rootfs=mtd15、rootfs_1=mtd16、plugins=mtd17（编号与原厂不同，属主线 DTS 分区表）。
- 主线 dropbear 指纹（落盘后，覆盖旧原厂记录）：ED25519 `SHA256:LeEecqT1k8PhsgcEQ1Xen9LkIjgurSbtnA+zbBx9vdk`；RSA `SHA256:2xlOyKbnrbgVdQeo+MxW4pz4Y/77vbZcGlQRZU78f8Y`。root 密码 `123456`。

**已知配置瑕疵（待后续校正，不影响当前连通）**：

1. br-lan bridge ports 为 `lan1 lan2 eth0 lan1 lan2 lan3`：lan1/lan2 重复，且引用了 DTS 中不存在的 `lan3`（悬空，无害）；02_network 中 vs010 段应为 `lan1 lan2 eth0` 入 LAN、`wan` 入 WAN。
2. ~~WAN/LAN 角色待校正~~（2026-12-13 复核：**当前配置正确，无需对调**）。论坛 Solved 楼层真机 swconfig 实测的 maxdarksol DTS 端口映射为：交换 port2=面板 WAN(label wan)、port3=LAN1、port4=LAN2，port0/1/5 未用，port6=CPU/SGMII；内部 GE PHY(mdio0@7, eth0) 是最右口（原厂 NWRT 把它当 WAN 用、面板丝印对调），**在 OpenWrt 下是普通 LAN 口，与 lan1/lan2 桥在一起**。本主线 DTS/02_network 与此逐字一致（`lan1 lan2 eth0` 入 LAN、`wan` 入 WAN）。论坛头部概括注释"Switch 4x GbE LAN / WAN=internal GE PHY"是早期笼统说法，Soled 楼层注释已修正；切勿据此把 eth0 改成 WAN、交换口改 LAN——那会与面板实测相反、破坏已验证的联网。
3. 精简镜像未装 `ethtool`/`bridge` 命令，链路状态读 `/sys/class/net/<port>/carrier`。

**自动引导验证（通过，2026-12-13）**：断电、拔掉 TTL 串口线后上电重启，LuCI `192.168.2.1`、SSH 均可正常连接。证实此前停在 `IPQ5018#` 是串口杂散字符中断 autoboot，NAND 落盘与自动引导均正常。

**系统健康度（SSH 采集）**：

- 内存 183MB total，available 76MB，无 swap、无 OOM/panic；overlay 15.5M 仅用 60K；
- 服务在跑：dropbear、uhttpd(LuCI)、dnsmasq、smartdns；firewall enabled；
- dmesg 仅两条无害提示：`psci: Firmware Bug: failed to set PC mode`、`check access for rdinit=/init failed: -2, ignoring`；
- 路由表仅 LAN 直连 `192.168.2.0/24 dev br-lan`，WAN 未插线上游；DHCP 租约为空（电脑静态 IP，正常）。

### 13.9 功能完整性测试矩阵（2026-12-13）

**已通过（SSH/Web 远程已验）**：

| 项 | 结果 |
| --- | --- |
| NAND 启动 | 主线 6.18.67，自动引导，断电拔 TTL 重启正常 |
| 管理面 | LuCI 80、SSH 22、ping；br-lan `192.168.2.1/24` |
| MAC | eth0 …7B、eth1 …7A，闭环正确 |
| DHCP | LAN 池 100–249、租约 12h、dhcpv4/v6 + RA/SLAAC |
| 防火墙 | lan→wan 转发、wan NAT(masq)、wan 入站 REJECT |
| 系统 | 主机名 VS010、时区 Asia/Shanghai、NTP 开启 |
| 持久化 | overlay(ubi0_2) rw，密码/配置重启保留 |
| 包管理 | apk-tools 3.0.5（本快照用 apk，非 opkg） |
| LED | red:status / green:status 已注册（当前红灭绿亮） |
| 无线 | 无 ieee80211 设备，按设计关闭 |
| 资源 | 可用内存 76MB，overlay 仅用 60K，无 OOM/panic |

**四口插线实测（2026-12-13）**：

| 面板丝印 | 内核口 | PHY/端口 | 链路 | 桥接 | 结果 |
| --- | --- | --- | --- | --- | --- |
| LAN1 | lan1 | phy@2 / switch port3 | 1000M 全双工，carrier=1 | br-lan | ✓ |
| LAN2 | lan2 | phy@3 / switch port4 | 1000M 全双工，carrier=1 | br-lan | ✓ |
| LAN3（挨着 reset） | eth0 | 内部 GE PHY mdio0@7 | 千兆 | br-lan | ✓ |
| WAN | wan | phy@1 / switch port2 | 1000M 全双工，carrier=1 | 隔离，不在 br-lan | ✓ DHCP 拿到上游地址 |

- 实测：接 LAN1 时 `lan1` Up；接 LAN2 时 `lan2` Up；接 LAN3 时 `eth0` Up；接 WAN 口后 LAN 侧断连（WAN/LAN 隔离正常）。
- **Web 端口列表重复/lan3 现象（非硬件故障，已清理）**：LuCI 曾显示 `eth0 lan1 lan1 lan2 lan2 lan3 wan`。内核桥实际成员仅 `eth0 lan1 lan2`；`/etc/config/network` 的 bridge ports 原为 `lan1 lan2 eth0 lan1 lan2 lan3`，后一组 `lan1 lan2 lan3` 是历次启动 `board_config_flush` 累积残留（`lan3` 是不存在的悬空端口），并非 02_network vs010 段重复生成。
  - **清理操作（2026-12-13）**：备份 `/etc/config/network`（路由器 `/tmp/network.bak-vs010`，本地 `backup/network-before-port-cleanup.txt`）；`uci delete network.@device[0].ports` 后重建为 `lan1 lan2 eth0`，`uci commit network`；重启网络并 reboot 复核。
  - **复核结果**：重启后 uci ports 仍为 `lan1 lan2 eth0`；`brctl show` 桥成员 `eth0 lan1 lan2` 干净无重复、无 lan3；ubus 枚举仅 `br-lan/lo/wan/wan6`；WAN 仍 DHCP 192.168.1.42 出网正常。残留 `lan3` 字样仅存于 `01_leds` 的 LED 触发配置与 `.bak` 历史备份，属 LED 待办。

**WAN 联网 / NAT 实测（2026-12-13，WAN 接上游 CMCC-CPW，LAN1 接电脑）**：

| 项 | 结果 |
| --- | --- |
| WAN DHCP | `wan` 拿到 `192.168.1.42/24`，默认路由 `default via 192.168.1.1 dev wan`，网关邻居 REACHABLE（`c8:98:28:a7:6d:80`） |
| 路由器侧出网 | ping 网关 192.168.1.1 1ms；ping 公网 223.5.5.5 8.7ms 零丢包；DNS 上游 192.168.1.1，本地 127.0.0.1 转发，解析 openwrt.org A/AAAA 成功 |
| LAN→WAN NAT | 电脑禁用 WLAN、走以太网经路由器：ping 223.5.5.5 8–19ms 零丢包，TTL=51（经 NAT 转发）；电脑 DNS 走 192.168.2.1 解析 openwrt.org 成功 |
| 防火墙 | nft：forward 默认 drop；`iifname br-lan → forward_lan`、`accept_to_wan oifname wan` 转发计数 891 包；wan 入站 REJECT |
| 软件源 | `apk update` 成功，内置 snapshots 源四个索引全部 OK，9597 个包可用；HTTPS 访问 downloads.openwrt.org 正常 |

**待物理插线验证**：

1. ~~四口映射~~（已完成，见上表）；
2. LAN 多口互通：两个 LAN 口各接一台机器，同网段互 ping（当前仅一台电脑，待补）；
3. ~~WAN 上游 DHCP/路由/NAT 出网~~（已完成，见上表）；
4. ~~apk 源可连~~（已完成，见上表）。

**待后续版本 / 已知问题**：

1. 按键：DTS `reset-button`/`wps-button` 节点在，但 `/proc/bus/input/devices` 为空，input 未注册，需查 GPIO/有效电平绑定；
2. LED 触发：当前 `trigger=none`，未绑 netdev；可按需配 `default-on`/`netdev` 网口灯；
3. ~~桥接端口瑕疵：悬空 `lan3` + 重复 lan1/lan2~~（已清理，见上；仅 01_leds 仍残留 lan3 LED 引用，随 LED 项处理）；
4. ~~WAN/LAN 角色反~~（已核对：与论坛 Solved DTS 一致，eth0=LAN、交换 port2=WAN，无需改；见瑕疵 2）；
5. 无线：当前关闭，后续编开 ath11k 版本（补 BDF/固件，注意 256MB 内存 OOM）；
6. 稳定性：多次重启 + 长时间运行，观察内存与日志。

---

## 十四、固件文件在电脑上，到底怎么到路由器（概念与逐步操作）

> 学习视角：先搞清"文件要不要拷进路由器系统"，再按通道一步步做。本机 Y7000 实测环境（2026-12-13）：
> - 固件目录：`D:\DevelopWorkspace\DoubaoWork\VS010-TTL\`
> - TFTP 服务器：`...\VS010-TTL\tftp-server\tftpd64.exe`（已从 `Z:\路由器\vs010刷机方法.zip` 解压）
> - 直连网卡：`以太网`（Realtek PCIe GbE 千兆）；WLAN 走别的网段，不参与直连
> - SSH/SCP 客户端：`D:\DevelopTools\Git\usr\bin\ssh.exe`、`scp.exe`；plink：`D:\DevelopEnv\PuTTY\plink.exe`
> - 串口：CH340 COM3，1.8V 档，115200 8N1 无流控

### 14.1 先回答：要不要把文件复制进路由器系统？

**不需要提前拷进路由器的文件系统。** 固件文件平时一直放在电脑上，通过下面三种通道之一到达路由器；绝大多数情况只进路由器内存（RAM），**不进 Flash**。真正"写进路由器系统/Flash"，是最后由路由器自己执行的 `bootm` / `flash rootfs` / `sysupgrade` 命令完成的，不是提前拷文件完成的。

### 14.2 三种通道对照（哪个文件、走哪条路、文件落在哪）

| 固件文件 | 到达路由器的通道 | 文件在路由器里的位置 | 是否写 Flash |
| --- | --- | --- | --- |
| `initramfs-uImage.itb` | 电脑跑 TFTP 服务器 → 路由器 U-Boot `tftpboot` 拉进 RAM → `bootm` 启动 | 只在 RAM（内存），不落盘 | 否，纯试跑 |
| `sysupgrade.bin` | 电脑 `scp` 上传到路由器 `/tmp`（内存临时目录）→ 路由器执行 `sysupgrade` | 先到 `/tmp`（内存盘），刷完即弃 | `sysupgrade` 命令才写 NAND |
| `factory.ubi` | 电脑 TFTP → U-Boot `tftpboot` 进 RAM → `flash rootfs` 写 Flash | 只在 RAM，`flash` 命令写 NAND | `flash rootfs` 写 NAND |
| `factory.bin` | 同上 TFTP；或浏览器登原厂 Web 升级接口上传 | 同上 | 写 NAND |
| `manifest` | 不上路由器，只在电脑上核对包版本 | — | — |

### 14.3 三种通道的本质区别（学习重点）

1. **TFTP（U-Boot 阶段用，最常见）**
   - 电脑当 TFTP 服务器，固件文件放进服务器目录；
   - 路由器在 U-Boot 命令行里是 TFTP 客户端，`tftpboot 地址 文件名` 通过网线主动把文件读进自己内存；
   - 文件**不经过路由器的文件系统**，直接进 RAM。
2. **scp（路由器已跑起系统、有 SSH 时用）**
   - 路由器系统已启动、开了 dropbear/SSH；
   - 电脑用 `scp` 把文件复制到路由器 `/tmp`（tmpfs 内存盘，重启即清空）；
   - 再在路由器 shell 里跑 `sysupgrade` 把它写进 NAND。
3. **Web 上传**
   - 浏览器登录原厂 Web，在升级页面选电脑上的文件，浏览器 POST 上传；路由器自己接收并写入。

### 14.4 阶段 0：电脑侧准备

**0.1 文件就位**：4 个固件 + manifest 已在 `D:\DevelopWorkspace\DoubaoWork\VS010-TTL\`；tftpd64 已解压到 `tftp-server\` 子目录。

**0.2 接线**
- 网线一头插路由器 LAN 口（复位键旁网口），一头插电脑 `以太网`（Realtek 千兆）；
- 串口线 CH340（1.8V 档）接好，串口软件 115200 / 8 / 无校验 / 1 停止位 / 无流控，打开串口窗口。

**0.3 给直连网卡配固定 IP**（直连不经主路由，不能靠 DHCP）

图形方式：网络连接 → 右键 `以太网` → 属性 → IPv4 → 使用下面的 IP：
- IP 地址：`192.168.2.2`
- 子网掩码：`255.255.255.0`
- 默认网关、DNS 留空

命令方式（管理员 PowerShell）：

```powershell
# 先看接口编号
Get-NetAdapter -Name '以太网'
# 设静态 IP（InterfaceIndex 用上一步查到的编号）
New-NetIPAddress -InterfaceAlias '以太网' -IPAddress 192.168.2.2 -PrefixLength 24
```

**0.4 防火墙放行**：首次启动 tftpd64 若弹防火墙提示，勾选"专用网络"允许；或临时关闭 Windows Defender 防火墙的专用网络配置。TFTP 走 UDP 69 端口。

**0.5 启动 tftpd64**
- 运行 `tftp-server\tftpd64.exe`；
- `Server interfaces` 选 `192.168.2.2`；
- `Current Directory` 选固件所在目录（`D:\DevelopWorkspace\DoubaoWork\VS010-TTL\`，或把本次要传的文件单独放一个纯英文目录）；
- 确认 TFTP 服务已启动（界面状态行显示 Listening）。

### 14.5 阶段 1：initramfs 内存试跑（文件不进 Flash）

1. 串口窗口保持，给路由器上电，启动瞬间按 `Ctrl+C`（或任意键）中断 autoboot，进入 `5018#`。
2. U-Boot 命令行配网络并测试连通：

```
setenv serverip 192.168.2.2
setenv ipaddr 192.168.2.1
ping 192.168.2.2
```

`ping` 通 tftpd64 才继续；不通依次查：网线/网口、网卡 IP 是否 192.168.2.2、防火墙、tftpd64 目录与接口选择。

3. TFTP 把 initramfs 拉进内存：

```
tftpboot 0x44000000 openwrt-qualcommax-ipq50xx-unicom_vs010-initramfs-uImage.itb
```

回显 `Bytes transferred = ... (xxxx hex)` 记下十六进制长度；若加载/启动报地址错误，把两条命令里的地址一起换成 `0x4B000000` 重试。

4. 从内存启动：

```
bootm 0x44000000
```

5. 验证：串口出现 OpenWrt 启动日志；`ip a` 看 `192.168.2.1`、eth0/eth1 UP；浏览器开 `http://192.168.2.1` 看 LuCI；需要时 SSH 连 `192.168.2.1`。
6. 这一阶段**断电即还原**，NAND Flash 未做任何改动。

### 14.6 阶段 2：sysupgrade 写入 NAND（文件经 scp 到 /tmp）

1. 保持 initramfs 内存版运行（或已在 NAND 的 OpenWrt），确认能连上 `192.168.2.1`。
2. 电脑侧用 scp 把 sysupgrade.bin 上传到路由器 `/tmp`：

```powershell
scp -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa `
  "D:\DevelopWorkspace\DoubaoWork\VS010-TTL\openwrt-qualcommax-ipq50xx-unicom_vs010-squashfs-sysupgrade.bin" `
  root@192.168.2.1:/tmp/
```

> OpenWrt 首启 root 可能为空密码；dropbear 默认可能拒绝空密码 SSH。若 SSH 被拒，先在串口控制台登录、`passwd root` 设好密码，再回来 scp。
3. 路由器 shell 确认文件已到、大小和校验对得上：

```
ls -l /tmp/*.bin
md5sum /tmp/*.bin
```

4. 执行刷写：

```
sysupgrade -n /tmp/openwrt-qualcommax-ipq50xx-unicom_vs010-squashfs-sysupgrade.bin
```

`-n` 首刷不保留配置（干净安装）；想保留配置去掉 `-n`。刷完自动重启，之后即从 NAND 启动 OpenWrt。

### 14.7 阶段 3（备选）：factory 全新刷写

**3A. U-Boot TFTP 通道**

```
setenv serverip 192.168.2.2
setenv ipaddr 192.168.2.1
tftpboot 0x44000000 openwrt-qualcommax-ipq50xx-unicom_vs010-squashfs-factory.ubi
flash rootfs 0x44000000 0x<SIZE>
reset
```

`<SIZE>` 取 `tftpboot` 回显 `Bytes transferred` 的十六进制值（如 `0xde0000`）。

**3B. 原厂 Web 升级通道**：浏览器登录原厂 Web，高级 → 固件升级，选择电脑上的 `factory.bin` 上传。

### 14.8 容易踩的点

- `/tmp` 是内存盘，重启即清空，不能把固件当存在这里；
- 每次只刷一个包；initramfs 只试跑、不刷写；
- `factory.bin` 与 `factory.ubi` 同源二选一，切勿重复写入；
- 直连时电脑走 `以太网`，不要用 WLAN 那个网段；
- 若 `tftpboot` 一直 `T T T T` 超时，优先查防火墙 UDP 69、tftpd64 当前目录、网线是否插在 LAN 口。
