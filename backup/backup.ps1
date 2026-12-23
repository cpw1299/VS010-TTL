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
  @(20,'bt_fw'),         @(21,'ubi_rootfs'),
  @(22,'rootfs_data'),   @(23,'cu-apps')
)

$manifest = @()
foreach ($p in $parts) {
  $n = $p[0]; $name = $p[1]
  Write-Host "== mtd$n $name =="

  $remote = (& $plink @pa "md5sum /dev/mtdblock$n")
  $remoteMd5 = ($remote -split ' ')[0].ToLower()

  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $plink
  $psi.Arguments = ($pa -join ' ') + ' "dd if=/dev/mtdblock' + $n + ' bs=128k 2>/dev/null"'
  $psi.RedirectStandardOutput = $true
  $psi.UseShellExecute = $false
  $pr = [System.Diagnostics.Process]::Start($psi)
  $ms = New-Object System.IO.MemoryStream
  $pr.StandardOutput.BaseStream.CopyTo($ms)
  $pr.WaitForExit()

  $file = '{0}\mtd{1:D2}_{2}.bin' -f $out, $n, $name
  [System.IO.File]::WriteAllBytes($file, $ms.ToArray())
  $ms.Dispose()

  $localMd5 = ((certutil -hashfile $file MD5 | Select-Object -Skip 1 -First 1)).Trim().ToLower()
  $size = (Get-Item $file).Length
  $ok = ($remoteMd5 -eq $localMd5)

  $manifest += [pscustomobject]@{
    MTD = $n; Name = $name; Size = $size
    RemoteMD5 = $remoteMd5; LocalMD5 = $localMd5; OK = $ok
  }
  Write-Host ("size={0} match={1}" -f $size, $ok)
}

$manifest | Export-Csv "$out\manifest.csv" -NoTypeInformation -Encoding UTF8
$manifest | Format-Table -AutoSize
$fail = $manifest | Where-Object { -not $_.OK }
if ($fail) { Write-Host "校验失败分区: $($fail.MTD -join ',')" } else { Write-Host '全部分区 MD5 校验通过' }
