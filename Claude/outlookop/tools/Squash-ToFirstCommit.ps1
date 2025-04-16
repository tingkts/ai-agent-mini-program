<#
  把目前分支上「第一筆 commit（根 commit）之後的所有 commit」合併進第一筆 commit。
  合併後只剩一筆 commit：沿用第一筆的訊息、作者與作者時間，內容是目前 HEAD 的完整內容。
  例：183db2d ← 19158b8 ← … ← f823d2d   →   只剩一筆（新的雜湊值，訊息仍是 183db2d 的訊息）

  用法（在 repo 內任何資料夾都可以；預設處理本 repo）：
    pwsh -NoProfile -ExecutionPolicy Bypass -File tools\Squash-ToFirstCommit.ps1 -DryRun   # 只列出會合併哪些 commit
    pwsh -NoProfile -ExecutionPolicy Bypass -File tools\Squash-ToFirstCommit.ps1           # 真的合併（會先問 y/N）
    參數：-RepoPath <repo 路徑>、-Yes（不詢問直接做）、-Message '<新訊息>'（不指定就沿用第一筆的訊息）

  安全措施：
    - 工作區有「已暫存（staged）但未 commit」的改動就停止（避免被一起併進去）；未暫存的改動和未追蹤的檔案不受影響，也不會被併入。
    - 合併前建立備份分支 backup/squash-<時間>，指向合併前的 HEAD；有問題用  git reset --hard backup/squash-<時間>  還原。
    - 只改本機，不會 push。合併後本機和 GitHub 的歷史不同，要更新 GitHub 請自己執行：
        git push --force-with-lease origin <分支>
#>
param(
  [string]$RepoPath = '',
  [switch]$DryRun,
  [switch]$Yes,
  [string]$Message = ''
)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
if (-not $RepoPath) { $RepoPath = $PSScriptRoot }
function Invoke-Git { $out = & git -C $RepoPath @args 2>&1; if ($LASTEXITCODE) { throw "git $($args -join ' ') 失敗：$out" }; $out }

$top = (Invoke-Git rev-parse --show-toplevel) | Select-Object -First 1
$RepoPath = $top
$branch = (Invoke-Git rev-parse --abbrev-ref HEAD) | Select-Object -First 1
if ($branch -eq 'HEAD') { throw '目前不在任何分支上（detached HEAD），請先切到要合併的分支' }
$roots = @(Invoke-Git rev-list --max-parents=0 HEAD)
if ($roots.Count -ne 1) { throw "這個分支有 $($roots.Count) 個根 commit，無法判斷第一筆，停止" }
$root = $roots[0]
$head = (Invoke-Git rev-parse HEAD) | Select-Object -First 1
$merges = @(Invoke-Git rev-list --merges HEAD)
$later = @(Invoke-Git log --format='%h %s' "$root..HEAD")

"Repo：$top"
"分支：$branch"
"第一筆：" + ((Invoke-Git log -1 --format='%h %s（%an，%ad）' --date=format:'%Y-%m-%d %H:%M' $root) | Select-Object -First 1)
if (-not $later.Count) { '第一筆之後沒有其他 commit，不用合併。'; return }
"要合併進第一筆的 commit：$($later.Count) 筆"
$later | ForEach-Object { "  $_" }
if ($merges.Count) { "（其中含 $($merges.Count) 筆 merge commit，一樣會被攤平合併）" }

& git -C $RepoPath diff --cached --quiet
if ($LASTEXITCODE) { throw '有已暫存（staged）但還沒 commit 的改動，請先 commit 或 git restore --staged 後再執行' }
$dirty = @(& git -C $RepoPath status --porcelain --untracked-files=no)
if ($dirty.Count) { "注意：有 $($dirty.Count) 個檔案有未暫存的改動，不會被併入（維持原狀）。" }

if ($DryRun) { '（-DryRun：只列出，沒有改任何東西）'; return }
if (-not $Yes) {
  $ans = Read-Host "確定把以上 $($later.Count) 筆合併進第一筆？輸入 y 繼續"
  if ($ans -ne 'y') { '已取消，沒有改任何東西。'; return }
}

$bk = 'backup/squash-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
Invoke-Git branch $bk $head | Out-Null
"備份分支：$bk（指向 $($head.Substring(0,7))）"

# 用 HEAD 的內容、第一筆的訊息與作者，建立一筆沒有父 commit 的新 commit
$tree = (Invoke-Git rev-parse "HEAD^{tree}") | Select-Object -First 1
$an = (Invoke-Git log -1 --format='%an' $root) | Select-Object -First 1
$ae = (Invoke-Git log -1 --format='%ae' $root) | Select-Object -First 1
$ad = (Invoke-Git log -1 --format='%aI' $root) | Select-Object -First 1
$msgFile = [IO.Path]::GetTempFileName()
try {
  if ($Message) { [IO.File]::WriteAllText($msgFile, $Message + "`n", [Text.UTF8Encoding]::new($false)) }
  else { $raw = & git -C $RepoPath cat-file commit $root; $i = [Array]::IndexOf([string[]]$raw, ''); [IO.File]::WriteAllText($msgFile, (($raw[($i + 1)..($raw.Count - 1)]) -join "`n") + "`n", [Text.UTF8Encoding]::new($false)) }
  $env:GIT_AUTHOR_NAME = $an; $env:GIT_AUTHOR_EMAIL = $ae; $env:GIT_AUTHOR_DATE = $ad
  $new = (Invoke-Git commit-tree $tree -F $msgFile) | Select-Object -First 1
} finally {
  Remove-Item $msgFile -ErrorAction SilentlyContinue
  Remove-Item Env:GIT_AUTHOR_NAME, Env:GIT_AUTHOR_EMAIL, Env:GIT_AUTHOR_DATE -ErrorAction SilentlyContinue
}
# 只移動分支指標；工作區與暫存區不動（內容和合併前的 HEAD 完全相同）
Invoke-Git update-ref -m "squash to first commit" "refs/heads/$branch" $new $head | Out-Null

$same = (Invoke-Git rev-parse "HEAD^{tree}") | Select-Object -First 1
"完成：$branch 現在只有 1 筆 commit → " + ((Invoke-Git log -1 --format='%h %s' HEAD) | Select-Object -First 1)
if ($same -ne $tree) { "!! 內容和合併前不同，請用  git reset --hard $bk  還原" } else { '檢查：合併後的內容和合併前的 HEAD 完全相同' }
"要更新 GitHub 請自己執行：git push --force-with-lease origin $branch"
"確認沒問題後可刪除備份分支：git branch -D $bk"
