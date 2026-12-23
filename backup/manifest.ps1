$plink = 'D:\DevelopEnv\PuTTY\plink.exe'
$fp = 'SHA256:uR0WtJwsbyWZ7GAW0tL78RYYMmaXJXKr1UJX8DDMFtc'
$out = 'D:\DevelopWorkspace\DoubaoWork\VS010-TTL\backup'
$pa = @('-batch','-hostkey',$fp,'-ssh','-pw','123456','root@192.168.2.1')

$parts = @(
  @(0,'0_SBL1'),        @(1,'0_MIBIB'),
  @(2,'0_BOOTCONFIG'),  @(3,'0_BOOTCONFIG1'),
  @(4,'0_QSEE'),         @(5,'0_QSEE_1'),
  @(6,'0_DEVCFG'),       @(7,'0_DEVCFG_1'),
  @(8,'0_CDT'),          @(9,'0_CDT_1'),
  @(10,'0_APPSBLENV'),   @(11,'0_APPSBL'),
  @(12,'0_APPSBL_1'),    @(13,'0_ART'),
  @(14,'0_TRAINING'),    @(15,'rootfs_1'),
  @(16,'rootfs'),        @(17,'plugins'),
  @(18,'kernel'),        @(19,'wifi_fw'),
  @(20,'bt_fw'),         @(21,'ubi_rootfs')
)

$manifest = @()
foreach ($p in $parts) {
  $n = $p[0]; $name = $p[1]
  $file = '{0}\mtd{1:D2}_{2}.bin' -f $out, $n, $name
  $remote = (& $plink @pa "md5sum /dev/mtdblock$n")
  $remoteMd5 = ($remote -split ' ')[0].ToLower()
  $localMd5 = ((certutil -hashfile $file MD5 | Select-Object -Skip 1 -First 1)).Trim().ToLower()
  $size = (Get-Item $file).Length
  $manifest += [pscustomobject]@{
    MTD = $n; Name = $name; Backup = 'raw-mtd'
    Size = $size; RemoteMD5 = $remoteMd5; LocalMD5 = $localMd5
    OK = ($remoteMd5 -eq $localMd5); Note = ''
  }
}

# 已挂载的 UBIFS 卷：无法在线读取原始 mtdblock，按文件系统打包
$extra = @(
  @(22,'rootfs_data','mtd22_rootfs_data_overlay.tar.gz','UBIFS 挂载 /overlay；归档含 etc/lib/cfg/ini/data 上层'),
  @(23,'cu-apps','mtd23_cu-apps.tar.gz','UBIFS 挂载 /CuInform；归档 35 项')
)
foreach ($e in $extra) {
  $n=$e[0]; $name=$e[1]; $file=$e[2]; $note=$e[3]
  $full = Join-Path $out $file
  $localMd5 = ((certutil -hashfile $full MD5 | Select-Object -Skip 1 -First 1)).Trim().ToLower()
  $manifest += [pscustomobject]@{
    MTD = $n; Name = $name; Backup = 'fs-tarball'
    Size = (Get-Item $full).Length; RemoteMD5 = '-'
    LocalMD5 = $localMd5; OK = $true; Note = $note
  }
}

$manifest | Export-Csv "$out\manifest.csv" -NoTypeInformation -Encoding UTF8
$manifest | Format-Table MTD,Name,Backup,Size,OK,Note -AutoSize
$fail = $manifest | Where-Object { -not $_.OK }
if ($fail) { Write-Host "校验失败: $($fail.MTD -join ',')" } else { Write-Host '全部记录 OK' }
