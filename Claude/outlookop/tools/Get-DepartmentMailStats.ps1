<#
  統計某個部門（公司通訊錄 GAL 的部門，或寄件者顯示名稱就是該部門）寄來的信，過去被放在哪些資料夾（唯讀）。
  用來判斷「這個部門的信能不能一律歸到某資料夾」：列出不在預期資料夾的信。
  用法：pwsh -File tools\Get-DepartmentMailStats.ps1 -Department '行銷處' [-ExpectFolder 'broadcast'] [-StoreMatch '^(2026|2025)$|@msi\.com$']
#>
param(
  [Parameter(Mandatory)][string]$Department,
  [string]$ExpectFolder = 'broadcast',
  [string]$StoreMatch = '^(2026|2025)$|@msi\.com$'
)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
$cache = @{}
function Get-Dept($m) {
  $k = "$($m.SenderEmailAddress)"
  if ($cache.ContainsKey($k)) { return $cache[$k] }
  $d = ''; try { $u = $m.Sender.GetExchangeUser(); if ($u) { $d = [string]$u.Department } } catch {}
  $cache[$k] = $d; $d
}
$res = @{}; $others = New-Object System.Collections.Generic.List[string]
function Scan($f, $path) {
  if ($f.DefaultItemType -eq 0) {
    foreach ($m in $f.Items) {
      try { if ($m.Class -ne 43) { continue }; $n = ([string]$m.SenderName).Trim() } catch { continue }
      if ((Get-Dept $m) -eq $Department -or $n -eq $Department) {
        $res[$path] = 1 + [int]$res[$path]
        if ($f.Name -ne $ExpectFolder) { $others.Add(("  {0}｜{1:yyyy-MM-dd}｜{2}｜{3}" -f $path, $m.ReceivedTime, $n, $m.Subject)) }
      }
    }
  }
  foreach ($sf in $f.Folders) { Scan $sf "$path\$($sf.Name)" }
}
foreach ($st in $ns.Stores) {
  if ($st.DisplayName -notmatch $StoreMatch) { continue }
  foreach ($f in $st.GetRootFolder().Folders) { Scan $f "\\$($st.DisplayName)\$($f.Name)" }
}
"$Department 來信分布："; $res.GetEnumerator() | Sort-Object Value -Descending | ForEach-Object { "  $($_.Value)｜$($_.Key)" }
"`n不在「$ExpectFolder」的（$($others.Count) 封）："; $others
