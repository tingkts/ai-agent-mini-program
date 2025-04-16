<#
  可疑郵件檢查（由工作排程器每 5 分鐘執行）
  - 只檢查「收件匣」上次檢查之後的新信
  - Mode=DryRun：只寫紀錄，不搬信；Mode=Live：搬到 Destination 並標記類別
  - 判斷全在本機進行，不把信件內容送到任何外部服務
  測試用法（唯讀，不寫紀錄、不搬信）：
    .\Check-SuspiciousMail.ps1 -TestStorePath 'D:\msimail\2026.pst' -TestFolder 'broadcast'
    .\Check-SuspiciousMail.ps1 -TestDefaultFolder 23     # 23 = 垃圾郵件
#>
param(
  [string]$TestStorePath,
  [string]$TestFolder,
  [int]$TestDefaultFolder = 0,
  [int]$TestMax = 100000,
  [switch]$ShowAll,
  [switch]$SelfTest,
  [switch]$AssumeFirstTime   # 測試用：把所有外部寄件者都當成「第一次出現」（最嚴格的情況）
)
$ErrorActionPreference = 'Stop'
$Here      = Split-Path -Parent $MyInvocation.MyCommand.Path
$CfgPath   = Join-Path $Here 'config.json'
$StatePath = Join-Path $Here 'state.json'
$RunLog    = Join-Path $Here 'run.log'
$IsTest    = [bool]($TestStorePath -or $TestDefaultFolder)

function Write-RunLog([string]$msg) {
  if ($IsTest) { Write-Host $msg; return }
  if ((Test-Path $RunLog) -and (Get-Item $RunLog).Length -gt 1MB) { Move-Item $RunLog "$RunLog.old" -Force }
  Add-Content -Path $RunLog -Value ("{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg) -Encoding UTF8
}

try { $cfg = Get-Content $CfgPath -Raw -Encoding UTF8 | ConvertFrom-Json }
catch { Write-RunLog ("錯誤：config.json 讀取失敗（格式不正確？），本次略過 — " + $_.Exception.Message); exit 1 }
# 對郵件／資料夾的任何實際改動都寫入工作目錄的 紀錄\<yyyy-MM>\操作紀錄.csv
$OpLogTool = Join-Path (Split-Path -Parent $Here) 'Write-OpLog.ps1'
function Write-OpLog($cat, $act, $target, $from, $to, $note, $undo = '') {
  try { [void](& $OpLogTool -Actor '背景程式' -Category $cat -Action $act -Target $target -From $from -To $to -Note $note -UndoInfo $undo) }
  catch { Write-RunLog ("寫操作紀錄失敗：" + $_.Exception.Message) }
}
$Threshold = [int]$cfg.Threshold

function Test-DomainIn([string]$domain, $list) {
  foreach ($d in $list) { if ($domain -eq $d -or $domain.EndsWith('.' + $d)) { return $true } }
  return $false
}
function Get-BaseDomain([string]$host_) {
  $p = $host_.ToLower().TrimEnd('.').Split('.')
  if ($p.Count -ge 3 -and $p[-2] -match '^(com|net|org|gov|edu|co|ac)$' -and $p[-1].Length -eq 2) { return ($p[-3..-1] -join '.') }
  if ($p.Count -ge 2) { return ($p[-2..-1] -join '.') }
  return $host_
}
function Test-Keyword([string]$text, [string]$kw) {
  if ($kw -match '^[\x00-\x7F]+$') {
    return $text -match ('(?<![a-z0-9])' + [regex]::Escape($kw.Trim()) + '(?![a-z0-9])')
  }
  return $text.Contains($kw)
}

function Get-SenderSmtp($m) {
  if ($m.SenderEmailType -eq 'EX') {
    try { $u = $m.Sender.GetExchangeUser(); if ($u -and $u.PrimarySmtpAddress) { return $u.PrimarySmtpAddress.ToLower() } } catch {}
    return ''
  }
  return ([string]$m.SenderEmailAddress).ToLower()
}

# ---------- 已知寄件者網域：你過去歸檔過、或寄過信去的外部網域（判斷「第一次出現」用） ----------
$KnownPath = Join-Path $Here 'known-senders.json'
$script:KnownDomains = $null
function Get-KnownDomains($ns) {
  if (Test-Path $KnownPath) {
    try {
      $c = Get-Content $KnownPath -Raw -Encoding UTF8 | ConvertFrom-Json
      if (((Get-Date) - [datetime]$c.BuiltAt).TotalHours -lt [double]$cfg.KnownSenderCacheHours) {
        $hs = New-Object 'System.Collections.Generic.HashSet[string]'; foreach ($d in $c.Domains) { [void]$hs.Add([string]$d) }; return $hs
      }
    } catch {}
  }
  $hs = New-Object 'System.Collections.Generic.HashSet[string]'
  # 不算進「已知」的資料夾：收件匣（新信本身在這）、可疑郵件待審、刪除的郵件、垃圾郵件
  $skipIds = @{}
  foreach ($id in 6, 3, 23) { try { $skipIds[$ns.GetDefaultFolder($id).EntryID] = 1 } catch {} }
  function Add-FromFolder($f, $depth) {
    if ($skipIds.ContainsKey($f.EntryID) -or $f.Name -eq $cfg.Destination -or $depth -gt 4) { return }
    try {
      $n = 0
      foreach ($m in $f.Items) {
        $n++; if ($n -gt 5000) { break }
        if ($m.Class -ne 43) { continue }
        if ($m.SenderEmailType -eq 'SMTP') { $a = ([string]$m.SenderEmailAddress).ToLower(); if ($a -match '@([^@>\s]+)$') { [void]$hs.Add((Get-BaseDomain $Matches[1])) } }
      }
    } catch {}
    foreach ($sub in $f.Folders) { Add-FromFolder $sub ($depth + 1) }
  }
  foreach ($st in $ns.Stores) { try { Add-FromFolder $st.GetRootFolder() 0 } catch {} }
  # 你寄過信去的網域（寄件備份最近 N 封）
  try {
    $sent = $ns.GetDefaultFolder(5).Items; $sent.Sort('[SentOn]', $true); $n = 0
    foreach ($m in $sent) {
      $n++; if ($n -gt [int]$cfg.KnownSenderSentScan) { break }
      foreach ($r in $m.Recipients) { $a = ([string]$r.Address).ToLower(); if ($a -match '@([^@>\s]+)$') { [void]$hs.Add((Get-BaseDomain $Matches[1])) } }
    }
  } catch {}
  [pscustomobject]@{ BuiltAt = (Get-Date).ToString('o'); Domains = @($hs) } | ConvertTo-Json -Depth 3 | Set-Content $KnownPath -Encoding UTF8
  return $hs
}

function Get-Suspicion($m) {
  $score = 0; $why = New-Object System.Collections.Generic.List[string]
  $isEX   = ($m.SenderEmailType -eq 'EX')
  $smtp   = Get-SenderSmtp $m
  $domain = if ($smtp -match '@([^@>\s]+)$') { $Matches[1].ToLower() } else { '' }
  $name   = ([string]$m.SenderName).ToLower()

  # --- 郵件標頭：驗證結果、垃圾分數、回信地址 ---
  $hdr = ''
  try { $hdr = [string]$m.PropertyAccessor.GetProperty('http://schemas.microsoft.com/mapi/proptag/0x007D001F') } catch {}
  $hdr = [regex]::Replace($hdr, '\r?\n[ \t]+', ' ')
  # 公司 Trend Micro 閘道會改寫信件，第一關 DKIM 常顯示 fail；以 DMARC 為準，任一關 DKIM pass 就不算失敗
  $authFail = $false
  $dmarcPass = $hdr -match '(?im)dmarc=pass'
  if ($hdr -match '(?im)dmarc=fail')                                   { $score += 5; $why.Add('DMARC 驗證失敗'); $authFail = $true }
  elseif (-not $dmarcPass) {
    if ($hdr -match '(?im)(spf=fail|^Received-SPF:\s*fail)')           { $score += 3; $why.Add('SPF 驗證失敗');   $authFail = $true }
    elseif ($hdr -match '(?im)(spf=softfail|^Received-SPF:\s*softfail)') { $score += 1; $why.Add('SPF softfail') }
    if ($hdr -match '(?im)dkim=fail' -and $hdr -notmatch '(?im)dkim=pass') { $score += 2; $why.Add('DKIM 驗證失敗'); $authFail = $true }
  }
  if ($hdr -match '(?im)^X-TM-AS-Result:\s*Yes')                       { $score += 5; $why.Add('公司 Trend Micro 判定為垃圾信') }
  if ($hdr -match '(?im)^X-MS-Exchange-Organization-SCL:\s*(-?\d+)' -and [int]$Matches[1] -ge 5) { $score += 5; $why.Add("公司垃圾分數 SCL=$($Matches[1])") }

  $isInternal = $isEX -or ($domain -and (Test-DomainIn $domain $cfg.InternalDomains))
  $isTrusted  = $domain -and (Test-DomainIn $domain $cfg.TrustedDomains)
  $whitelisted = ($isEX -or (($isInternal -or $isTrusted) -and -not $authFail))

  # --- 附件（白名單也檢查）---
  $flags = @{}
  try {
    foreach ($a in $m.Attachments) {
      $fn = ([string]$a.FileName).ToLower()
      if (-not $fn) { continue }
      $ext = [IO.Path]::GetExtension($fn)
      if ($cfg.DangerousExt -contains $ext) { $flags['dang'] = $fn }
      elseif ($cfg.HtmlExt  -contains $ext) { $flags['html'] = $fn }
      elseif ($cfg.MacroExt -contains $ext) { $flags['macro'] = $fn }
      elseif ($cfg.ArchiveExt -contains $ext) { $flags['arch'] = $fn }
    }
  } catch {}
  if ($flags['dang'])  { $score += 6; $why.Add("危險附件 $($flags['dang'])") }
  if (-not $whitelisted) {
    if ($flags['html'])  { $score += 5; $why.Add("網頁型附件 $($flags['html'])") }
    if ($flags['macro']) { $score += 5; $why.Add("含巨集的 Office 附件 $($flags['macro'])") }
    if ($flags['arch'])  { $score += 2; $why.Add("壓縮檔附件 $($flags['arch'])") }
  }

  if ($whitelisted) { return [pscustomobject]@{ Score = $score; Reasons = ($why -join '；'); Smtp = $smtp; Whitelisted = $true } }

  # --- 寄件者：仿冒網域、冒充名稱、免費信箱、回信地址 ---
  if ($domain) {
    $norm = $domain.Replace('rn', 'm').Replace('vv', 'w').Replace('0', 'o').Replace('1', 'i')
    $brands = @{ 'msi' = @('msi.com', 'msi.com.tw'); 'microsoft' = @('microsoft.com'); 'office365' = @('office365.com', 'microsoft.com'); 'outlook' = @('outlook.com', 'microsoft.com') }
    foreach ($b in $brands.Keys) {
      if ($norm -match ('(^|[-.])' + $b + '([-.]|\d|$)') -and -not (Test-DomainIn $domain $brands[$b])) { $score += 5; $why.Add("疑似仿冒 $b 的網域 $domain"); break }
    }
    if (Test-DomainIn $domain $cfg.FreeMailDomains) { $score += 2; $why.Add("免費信箱 $domain") }
  }
  foreach ($kw in $cfg.ImpersonationNames) {
    if (Test-Keyword $name $kw) { $score += 4; $why.Add("外部寄件者名稱像公司或系統（$($m.SenderName)）"); break }
  }
  if ($hdr -match '(?im)^Reply-To:.*?@([A-Za-z0-9.-]+)') {
    $rd = $Matches[1].ToLower()
    if ($domain -and (Get-BaseDomain $rd) -ne (Get-BaseDomain $domain)) { $score += 2; $why.Add("回信地址網域不同（$rd）") }
  }

  # --- 連結 ---
  $html = ''
  try { $html = [string]$m.HTMLBody } catch {}
  $linkHosts = New-Object System.Collections.Generic.List[string]
  if ($html) {
    $lf = @{}
    foreach ($mm in [regex]::Matches($html, '(?is)<a\s[^>]*?href\s*=\s*["'']([^"'']+)["''][^>]*>(.*?)</a>')) {
      $href = $mm.Groups[1].Value.Trim(); $text = [regex]::Replace($mm.Groups[2].Value, '<[^>]+>', '').Trim().ToLower()
      if ($href -notmatch '^(?i)https?://') { continue }
      try { $h = ([uri]$href).Host.ToLower() } catch { continue }
      if (Test-DomainIn $h $cfg.LinkRewriterHosts) { continue }
      $linkHosts.Add($h)
      if ($h -match '^\d{1,3}(\.\d{1,3}){3}$') { $lf['ip'] = $h }
      if (Test-DomainIn $h $cfg.Shorteners) { $lf['short'] = $h }
      if ($text -match '^(?:https?://|www\.)((?:[a-z0-9-]+\.)+[a-z]{2,})') {
        $td = $Matches[1]
        if ((Get-BaseDomain $td) -ne (Get-BaseDomain $h)) { $lf['mis'] = "$td → $h" }
      }
    }
    if ($lf['ip'])    { $score += 3; $why.Add("連結直接用 IP（$($lf['ip'])）") }
    if ($lf['short']) { $score += 2; $why.Add("縮網址（$($lf['short'])）") }
    if ($lf['mis'])   { $score += 3; $why.Add("連結顯示網址與實際不符（$($lf['mis'])）") }
  }

  # --- 內容關鍵字 ---
  $body = ''
  try { $body = [string]$m.Body } catch {}
  if ($body.Length -gt 6000) { $body = $body.Substring(0, 6000) }
  $text = (([string]$m.Subject) + "`n" + $body).ToLower()
  foreach ($kw in $cfg.PhishKeywords) { if (Test-Keyword $text $kw) { $score += 3; $why.Add("釣魚常見字眼「$kw」"); break } }
  foreach ($kw in $cfg.SpamKeywords)  { if (Test-Keyword $text $kw) { $score += 3; $why.Add("垃圾信常見字眼「$kw」"); break } }

  # --- 陌生求職信（2026-12-14 新增：gmail 寄來的求職信只得 4 分而漏掉） ---
  $job = $null
  foreach ($pat in $cfg.JobApplyPatterns) { $mm = [regex]::Match($text, $pat); if ($mm.Success) { $job = "「$($mm.Value.Trim())」"; break } }
  if (-not $job -and $cfg.JobAttachmentPattern) {
    try { foreach ($a in $m.Attachments) { $fn = ([string]$a.FileName).ToLower(); if ($fn -and $fn -match $cfg.JobAttachmentPattern) { $job = "附件 $fn"; break } } } catch {}
  }
  if ($job) { $score += 3; $why.Add("陌生求職信（$job）") }

  # --- 收件者和副本都沒有公司內的人（密件副本群發；2026-12-14 新增） ---
  $rcpt = $null; try { $rcpt = $m.Recipients } catch {}
  if ($rcpt -and $rcpt.Count -gt 0) {
    $hasInternal = $false; $firstOut = ''
    foreach ($r in $rcpt) {
      $ra = ([string]$r.Address).ToLower(); $rt = ''
      try { $rt = [string]$r.AddressEntry.Type } catch {}
      if ($rt -eq 'EX' -or $ra.StartsWith('/o=') -or ($ra -match '@([^@>\s]+)$' -and (Test-DomainIn $Matches[1] $cfg.InternalDomains))) { $hasInternal = $true; break }
      if (-not $firstOut) { $firstOut = $ra }
    }
    if (-not $hasInternal) { $score += 2; $why.Add("收件者和副本都沒有公司內的人（寄給 $firstOut，你是密件副本）") }
  } elseif (-not $isInternal) {
    # 2026-12-21 新增：收件者、副本都空白（全部用密件副本群發）也算，起因 gmail 人力仲介信收件者是空的而沒加到分
    $score += 2; $why.Add('沒有收件者也沒有副本（全部用密件副本群發）')
  }

  # --- 來路不明的大量行銷信（2026-12-09 新增：驗證都合法、但從沒往來的廣告信） ---
  $baseSender = if ($domain) { Get-BaseDomain $domain } else { '' }
  # 1. 第一次出現的外部寄件者網域
  if ($baseSender) {
    if ($AssumeFirstTime) { $score += 2; $why.Add("第一次出現的寄件者網域 $baseSender（測試：假設）") }
    elseif ($null -ne $script:KnownDomains -and -not $script:KnownDomains.Contains($baseSender)) { $score += 2; $why.Add("第一次出現的寄件者網域 $baseSender") }
  }
  # 2. 大量寄送／行銷平台特徵
  $bulk = $null
  if ($hdr -match '(?im)^(List-Unsubscribe|List-Id)\s*:') { $bulk = $Matches[1] }
  elseif ($hdr -match '(?im)^Precedence:\s*(bulk|list)') { $bulk = "Precedence: $($Matches[1])" }
  if ($hdr -match '(?im)^X-Mailer:\s*(.+)$') { $xm = $Matches[1]; foreach ($b in $cfg.BulkMailers) { if ($xm -match [regex]::Escape($b)) { $bulk = "X-Mailer: $b"; break } } }
  if ($bulk) { $score += 2; $why.Add("大量寄送／行銷平台特徵（$bulk）") }
  # 3. 內文有大量隱藏填充字元
  $rawBody = ''; try { $rawBody = [string]$m.Body } catch {}
  if ($rawBody.Length -gt 20000) { $rawBody = $rawBody.Substring(0, 20000) }
  $hidden = [regex]::Matches($rawBody, '[͏​-‍⁠﻿­᠎ ]').Count
  if ($hidden -ge [int]$cfg.HiddenCharThreshold) { $score += 3; $why.Add("內文有 $hidden 個隱藏填充字元") }
  # 4. 所有連結都不指向寄件者網域
  if ($baseSender -and $linkHosts.Count -ge 3) {
    $own = $false; foreach ($lh in $linkHosts) { if ((Get-BaseDomain $lh) -eq $baseSender) { $own = $true; break } }
    if (-not $own) { $score += 2; $why.Add("$($linkHosts.Count) 個連結都不指向寄件者網域（如 $($linkHosts[0])）") }
  }
  # 5. 連結主機帶有不相干的知名品牌
  $brandHit = $null
  foreach ($lh in $linkHosts) {
    $tokens = $lh.Split('.-'.ToCharArray())
    foreach ($p in $cfg.LinkBrands.PSObject.Properties) {
      if ($tokens -contains $p.Name -and -not (Test-DomainIn $lh @($p.Value)) -and -not $baseSender.Contains($p.Name)) { $brandHit = "$lh 帶有「$($p.Name)」"; break }
    }
    if ($brandHit) { break }
  }
  if ($brandHit) { $score += 3; $why.Add("連結主機帶有不相干的品牌（$brandHit）") }
  # 6. 廣告字眼
  foreach ($kw in $cfg.AdKeywords) { if (Test-Keyword $text $kw) { $score += 2; $why.Add("廣告字眼「$kw」"); break } }

  return [pscustomobject]@{ Score = $score; Reasons = ($why -join '；'); Smtp = $smtp; Whitelisted = $false }
}

# ================= 自我測試（模擬信件，只在記憶體） =================
if ($SelfTest) {
  function New-Mock($name, $addr, $subj, $body, $hdr, $html = '', $atts = @(), $type = 'SMTP', $to = @('tingsung@msi.com')) {
    $pa = [pscustomobject]@{ H = $hdr }; $pa | Add-Member ScriptMethod GetProperty { param($x) $this.H }
    [pscustomobject]@{ SenderName = $name; SenderEmailAddress = $addr; SenderEmailType = $type; Subject = $subj; Body = $body
      HTMLBody = $html; PropertyAccessor = $pa; Attachments = @($atts | ForEach-Object { [pscustomobject]@{ FileName = $_ } })
      Recipients = @($to | ForEach-Object { [pscustomobject]@{ Address = $_; AddressEntry = [pscustomobject]@{ Type = 'SMTP' } } }) }
  }
  $okHdr = "Received-SPF: pass`r`nAuthentication-Results: OpenDMARC; dmarc=pass header.from=x`r`nX-MS-Exchange-Organization-SCL: 0"
  # 模擬：已知網域只有 nxp.com（其他外部網域都算第一次出現）
  $script:KnownDomains = New-Object 'System.Collections.Generic.HashSet[string]'; [void]$script:KnownDomains.Add('nxp.com')
  $pad = ([string][char]0x034F + [char]0x200C + ' ') * 60
  $mcHdr = "$okHdr`r`nX-Mailer: Mailchimp Mailer - **CIDcc3f**`r`nList-Unsubscribe: <https://facebook.us18.list-manage.com/unsubscribe?u=1>"
  $mcHtml = '<a href="https://us.list-manage.com/track/click?u=1">Book for Test Drive</a><a href="https://mailchi.mp/abc">View email in browser</a><a href="https://facebook.us18.list-manage.com/profile?u=1">update your preferences</a><a href="https://facebook.us18.list-manage.com/unsubscribe?u=1">unsubscribe</a>'
  $nlHtml = '<a href="https://click.nxp.com/a">Read more</a><a href="https://www.nxp.com/b">Docs</a><a href="https://www.facebook.com/nxp">Facebook</a>'
  $cases = @(
    @{ Expect = $true;  M = (New-Mock 'Hong Seh Motors' 'Marketing@hongseh.sg' 'Last 3 Months! Enjoy $15,000 CVES Rebate on SRM T3EV!' "Don't miss your chance to save `$15,000! Secure your SRM T3EV before the CVES incentive ends.`n$pad" $mcHdr $mcHtml) },
    @{ Expect = $false; M = (New-Mock 'NXP Semiconductors' 'news@nxp.com' 'i.MX 95 launch webinar' 'Join our webinar about i.MX 95.' "$okHdr`r`nList-Unsubscribe: <https://nxp.com/unsub>" $nlHtml) },
    @{ Expect = $false; M = (New-Mock 'Jason Lee' 'jason.lee@newvendor-tech.com' 'Quotation for LCD module' 'Hi, please find our quotation for the 10.1 inch LCD module.' $okHdr '' @('quotation.pdf')) },
    @{ Expect = $true;  M = (New-Mock 'Su Myat Htun' 'smhtun22@gmail.com' 'Application the Job for Accountant' "Dear Hiring Manager,`nI am writing to express my interest in the Accounts and Admin position..." "Received-SPF: pass`r`nAuthentication-Results: OpenDMARC; dmarc=pass (p=none dis=none) header.from=gmail.com`r`nX-MS-Exchange-Organization-SCL: 0") },
    @{ Expect = $true;  M = (New-Mock 'MSI IT Support' 'it-support@rnsi-com.net' '您的信箱容量已滿，請立即驗證您的帳號' '請點擊下方連結更新密碼，否則帳號將停用' "Authentication-Results: OpenDMARC; dmarc=fail header.from=rnsi-com.net" '<a href="http://45.12.8.9/login">https://mail.msi.com/owa</a>') },
    @{ Expect = $true;  M = (New-Mock 'DHL Express' 'notice@dhl-delivery-track.top' 'Shipment on hold' 'See attached invoice' $okHdr '' @('Invoice_2026.pdf.exe')) },
    @{ Expect = $true;  M = (New-Mock 'Accounts' 'ap@supplier-xyz.com' 'Payment overdue - urgent payment required' 'Please process the wire transfer today.' "$okHdr`r`nReply-To: ceo@gmail.com" '' @('remittance.html')) },
    @{ Expect = $false; M = (New-Mock 'Anthropic' 'no-reply-abc@mail.anthropic.com' 'Your secure link to Claude is here' 'Click to sign in' $okHdr '<a href="https://claude.ai/magic">Sign in</a>') },
    @{ Expect = $false; M = (New-Mock 'GitHub' 'notifications@github.com' '[ms5586] PR merged' 'merged' $okHdr) },
    @{ Expect = $false; M = (New-Mock 'Vendor PM' 'pm@nxp.com' 'Re: i.MX8 BSP release' 'Please find the release notes attached.' $okHdr '' @('release_notes.pdf')) },
    @{ Expect = $true;  M = (New-Mock 'Aung Khin Sint' 'aks.21180@gmail.com' 'RE: Applying for Electrical Project Engineer / M&E Engineer' "Dear Sir/Madam,`nI'm very interested in working at your company..." "Received-SPF: pass`r`nAuthentication-Results: OpenDMARC; dmarc=pass (p=none dis=none) header.from=gmail.com`r`nX-MS-Exchange-Organization-SCL: 0" '' @('Resume - Aung Khin Sint.pdf') 'SMTP' @('candidel@singnet.com.sg')) },
    @{ Expect = $true;  M = (New-Mock 'hnin Aung' 'hninaung626@gmail.com' 'Application for the Service Technician position Hnin Aung' "Dear Hiring Manager,`nThank you for taking the time to review my application." "Received-SPF: pass`r`nAuthentication-Results: OpenDMARC; dmarc=pass (p=none dis=none) header.from=gmail.com`r`nX-MS-Exchange-Organization-SCL: 0" '' @('Mr. Hnin Aung ServiceTechnician Resume.pdf')) },
    @{ Expect = $false; M = (New-Mock 'Vendor FAE' 'fae@nxp.com' 'Re: applying for the Android 15 patch' 'We are applying for the patch approval internally.' $okHdr '' @('patch_notes.pdf')) },
    @{ Expect = $true;  M = (New-Mock 'Kitty' 'kitty878521@gmail.com' 'Candidate Recommendation' "Dear Sir/Madam,`nThis is Kitty from the recruitment agency.`nWe are able to provide foreign workers from many countries.`nBelow is a small section of the worker's resume for your reference." "Received-SPF: pass`r`nAuthentication-Results: OpenDMARC; dmarc=pass (p=none dis=none) header.from=gmail.com`r`nX-MS-Exchange-Organization-SCL: 0" '' @('ATT00001.png', 'Lau Mai Hua SPM Administrative.pdf', 'Degree IT.pdf') 'SMTP' @()) },
    @{ Expect = $false; M = (New-Mock 'Vendor HR' 'hr@nxp.com' 'Re: resume the build after holiday' 'Please resume the build; the manpower plan for Q1 is attached.' $okHdr '' @('q1_plan.xlsx')) }
  )
  $pass = 0
  foreach ($c in $cases) {
    $r = Get-Suspicion $c.M; $got = ($r.Score -ge $Threshold); $ok = ($got -eq $c.Expect); if ($ok) { $pass++ }
    Write-Host ("{0} [{1,2}] 預期{2} | {3} <{4}> | {5}`n        {6}" -f ($(if ($ok) { 'OK  ' } else { 'FAIL' })), $r.Score, ($(if ($c.Expect) { '可疑' } else { '正常' })), $c.M.SenderName, $c.M.SenderEmailAddress, $c.M.Subject, $r.Reasons)
  }
  Write-Host "== 自我測試：$pass / $($cases.Count) 通過"
  return
}

# ================= 測試模式（唯讀） =================
if ($IsTest) {
  $ol = New-Object -ComObject Outlook.Application; $ns = $ol.GetNamespace('MAPI')
  if ($TestDefaultFolder) { $folder = $ns.GetDefaultFolder($TestDefaultFolder) }
  else { $st = $ns.Stores | Where-Object { $_.FilePath -eq $TestStorePath }; $folder = $st.GetRootFolder().Folders.Item($TestFolder) }
  if (-not $AssumeFirstTime) { $script:KnownDomains = Get-KnownDomains $ns }
  $n = 0; $hit = 0; $dist = @{}
  foreach ($m in $folder.Items) {
    if ($m.Class -ne 43) { continue }
    $n++; if ($n -gt $TestMax) { break }
    $r = Get-Suspicion $m
    $b = [math]::Min($r.Score, 10); $dist[$b] = 1 + $dist[$b]
    if ($r.Score -ge $Threshold -or ($ShowAll -and $r.Score -gt 0)) {
      if ($r.Score -ge $Threshold) { $hit++ }
      Write-Host ("[{0,2}] {1} <{2}> | {3}`n      {4}" -f $r.Score, $m.SenderName, $r.Smtp, $m.Subject, $r.Reasons)
    }
  }
  Write-Host ("== {0}：檢查 {1} 封，達門檻({2}) {3} 封；分數分布 {4}" -f $folder.FolderPath, $n, $Threshold, $hit, (($dist.GetEnumerator() | Sort-Object Name | ForEach-Object { "$($_.Name)分:$($_.Value)" }) -join ' '))
  return
}

# ================= 排程執行 =================
$mutex = New-Object System.Threading.Mutex($false, 'Local\SuspiciousMailCheck')
if (-not $mutex.WaitOne(0)) { return }
try {
  if (-not (Get-Process OUTLOOK -ErrorAction SilentlyContinue)) { return }   # Outlook 沒開就不做，避免在背景啟動 Outlook

  $state = if (Test-Path $StatePath) { Get-Content $StatePath -Raw -Encoding UTF8 | ConvertFrom-Json } else { $null }
  $now   = Get-Date
  $since = if ($state -and $state.LastCheck) { ([datetime]$state.LastCheck).AddMinutes(-10) } else { $now.AddHours(-[int]$cfg.FirstRunLookbackHours) }
  $seen  = New-Object System.Collections.Generic.List[string]
  if ($state -and $state.Seen) { foreach ($s in $state.Seen) { $seen.Add([string]$s) } }

  $ol = New-Object -ComObject Outlook.Application; $ns = $ol.GetNamespace('MAPI')
  $inbox = $ns.GetDefaultFolder(6)
  $items = $inbox.Items; $items.Sort('[ReceivedTime]', $true)

  $cands = @()
  foreach ($m in $items) {
    if ($m.ReceivedTime -lt $since) { break }
    if ($m.Class -ne 43) { continue }
    if ($seen.Contains($m.EntryID)) { continue }
    $cands += $m
  }

  $flagged = 0
  # 可疑信件紀錄逐月：紀錄\<yyyy-MM>\可疑信件紀錄.csv
  $monthDir = Join-Path $cfg.LogDir $now.ToString('yyyy-MM')
  if (-not (Test-Path $monthDir)) { [void](New-Item -ItemType Directory -Path $monthDir -Force) }
  $SusCsv = Join-Path $monthDir '可疑信件紀錄.csv'
  if ($cands.Count) {
    try { $script:KnownDomains = Get-KnownDomains $ns } catch { Write-RunLog ("已知寄件者統計失敗（本次不判斷「第一次出現」）：" + $_.Exception.Message) }
  }
  foreach ($m in $cands) {
    $id = $m.EntryID; $seen.Add($id)
    try { $r = Get-Suspicion $m } catch { Write-RunLog "判斷失敗：$($m.Subject) — $($_.Exception.Message)"; continue }
    if ($r.Score -lt $Threshold) { continue }
    $flagged++
    $action = '試跑：未搬移（會搬到 ' + $cfg.Destination + '）'
    # 搬移前先取出欄位：信搬走後原物件可能失效，之後一律用這些值
    $mSubj = [string]$m.Subject; $mSender = [string]$m.SenderName; $mRecv = ([datetime]$m.ReceivedTime).ToString('yyyy-MM-dd HH:mm:ss')
    $subjLog = "{0}（寄件者 {1}，收信 {2}）" -f $mSubj, $r.Smtp, $mRecv
    if ($cfg.Mode -eq 'Live') {
      try {
        if ($cfg.Destination -eq 'DeletedItems') { $dest = $ns.GetDefaultFolder(3) }
        else {
          $root = $inbox.Parent
          $dest = $null; foreach ($f in $root.Folders) { if ($f.Name -eq $cfg.Destination) { $dest = $f } }
          if (-not $dest) { $dest = $root.Folders.Add($cfg.Destination); Write-RunLog "建立資料夾 $($dest.FolderPath)"; Write-OpLog '郵件資料夾' '新增' $dest.FolderPath '' $dest.FolderPath '可疑郵件目的地資料夾不存在，自動建立' }
        }
        $cats = [string]$m.Categories
        if ($cats -notmatch [regex]::Escape($cfg.Category)) { $m.Categories = (@($cats, $cfg.Category) | Where-Object { $_ }) -join ', '; $m.Save(); Write-OpLog '郵件' '修改' $subjLog $inbox.FolderPath $inbox.FolderPath "加上類別「$($cfg.Category)」（復原時由下一筆「移動」一併移除）" }
        $moved = $m.Move($dest)
        $action = '已搬到 ' + $dest.FolderPath
        # 復原資訊：用 Undo-MailOp.ps1 可把信搬回收件匣並移除類別
        $undo = [ordered]@{ type = 'move'; entryId = $moved.EntryID; storeId = $moved.Parent.StoreID; origFolderId = $inbox.EntryID; origStoreId = $inbox.StoreID; removeCategory = $cfg.Category } | ConvertTo-Json -Compress
        Write-OpLog '郵件' '移動' $subjLog $inbox.FolderPath $dest.FolderPath ("可疑郵件 {0} 分：{1}" -f $r.Score, $r.Reasons) $undo
      } catch { $action = '搬移失敗：' + $_.Exception.Message }
    }
    [pscustomobject][ordered]@{
      '檢查時間' = $now.ToString('yyyy-MM-dd HH:mm:ss'); '模式' = $cfg.Mode
      '收信時間' = $mRecv
      '寄件者' = $mSender; '寄件地址' = $r.Smtp; '主旨' = $mSubj
      '分數' = $r.Score; '判斷原因' = $r.Reasons; '動作' = $action
    } | Export-Csv -Path $SusCsv -Append -NoTypeInformation -Encoding UTF8 -WarningAction SilentlyContinue
    Write-RunLog ("[{0}] {1} | {2} | {3}" -f $r.Score, $r.Smtp, $mSubj, $action)

    if ($cfg.Notify) {
      try {
        Add-Type -AssemblyName System.Windows.Forms, System.Drawing
        $ni = New-Object System.Windows.Forms.NotifyIcon
        $ni.Icon = [System.Drawing.SystemIcons]::Warning; $ni.Visible = $true
        $title = if ($cfg.Mode -eq 'Live') { '可疑郵件已移走' } else { '偵測到可疑郵件（試跑，未搬移）' }
        $ni.ShowBalloonTip(8000, $title, ("{0}`n{1}`n分數 {2}：{3}" -f $mSender, $mSubj, $r.Score, $r.Reasons), 'Warning')
        Start-Sleep -Seconds 6; $ni.Dispose()
      } catch {}
    }
  }

  $keep = if ($seen.Count -gt 3000) { $seen.GetRange($seen.Count - 3000, 3000) } else { $seen }
  $stateJson = [pscustomobject]@{ LastCheck = $now.ToString('o'); Seen = @($keep) } | ConvertTo-Json -Depth 3
  # 狀態檔可能剛好被防毒或其他程式讀取中，重試幾次
  for ($w = 1; $w -le 10; $w++) { try { [IO.File]::WriteAllText($StatePath, $stateJson, [Text.UTF8Encoding]::new($true)); break } catch { if ($w -eq 10) { throw }; Start-Sleep -Milliseconds 500 } }
  if ($cands.Count) { Write-RunLog ("檢查 {0} 封新信，可疑 {1} 封（{2}）" -f $cands.Count, $flagged, $cfg.Mode) }
}
catch { Write-RunLog ("錯誤：" + $_.Exception.Message) }
finally { $mutex.ReleaseMutex(); $mutex.Dispose() }
