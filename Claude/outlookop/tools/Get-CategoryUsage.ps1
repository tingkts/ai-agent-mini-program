<#
  列出 Outlook 的類別（色彩分類）清單，並統計每個類別目前被多少項目使用、最後使用日期、在哪些資料夾（唯讀）。
  掃描所有已開啟的信箱與 PST（含行事曆、工作、連絡人）；可能要幾分鐘。
  用法：pwsh -File tools\Get-CategoryUsage.ps1
#>
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
$colors = @{0='無色';1='紅';2='橘';3='桃';4='黃';5='綠';6='青';7='橄欖';8='藍';9='紫';10='酒紅';11='鋼藍灰';12='深灰';13='灰';14='黑灰';15='深灰黑';16='黑';17='深紅';18='深橘';19='深桃';20='深黃';21='深綠';22='深青';23='深橄欖';24='深藍';25='深紫'}
$def = @{}
"== 類別清單（共 $($ns.Categories.Count) 個）"
foreach ($c in $ns.Categories) { $def[$c.Name] = 1; "  {0}｜顏色={1}（代碼 {2}）｜快速鍵={3}" -f $c.Name, $colors[[int]$c.Color], [int]$c.Color, $c.ShortcutKey }
$use = @{}; $last = @{}; $where = @{}
function Scan($f, $path) {
  try { $items = $f.Items } catch { return }
  $rs = $null; try { $rs = $items.Restrict("@SQL=""urn:schemas-microsoft-com:office:office#Keywords"" IS NOT NULL") } catch {}
  if ($rs) { foreach ($it in $rs) {
    try { $cs = [string]$it.Categories; if (-not $cs) { continue }; $t = $null; try { $t = [datetime]$it.ReceivedTime } catch { try { $t = [datetime]$it.LastModificationTime } catch {} } } catch { continue }
    foreach ($c in ($cs -split '[,;]\s*')) { $c = $c.Trim(); if (-not $c) { continue }
      $use[$c] = 1 + [int]$use[$c]; if ($t -and (-not $last[$c] -or $t -gt $last[$c])) { $last[$c] = $t }
      if (-not $where[$c]) { $where[$c] = @{} }; $where[$c][$path] = 1 + [int]$where[$c][$path] }
  } }
  foreach ($sf in $f.Folders) { Scan $sf "$path\$($sf.Name)" }
}
foreach ($st in $ns.Stores) { try { Scan $st.GetRootFolder() "\\$($st.DisplayName)" } catch {} }
"`n== 使用情況（在清單＝False 表示郵件上有、但類別清單裡沒有）"
$all = @($def.Keys) + @($use.Keys) | Sort-Object -Unique
foreach ($c in $all) {
  $w = if ($where[$c]) { ($where[$c].GetEnumerator() | Sort-Object Value -Descending | Select-Object -First 3 | ForEach-Object { "$($_.Key) $($_.Value)" }) -join '、' } else { '' }
  "  {0}｜在清單={1}｜使用 {2} 項｜最後 {3}｜{4}" -f $c, [bool]$def[$c], [int]$use[$c], $(if ($last[$c]) { $last[$c].ToString('yyyy-MM-dd') } else { '-' }), $w
}
