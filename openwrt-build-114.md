# VS010 OpenWrt 编译环境（114 主机）搭建记录

> 编译机：`cpw@192.168.1.114`（Ubuntu 26.04，12 核 / 30G / home 181G）
> 工程根：`/home/cpw/DevelopWorkspace/openwrt-build/`
> 源码树：`/home/cpw/DevelopWorkspace/openwrt-build/openwrt`
> 补丁暂存：`/home/cpw/DevelopWorkspace/openwrt-build/patches`
> 对应本地仓库：`D:\DevelopWorkspace\GitHub\vs010-openwrt`、`D:\DevelopWorkspace\GitHub\openwrt`

## 一、已完成

- [x] 源码从 Y7000 传到 114（openwrt HEAD `4c0619be56`，main）
- [x] VS010 补丁打入源码树（原文件已备份为 `*.bak`）：
  - DTS：`openwrt/target/linux/qualcommax/dts/ipq5018-vs010.dts`
  - 设备定义：追加到 `openwrt/target/linux/qualcommax/image/ipq50xx.mk`（`define Device/unicom_vs010`）
  - uci-defaults：`openwrt/files/etc/uci-defaults/99-vs010-{ssh,system,smartdns,dnsmasq}`，已 +x
  - 网口兼容串：`openwrt/target/linux/qualcommax/ipq50xx/base-files/etc/board.d/02_network` 加入 `unicom,vs010|`（lan1 lan2 lan3 / wan 组）
- [x] feeds 源码拉取：packages 100M、luci 172M、routing 752K，包信息已收集
- [x] 修复 Windows 拷贝导致的脚本执行位丢失（按 git 索引恢复 100755）
- [x] 修正文件时间戳（拷贝携带未来时间，触发时钟错误警告）

## 二、网络与代理（关键）

- 114 直连 GitHub / git.openwrt.org 被 TLS 重置，git 协议不通。
- 代理隧道：Y7000 本地 mihomo 监听 `127.0.0.1:7890`，通过反向 SSH 隧道映射到 114 回环：
  ```
  ssh -i D:\DevelopEnv\SshKeygen\192.168.1.114\192.168.1.114_key -N -R 127.0.0.1:7890:127.0.0.1:7890 cpw@192.168.1.114
  ```
  隧道断了 feeds / 源码下载会卡住，先查这条隧道是否存活。
- 114 git 全局代理已配：`http.proxy / https.proxy = http://127.0.0.1:7890`
- feeds 源改用 GitHub 镜像（`openwrt/packages`、`openwrt/luci`、`openwrt/routing`），配置在 `openwrt/feeds.conf`

## 三、当前阻塞：系统编译依赖未安装

114 上以下包仍 MISSING（`sudo -n` 非交互被拒，需要密码）：

```
flex bison clang swig rsync quilt libssl-dev gcc-multilib g++-multilib time
```

在 114 执行（需 sudo 密码）：

```bash
sudo apt update
sudo apt install -y build-essential clang flex bison g++ gawk gcc-multilib g++-multilib \
  gettext git libncurses-dev libssl-dev python3-setuptools \
  rsync swig unzip zlib1g-dev file wget quilt time
```

> 注：114 为 Ubuntu 26.04 / Python 3.14，`python3-distutils` 已从仓库移除（无安装候选），OpenWrt 快照只需 `python3-setuptools`，不要装 distutils。

装完继续：`feeds install -a -p packages/luci/routing` → 写 `.config` → `make defconfig` → `make -j12 V=s`。

## 四、与上游 build.yml 的差异（已做的调整）

- `CONFIG_ATH11K_MEM_PROFILE_256M=y`：本快照内核里**不存在该符号**，未写入 `.config`，defconfig 会自动丢弃未知符号。
- 镜像命名按本仓库惯例用 `factory.bin`（上游 build.yml 写的是 `factory.img`，扩展名不影响 tftp 引导）。
- 未纳入 `oem_extract/`（原厂 WiFi 校准/固件备份）；ath11k 起不来时再对照放入。

## 五、后续产物位置

编译完成后固件在：
`openwrt/bin/targets/qualcommax/ipq50xx/`，找 `*vs010*` 的 `factory.bin` / `sysupgrade.bin`。
