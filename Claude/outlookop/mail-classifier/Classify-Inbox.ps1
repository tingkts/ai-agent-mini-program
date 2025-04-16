<#
  郵件分類（由工作排程器每 5 分鐘執行；與 suspicious-mail 可疑郵件檢查是獨立模組）
  - 依 rules.json 由上到下比對，第一條符合的規則決定去向；都不符合就留在收件匣
  - 每封檢查過的信都寫 ..\紀錄\<yyyy-MM>\分類紀錄.csv（含留在收件匣的）
  - Live 模式每次搬信都寫 ..\紀錄\<yyyy-MM>\操作紀錄.csv（附復原資訊，可用 ..\Undo-MailOp.ps1 復原）
  - 等可疑郵件檢查先看過新信，才分類（避免搶先把可疑信分走）
  - 全部在本機判斷，不把信件內容送到外部服務
  測試（唯讀）：
    .\Classify-Inbox.ps1 -Backtest -StorePath 'D:\msimail\2026.pst' -Folder 'broadcast'
#>
param(
  [switch]$Backtest,
  [string]$StorePath,
  [string]$Folder,
  [int]$Max = 100000,
  [switch]$ShowDiff,
  [switch]$ShowLearn
)
$ErrorActionPreference = 'Stop'
$Here      = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root      = Split-Path -Parent $Here
$RulesPath = Join-Path $Here 'rules.json'
$StatePath = Join-Path $Here 'state.json'
$LearnPath = Join-Path $Here 'learn-cache.json'
$RunLog    = Join-Path $Here 'run.log'
$OpLogTool = Join-Path $Root 'Write-OpLog.ps1'

function Write-RunLog([string]$msg) {
  if ($Backtest) { Write-Host $msg; return }
  if ((Test-Path $RunLog) -and (Get-Item $RunLog).Length -gt 1MB) { Move-Item $RunLog "$RunLog.old" -Force }
  Add-Content -Path $RunLog -Value ("{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg) -Encoding UTF8
}
function Resolve-Rel([string]$p) { if ([IO.Path]::IsPathRooted($p)) { $p } else { [IO.Path]::GetFullPath((Join-Path $Here $p)) } }

try { $cfg = Get-Content $RulesPath -Raw -Encoding UTF8 | ConvertFrom-Json }
catch { Write-RunLog ("錯誤：rules.json 讀取失敗（格式不正確？），本次略過 — " + $_.Exception.Message); exit 1 }
$ClassifyDir = Resolve-Rel $cfg.ClassifyLogDir

# ---------------- 寄件者身分 ----------------
function Get-SenderInfo($m) {
  $raw = ([string]$m.SenderEmailAddress).ToLower()
  $smtp = $raw; $alias = ''
  if ($m.SenderEmailType -eq 'EX') {
    try { $u = $m.Sender.GetExchangeUser(); if ($u) { $smtp = ([string]$u.PrimarySmtpAddress).ToLower(); $alias = ([string]$u.Alias).ToLower() } } catch {}
    # 舊式 Exchange 地址：結尾可能是 /cn=<32 位十六進位編號>-<帳號> 或直接 /cn=<帳號>
    # 帳號本身可能含「-」（例如 appliedai-service），所以只拿掉固定格式的編號，不能切在最後一個「-」
    if (-not $alias -and $raw -match '/cn=(?:[0-9a-f]{32}-)?([^/]+)$') { $alias = $Matches[1] }
  }
  $domain = if ($smtp -match '@([^@>\s]+)$') { $Matches[1] } else { '' }
  [pscustomobject]@{ Raw = $raw; Smtp = $smtp; Alias = $alias; Domain = $domain }
}
# 寄件者在通訊錄（GAL）登記的部門；只有規則用到 SenderDepartment 時才查，依帳號快取
$script:DeptCache = @{}
function Get-SenderDepartment($m, $s) {
  $key = if ($s.Alias) { $s.Alias } else { $s.Smtp }
  if ($key -and $script:DeptCache.ContainsKey($key)) { return $script:DeptCache[$key] }
  $d = ''
  # 外部寄件者沒有公司部門，不查通訊錄（避免拖慢）
  if ($m.SenderEmailType -ne 'EX' -and $s.Domain -ne 'msi.com') { if ($key) { $script:DeptCache[$key] = '' }; return '' }
  try { $u = $m.Sender.GetExchangeUser(); if ($u) { $d = [string]$u.Department } } catch {}
  if (-not $d -and $key -and $ns) {
    try { $r = $ns.CreateRecipient($key); if ($r.Resolve()) { $u = $r.AddressEntry.GetExchangeUser(); if ($u) { $d = [string]$u.Department } } } catch {}
  }
  if ($key) { $script:DeptCache[$key] = $d }
  return $d
}

# ---------------- 規則比對 ----------------
function Test-AnyContains([string]$text, $list) {
  foreach ($w in $list) { if ($text.IndexOf([string]$w, [StringComparison]::OrdinalIgnoreCase) -ge 0) { return [string]$w } }
  return $null
}
function Test-Match($m, $s, $cond, [ref]$why) {
  $reasons = @()
  $subj = [string]$m.Subject
  $body = $null
  foreach ($p in $cond.PSObject.Properties) {
    $list = @($p.Value)
    switch ($p.Name) {
      'SubjectContains' { $hit = Test-AnyContains $subj $list; if (-not $hit) { return $false }; $reasons += "主旨含「$hit」" }
      'SubjectRegex' {
        $hit = $null
        foreach ($rx in $list) { $mm = [regex]::Match($subj, [string]$rx); if ($mm.Success) { $hit = $mm.Value; break } }
        if (-not $hit) { return $false }; $reasons += "主旨符合「$hit」"
      }
      'BodyContains' { if ($null -eq $body) { $body = [string]$m.Body }; $hit = Test-AnyContains $body $list; if (-not $hit) { return $false }; $reasons += "內文含「$hit」" }
      'BodyOrSubjectContains' {
        $hit = Test-AnyContains $subj $list
        if (-not $hit) { if ($null -eq $body) { $body = [string]$m.Body }; $hit = Test-AnyContains $body $list }
        if (-not $hit) { return $false }; $reasons += "主旨或內文含「$hit」"
      }
      'SenderIn' {
        $hit = $null
        foreach ($v in $list) { $v = ([string]$v).ToLower(); if ($v -eq $s.Smtp -or $v -eq $s.Alias -or $v -eq $s.Raw) { $hit = $v; break } }
        if (-not $hit) { return $false }; $reasons += "寄件者是 $hit"
      }
      'SenderNotIn' {
        # 2026-12-22 新增：寄件者在清單內就「不符合」（例：福委會公告內文提到社團名，不該被 R2 當社團信丟掉）
        foreach ($v in $list) { $v = ([string]$v).ToLower(); if ($v -eq $s.Smtp -or $v -eq $s.Alias -or $v -eq $s.Raw) { return $false } }
      }
      'SenderInGroup' {
        # 群組定義在 rules.json 的 Groups：{ "群組名": ["email 或帳號", ...] }
        $hit = $null
        foreach ($g in $list) {
          $members = @($cfg.Groups.([string]$g))
          foreach ($v in $members) {
            $v = ([string]$v).ToLower(); $va = ($v -split '@')[0]
            if ($v -eq $s.Smtp -or $v -eq $s.Raw -or ($s.Alias -and $va -eq $s.Alias)) { $hit = [string]$g; break }
          }
          if ($hit) { break }
        }
        if (-not $hit) { return $false }; $reasons += "寄件者在群組 $hit"
      }
      'SenderDepartment' {
        # 通訊錄部門相符，或寄件者顯示名稱就是該部門（部門公告帳號）
        $dept = Get-SenderDepartment $m $s; $name = ([string]$m.SenderName).Trim()
        $hit = $null
        foreach ($v in $list) { $v = [string]$v; if ($dept -eq $v -or $name -eq $v) { $hit = $v; break } }
        if (-not $hit) { return $false }; $reasons += "寄件者部門是 $hit"
      }
      'SenderDomain' {
        $hit = $null
        foreach ($d in $list) { $d = ([string]$d).ToLower(); if ($s.Domain -eq $d -or $s.Domain.EndsWith('.' + $d)) { $hit = $d; break } }
        if (-not $hit) { return $false }; $reasons += "寄件網域 $hit"
      }
      default { return $false }
    }
  }
  $why.Value = $reasons -join ' 且 '
  return $true
}
function Find-Rule($m, $s) {
  foreach ($r in $cfg.Rules) {
    if (-not $r.Enabled) { continue }
    foreach ($c in @($r.Match)) {
      $why = ''
      if (Test-Match $m $s $c ([ref]$why)) { return [pscustomobject]@{ Rule = $r; Why = $why } }
    }
  }
  return $null
}

# ---------------- 目的地資料夾 ----------------
function Expand-FolderPath([string]$p, [datetime]$when) {
  $p.Replace('{year}', $when.Year.ToString()).Replace('{prevyear}', ($when.Year - 1).ToString())
}
$FolderCache = @{}
function Get-FolderByPath($ns, [string]$path) {
  if ($FolderCache.ContainsKey($path)) { return $FolderCache[$path] }
  $f = $null
  if ($path -eq 'DeletedItems') { $f = $ns.GetDefaultFolder(3) }
  else {
    $parts = $path.TrimStart('\').Split('\')
    $store = $null; foreach ($st in $ns.Stores) { if ($st.DisplayName -eq $parts[0]) { $store = $st; break } }
    if ($store) {
      $f = $store.GetRootFolder()
      for ($i = 1; $i -lt $parts.Count -and $f; $i++) {
        $name = [uri]::UnescapeDataString($parts[$i]); $next = $null
        foreach ($sub in $f.Folders) { if ($sub.Name -eq $name) { $next = $sub; break } }
        $f = $next
      }
    }
  }
  $FolderCache[$path] = $f
  return $f
}

# ---------------- 學習建議（從過去的歸檔統計） ----------------
function Get-LearnStats($ns) {
  if (-not $cfg.Learn.Enabled) { return @{} }
  if (Test-Path $LearnPath) {
    $c = Get-Content $LearnPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if (((Get-Date) - [datetime]$c.BuiltAt).TotalHours -lt [double]$cfg.Learn.CacheHours) {
      $h = @{}; foreach ($p in $c.Stats.PSObject.Properties) { $h[$p.Name] = $p.Value }; return $h
    }
  }
  $now = Get-Date; $acc = @{}
  foreach ($sn in $cfg.Learn.Stores) {
    $name = Expand-FolderPath $sn $now
    $store = $null; foreach ($st in $ns.Stores) { if ($st.DisplayName -eq $name) { $store = $st; break } }
    if (-not $store) { continue }
    foreach ($f in $store.GetRootFolder().Folders) {
      if ($f.Name -in @('刪除的郵件', 'Deleted Items', '搜尋資料夾', 'Search Folders')) { continue }
      foreach ($m in $f.Items) {
        if ($m.Class -ne 43) { continue }
        $k = ([string]$m.SenderEmailAddress).ToLower(); if (-not $k) { continue }
        if (-not $acc.ContainsKey($k)) { $acc[$k] = @{} }
        $fp = $f.FolderPath -replace ('^\\\\' + [regex]::Escape($name) + '\\'), '\\{year}\'
        $acc[$k][$fp] = 1 + $acc[$k][$fp]
      }
    }
  }
  $stats = @{}
  foreach ($k in $acc.Keys) {
    $tot = 0; $best = $null; $bn = 0
    foreach ($e in $acc[$k].GetEnumerator()) { $tot += $e.Value; if ($e.Value -gt $bn) { $bn = $e.Value; $best = $e.Key } }
    $stats[$k] = [pscustomobject]@{ Folder = $best; Count = $bn; Total = $tot }
  }
  [pscustomobject]@{ BuiltAt = $now.ToString('o'); Stats = $stats } | ConvertTo-Json -Depth 4 | Set-Content $LearnPath -Encoding UTF8
  return $stats
}
function Get-Suggestion($stats, $s, [datetime]$when) {
  $x = $stats[$s.Raw]
  if (-not $x) { return '' }
  if ([int]$x.Total -lt [int]$cfg.Learn.MinMails) { return '' }
  $ratio = [double]$x.Count / [double]$x.Total
  if ($ratio -lt [double]$cfg.Learn.MinRatio) { return '' }
  return ("建議歸到 {0}（此寄件者過去 {1}/{2} 封在該資料夾）" -f (Expand-FolderPath $x.Folder $when), $x.Count, $x.Total)
}

# ================= 查看學習建議（只讀信、只寫 learn-cache.json） =================
if ($ShowLearn) {
  $Backtest = $true
  $ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
  if (Test-Path $LearnPath) { Remove-Item $LearnPath }
  $sw = [Diagnostics.Stopwatch]::StartNew(); $stats = Get-LearnStats $ns; $sw.Stop()
  Write-Host ("學習統計：{0} 個寄件者，耗時 {1:N1} 秒" -f $stats.Count, $sw.Elapsed.TotalSeconds)
  $sug = foreach ($k in $stats.Keys) { $x = $stats[$k]; if ([int]$x.Total -ge [int]$cfg.Learn.MinMails -and ([double]$x.Count / [double]$x.Total) -ge [double]$cfg.Learn.MinRatio) { [pscustomobject]@{ Sender = $k; Folder = $x.Folder; Count = $x.Count; Total = $x.Total } } }
  Write-Host ("符合建議門檻（≥{0} 封且 ≥{1:P0} 在同一資料夾）：{2} 個寄件者" -f $cfg.Learn.MinMails, [double]$cfg.Learn.MinRatio, @($sug).Count)
  $sug | Sort-Object Total -Descending | Select-Object -First 25 | ForEach-Object { Write-Host ("  {0,3}/{1,-3} {2}  ← {3}" -f $_.Count, $_.Total, $_.Folder, $(if ($_.Sender.Length -gt 70) { '…' + $_.Sender.Substring($_.Sender.Length - 60) } else { $_.Sender })) }
  return
}

# ================= 回測（唯讀） =================
if ($Backtest) {
  $ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
  $st = $ns.Stores | Where-Object { $_.FilePath -eq $StorePath }
  $fold = $st.GetRootFolder().Folders.Item($Folder)
  $n = 0; $same = 0; $other = 0; $stay = 0; $byRule = @{}; $diff = @()
  foreach ($m in $fold.Items) {
    if ($m.Class -ne 43) { continue }
    $n++; if ($n -gt $Max) { break }
    $s = Get-SenderInfo $m; $hit = Find-Rule $m $s
    if (-not $hit) { $stay++; continue }
    $dest = Expand-FolderPath $hit.Rule.Folder ([datetime]$m.ReceivedTime)
    $byRule[$hit.Rule.Id] = 1 + $byRule[$hit.Rule.Id]
    if ([uri]::UnescapeDataString($dest) -eq [uri]::UnescapeDataString($fold.FolderPath)) { $same++ }
    else { $other++; $diff += ("[{0}] {1} | {2}  → 會分到 {3}（{4}）" -f $hit.Rule.Id, $m.SenderName, $m.Subject, $dest, $hit.Why) }
  }
  Write-Host ("== {0}：共 {1} 封｜分到同一資料夾 {2}｜分到別的資料夾 {3}｜留在收件匣 {4}｜各規則命中 {5}" -f $fold.FolderPath, $n, $same, $other, $stay, (($byRule.GetEnumerator() | Sort-Object Name | ForEach-Object { "$($_.Name):$($_.Value)" }) -join ' '))
  if ($ShowDiff) { $diff | ForEach-Object { Write-Host "   $_" } }
  return
}

# ================= 排程執行 =================
$mutex = New-Object System.Threading.Mutex($false, 'Local\MailClassifier')
if (-not $mutex.WaitOne(0)) { return }
try {
  if (-not (Get-Process OUTLOOK -ErrorAction SilentlyContinue)) { return }   # Outlook 沒開就不做
  $now = Get-Date

  # 狀態
  $state = if (Test-Path $StatePath) { Get-Content $StatePath -Raw -Encoding UTF8 | ConvertFrom-Json } else { $null }
  $installedAt = if ($state -and $state.InstalledAt) { [datetime]$state.InstalledAt } else { $now }
  $seen = New-Object System.Collections.Generic.List[string]
  if ($state -and $state.Seen) { foreach ($x in $state.Seen) { $seen.Add([string]$x) } }

  # 時間範圍：下限＝安裝前 N 小時與 ScanDays 取較晚者；上限＝可疑郵件檢查最後檢查時間（避免搶先）
  $lower = $installedAt.AddHours(-[int]$cfg.FirstRunLookbackHours)
  $scanLower = $now.AddDays(-[int]$cfg.ScanDays); if ($scanLower -gt $lower) { $lower = $scanLower }
  $cutoff = $now.AddMinutes(-[int]$cfg.FallbackDelayMinutes); $cutoffWhy = "固定延遲 $($cfg.FallbackDelayMinutes) 分鐘"
  if ($cfg.WaitForSuspiciousCheck) {
    try {
      $sp = Resolve-Rel $cfg.SuspiciousStatePath
      $ss = Get-Content $sp -Raw -Encoding UTF8 | ConvertFrom-Json
      $lc = [datetime]$ss.LastCheck
      if (($now - $lc).TotalMinutes -le 15) { $cutoff = $lc; $cutoffWhy = '可疑郵件檢查已看過' }
    } catch {}
  }

  $ns = (New-Object -ComObject Outlook.Application).GetNamespace('MAPI')
  $inbox = $ns.GetDefaultFolder(6)
  $items = $inbox.Items; $items.Sort('[ReceivedTime]', $true)
  $cands = @()
  foreach ($m in $items) {
    $rt = [datetime]$m.ReceivedTime
    if ($rt -lt $lower) { break }
    if ($rt -gt $cutoff) { continue }
    if ($m.Class -ne 43) { continue }
    if ($seen.Contains($m.EntryID)) { continue }
    $cands += $m
  }

  # 分類紀錄逐月：紀錄\<yyyy-MM>\分類紀錄.csv
  $monthDir = Join-Path $ClassifyDir $now.ToString('yyyy-MM')
  if (-not (Test-Path $monthDir)) { [void](New-Item -ItemType Directory -Path $monthDir -Force) }
  $ClassifyCsv = Join-Path $monthDir '分類紀錄.csv'

  $stats = $null
  $moved = 0; $kept = 0
  foreach ($m in $cands) {
    $seen.Add($m.EntryID)
    $mSubj = [string]$m.Subject; $mSender = [string]$m.SenderName; $rt = [datetime]$m.ReceivedTime
    $mRecv = $rt.ToString('yyyy-MM-dd HH:mm:ss')
    $s = Get-SenderInfo $m
    $ruleTxt = ''; $why = ''; $action = ''; $destTxt = ''; $opId = ''; $sugg = ''
    try {
      $cats = [string]$m.Categories
      $skip = $null
      foreach ($c in $cfg.SkipCategories) { if ($cats -and ($cats -split '\s*,\s*') -contains $c) { $skip = "已有類別「$c」" } }
      # 只略過你自己標的旗標；寄件者寄信時就設的旗標（標頭有 X-Message-Flag，例如社團信的「待處理」）照常分類（2026-12-14）
      if (-not $skip -and $cfg.SkipFlagged -and $m.FlagStatus -eq 2) {
        $senderFlag = $false
        try { $senderFlag = ([string]$m.PropertyAccessor.GetProperty('http://schemas.microsoft.com/mapi/proptag/0x007D001F')) -match '(?im)^X-Message-Flag:' } catch {}
        if (-not $senderFlag) { $skip = '已標旗標' }
      }
      if ($skip) { $ruleTxt = '略過'; $why = $skip; $action = '留在收件匣'; $kept++ }
      else {
        $hit = Find-Rule $m $s
        if (-not $hit) {
          $ruleTxt = '無'; $why = '沒有符合的規則'; $action = '留在收件匣'; $kept++
          if ($null -eq $stats) { try { $stats = Get-LearnStats $ns } catch { $stats = @{}; Write-RunLog ("學習統計失敗：" + $_.Exception.Message) } }
          $sugg = Get-Suggestion $stats $s $rt
        }
        else {
          $ruleTxt = "$($hit.Rule.Id) $($hit.Rule.Name)"; $why = $hit.Why
          $destTxt = Expand-FolderPath $hit.Rule.Folder $rt
          $dest = Get-FolderByPath $ns $destTxt
          if (-not $dest) { $action = "留在收件匣（目的地 $destTxt 不存在）"; $kept++; Write-RunLog "目的地不存在：$destTxt（$mSubj）" }
          elseif ($cfg.Mode -ne 'Live') { $action = "試跑：會搬到 $($dest.FolderPath)"; $kept++ }
          else {
            $fromPath = $inbox.FolderPath
            $newItem = $m.Move($dest)
            $undo = [ordered]@{ type = 'move'; entryId = $newItem.EntryID; storeId = $newItem.Parent.StoreID; origFolderId = $inbox.EntryID; origStoreId = $inbox.StoreID } | ConvertTo-Json -Compress
            $target = "{0}（寄件者 {1}，收信 {2}）" -f $mSubj, $s.Smtp, $mRecv
            $opId = & $OpLogTool -Actor '背景程式' -Category '郵件' -Action '移動' -Target $target -From $fromPath -To $dest.FolderPath -Note "郵件分類 $ruleTxt：$why" -UndoInfo $undo
            $action = "已搬到 $($dest.FolderPath)"; $moved++
          }
        }
      }
    }
    catch { $action = '錯誤：' + $_.Exception.Message; Write-RunLog "分類失敗：$mSubj — $($_.Exception.Message)" }

    [pscustomobject][ordered]@{
      '檢查時間' = $now.ToString('yyyy-MM-dd HH:mm:ss'); '模式' = $cfg.Mode; '收信時間' = $mRecv
      '寄件者' = $mSender; '寄件地址' = $s.Smtp; '主旨' = $mSubj
      '規則' = $ruleTxt; '判斷依據' = $why; '動作' = $action; '操作ID' = $opId; '學習建議' = $sugg
    } | Export-Csv -Path $ClassifyCsv -Append -NoTypeInformation -Encoding UTF8 -WarningAction SilentlyContinue
  }

  $keep = if ($seen.Count -gt 5000) { $seen.GetRange($seen.Count - 5000, 5000) } else { $seen }
  $stateJson = [pscustomobject]@{ InstalledAt = $installedAt.ToString('o'); LastRun = $now.ToString('o'); Cutoff = $cutoff.ToString('o'); Seen = @($keep) } | ConvertTo-Json -Depth 3
  # 狀態檔可能剛好被防毒或其他程式讀取中，重試幾次
  for ($w = 1; $w -le 10; $w++) { try { [IO.File]::WriteAllText($StatePath, $stateJson, [Text.UTF8Encoding]::new($true)); break } catch { if ($w -eq 10) { throw }; Start-Sleep -Milliseconds 500 } }
  if ($cands.Count) { Write-RunLog ("檢查 {0} 封（{1}），搬移 {2}、留在收件匣 {3}（截止 {4:HH:mm:ss}，{5}）" -f $cands.Count, $cfg.Mode, $moved, $kept, $cutoff, $cutoffWhy) }
}
catch { Write-RunLog ("錯誤：" + $_.Exception.Message) }
finally { $mutex.ReleaseMutex(); $mutex.Dispose() }
