$plink = 'D:\DevelopEnv\PuTTY\plink.exe'
$fp = 'SHA256:uR0WtJwsbyWZ7GAW0tL78RYYMmaXJXKr1UJX8DDMFtc'
$out = 'D:\DevelopWorkspace\DoubaoWork\VS010-TTL\backup'
$pa = @('-batch','-hostkey',$fp,'-ssh','-pw','123456','root@192.168.2.1')

function Pull-Tar($remoteCmd, $file) {
  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $plink
  $psi.Arguments = ($pa -join ' ') + " `"$remoteCmd`""
  $psi.RedirectStandardOutput = $true
  $psi.UseShellExecute = $false
  $pr = [System.Diagnostics.Process]::Start($psi)
  $ms = New-Object System.IO.MemoryStream
  $pr.StandardOutput.BaseStream.CopyTo($ms)
  $pr.WaitForExit()
  [System.IO.File]::WriteAllBytes($file, $ms.ToArray())
  $ms.Dispose()
  Write-Host ("{0}  {1} bytes" -f (Split-Path $file -Leaf), (Get-Item $file).Length)
}

Pull-Tar 'tar czf - -C /overlay etc lib cfg ini data' "$out\mtd22_rootfs_data_overlay.tar.gz"
Pull-Tar 'tar czf - -C / CuInform' "$out\mtd23_cu-apps.tar.gz"

Write-Host '--- 归档内容清单 ---'
& 'D:\DevelopTools\Git\usr\bin\tar.exe' tzf "$out\mtd22_rootfs_data_overlay.tar.gz" | Select-Object -First 30
Write-Host '--- CuInform 条目数 ---'
(& 'D:\DevelopTools\Git\usr\bin\tar.exe' tzf "$out\mtd23_cu-apps.tar.gz").Count
