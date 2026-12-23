import paramiko, sys, io, os

HOST, USER, PWD = "192.168.2.1", "root", "123456"
OUT = r"D:\DevelopWorkspace\DoubaoWork\VS010-TTL\_probe_raw.txt"

CMDS = [
 ("SYS", "openwrt_release", "cat /etc/openwrt_release; echo; cat /etc/openwrt_version 2>/dev/null"),
 ("SYS", "kernel", "uname -a; echo; cat /proc/version; echo; cat /proc/cmdline"),
 ("SYS", "date_uptime", "date; echo; uptime; echo; cat /proc/uptime"),
 ("SYS", "meminfo", "free -m; echo; head -30 /proc/meminfo"),
 ("SYS", "cpuinfo", "nproc; echo; grep -E 'processor|BogoMIPS|model name|Features|CPU implementer|CPU part|CPU variant|CPU revision|Hardware|Revision|Serial' /proc/cpuinfo"),
 ("SYS", "cpufreq", "cat /sys/devices/system/cpu/cpufreq/policy0/related_cpus 2>/dev/null; cat /sys/devices/system/cpu/cpufreq/policy0/scaling_available_frequencies 2>/dev/null; cat /sys/devices/system/cpu/cpufreq/policy0/cpuinfo_cur_freq 2>/dev/null; cat /sys/devices/system/cpu/cpufreq/policy0/scaling_governor 2>/dev/null"),
 ("SYS", "thermal", "for z in /sys/class/thermal/thermal_zone*; do echo \"== $z\"; cat $z/type $z/temp 2>/dev/null; done"),
 ("SYS", "board", "cat /tmp/sysinfo/board_name /tmp/sysinfo/model 2>/dev/null; echo; cat /etc/board.json"),
 ("SYS", "devicetree_root", "for f in model compatible system-id serial-number; do echo \"== $f\"; tr '\\0' ' ' < /proc/device-tree/$f 2>/dev/null; echo; done"),
 ("SYS", "ubus", "ubus call system board 2>/dev/null; echo; ubus call system info 2>&1"),
 ("SYS", "ps", "ps w"),

 ("STORAGE", "partitions", "cat /proc/partitions; echo; cat /proc/mtd"),
 ("STORAGE", "mtd_sysfs", "for d in /sys/class/mtd/mtd*; do echo \"== $d\"; cat $d/name $d/size $d/erasesize $d/type 2>/dev/null; done"),
 ("STORAGE", "df_mount", "df -h; echo; mount"),
 ("STORAGE", "nand_dmesg", "dmesg | grep -iE 'spi-nand|nand|mtd|ubi' | head -60"),

 ("NET", "ip_link_addr", "ip -br link; echo; ip -br addr; echo; ip route; echo; ip -6 route show | head -20"),
 ("NET", "macs", "for i in /sys/class/net/*; do printf '%s %s\\n' \"$(basename $i)\" \"$(cat $i/address 2>/dev/null)\"; done"),
 ("NET", "ip_detail", "ip -d link show | head -100"),
 ("NET", "bridge", "bridge link 2>&1; echo; bridge vlan 2>&1; echo; ls /sys/class/net/br-lan/brif 2>&1"),
 ("NET", "eth_dmesg", "dmesg | grep -iE 'gmac|qca8337|mdio|phy|stmmac|eth[0-9]' | head -60"),

 ("WIFI", "wifi_sysfs", "ls -l /sys/class/ieee80211 2>&1; echo; ls /sys/class/remoteproc 2>&1; echo; ls /sys/bus/platform/drivers | grep -iE 'ath|wcss|qcom|remoteproc|wifi'"),
 ("WIFI", "lsmod", "lsmod; echo; ls /etc/modules.d/; echo; cat /etc/modules.d/* 2>/dev/null"),
 ("WIFI", "firmware_list", "ls /lib/firmware | head -60; echo; ls -l /lib/firmware/ath11k 2>&1"),
 ("WIFI", "firmware_find", "find /lib/firmware -iname '*qcn*' -o -iname '*ipq5018*' -o -iname '*bdwlan*' -o -iname '*ath11k*' 2>/dev/null | head -60"),
 ("WIFI", "wifi_dmesg", "dmesg | grep -iE 'ath11k|wcss|q6|remoteproc|bdf|calib|eeprom|firmware|wlan|pd[0-9]' | head -80"),
 ("WIFI", "dt_wifi_nodes", "for n in $(find /proc/device-tree -maxdepth 4 -type d \\( -name 'wifi*' -o -name '*wcss*' -o -name '*q6*' -o -name '*wifi*' \\) 2>/dev/null); do echo \"== $n\"; for p in $n/*; do printf '  %s = ' \"$(basename $p)\"; tr '\\0' ' ' < $p 2>/dev/null | head -c 120; echo; done; done"),
 ("WIFI", "uci_wireless", "uci show wireless 2>&1; echo; cat /etc/config/wireless 2>&1"),
 ("WIFI", "uci_network", "uci show network"),

 ("CONFIG", "uci_system", "uci show system"),
 ("CONFIG", "uci_dhcp", "uci show dhcp | head -50"),
 ("CONFIG", "uci_firewall", "uci show firewall | head -80"),
 ("CONFIG", "etc_config", "ls -l /etc/config; echo; ls -l /etc/uci-defaults 2>&1; echo; cat /etc/sysupgrade.conf 2>&1"),
 ("CONFIG", "pkgs", "which opkg apk; echo; (opkg list-installed 2>/dev/null || apk info 2>/dev/null) | head -120"),

 ("MISC", "interrupts", "cat /proc/interrupts"),
 ("MISC", "iomem", "cat /proc/iomem | head -40"),
 ("MISC", "gpio", "cat /sys/kernel/debug/gpio 2>&1 | head -50"),
 ("MISC", "leds", "for l in /sys/class/leds/*; do echo \"== $(basename $l)\"; cat $l/trigger 2>/dev/null | head -c 200; echo; done"),
 ("MISC", "buses", "lsusb 2>&1 | head -20; echo; ls /sys/bus/usb/devices 2>&1; echo; ls /sys/bus/pci/devices 2>&1; echo; ls /sys/class/bluetooth 2>&1"),
 ("MISC", "bootargs", "tr '\\0' ' ' < /proc/device-tree/chosen/bootargs 2>/dev/null; echo; tr '\\0' ' ' < /proc/device-tree/chosen/stdout-path 2>/dev/null; echo"),
 ("MISC", "dmesg_full", "dmesg"),
 ("MISC", "logread", "logread | tail -n 120"),
]

def main():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, 22, USER, PWD, look_for_keys=False, allow_agent=False,
              timeout=15, banner_timeout=30, auth_timeout=30)
    buf = io.StringIO()
    for sec, title, cmd in CMDS:
        buf.write("\n" + "=" * 78 + f"\n[{sec}] {title}\n$ {cmd}\n" + "-" * 78 + "\n")
        try:
            stdin, stdout, stderr = c.exec_command(cmd, timeout=40)
            out = stdout.read().decode("utf-8", "replace")
            err = stderr.read().decode("utf-8", "replace")
            buf.write(out)
            if err.strip():
                buf.write("\n[stderr] " + err)
        except Exception as e:
            buf.write(f"\n[ERROR] {type(e).__name__}: {e}\n")
        print("done:", sec, title, flush=True)
    c.close()
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(buf.getvalue())
    print("written:", OUT, os.path.getsize(OUT), "bytes")

if __name__ == "__main__":
    main()
