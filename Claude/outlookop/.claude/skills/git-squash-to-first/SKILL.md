---
name: git-squash-to-first
description: 使用者看過 commit 後，要把目前分支第一筆 commit 之後的所有 commit 合併進第一筆（squash 成一筆），並視使用者確認 push 到 GitHub、刪除備份分支時使用，用 tools\Squash-ToFirstCommit.ps1。使用者說「合併 commit」「把 commit 合併到第一筆」「squash」「commit 合一」「我看過了，幫我合併 git commit」或類似語句時使用。只有使用者明確要求時才執行；平常修改照常各自新增 commit。
---

# 把所有 commit 合併進第一筆

腳本：`C:\Users\tingsung\Desktop\trash\ai-agent-mini-program\Claude\outlookop\tools\Squash-ToFirstCommit.ps1`
（自動找出根 commit；沿用第一筆的訊息、作者、作者時間；內容＝目前 HEAD；合併前建備份分支 `backup/squash-<時間>`；腳本本身不 push。）

## 何時做、何時不做
- **只在使用者明確要求合併時執行**。平常每次修改照常各自新增一筆 commit，不 amend、不合併（`CLAUDE.md` Git 規則）。
- push 和刪除備份分支：**每次都先用 AskUserQuestion 問**，使用者選「你幫我做」才由我執行；選「我自己做」就只給指令；選「先不要」就不做。沒問過不可以 push 或刪分支。

## 步驟
1. 先試跑（從 Bash，路徑用正斜線）：
   ```
   pwsh -NoProfile -ExecutionPolicy Bypass -File "C:/Users/tingsung/Desktop/trash/ai-agent-mini-program/Claude/outlookop/tools/Squash-ToFirstCommit.ps1" -DryRun
   ```
   同時跑 `git -C C:/Users/tingsung/Desktop/trash/ai-agent-mini-program status --short` 看工作區。
2. 回報試跑結果：第一筆是哪筆、要合併幾筆（列出每筆 commit 編號與訊息）、有沒有已暫存／未暫存改動的警告。
   - 有「已暫存但未 commit」：腳本會拒絕，先問使用者要 commit 還是取消暫存，不要自己決定。
   - 沒有要合併的 commit：告訴使用者不用合併，結束。
3. 用 AskUserQuestion 確認要不要合併（選項：「合併」／「先不要」；要改 commit 訊息的話讓使用者在「其他」填）。使用者這次的話已經明說「直接合併」時可以跳過確認。
4. 合併：
   ```
   pwsh -NoProfile -ExecutionPolicy Bypass -File "C:/Users/tingsung/Desktop/trash/ai-agent-mini-program/Claude/outlookop/tools/Squash-ToFirstCommit.ps1" -Yes
   ```
   （使用者要改訊息就加 `-Message '<訊息>'`。）
5. 驗證：輸出要有「檢查：合併後的內容和合併前的 HEAD 完全相同」；再跑 `git log --oneline -3`（只剩 1 筆）和 `git status`。出現「!!」就停下，告訴使用者並用 `git reset --hard backup/squash-<時間>` 還原（先問）。
6. 回報合併結果（繁體中文）：合併前後的 commit（例：7 筆＋第一筆 `183db2d` → 1 筆 `<新編號>`，訊息、作者、時間沿用第一筆）、驗證結果、備份分支名稱。`git status` 顯示和 origin「各有 1 筆不同（diverged）」是正常的。
7. 問要不要 push（AskUserQuestion，問題裡寫出新 commit 編號與 GitHub 上的舊編號，並說明是 force push）：
   - 「你幫我 push」→ 執行 `git -C C:/Users/tingsung/Desktop/trash/ai-agent-mini-program push --force-with-lease origin main`，再跑 `git status -sb` 確認 `## main...origin/main`（沒有領先／落後）。被拒絕（遠端有別人的新 commit）就停下來告訴使用者，不要改用 `--force`。
   - 「我自己 push」→ 給指令（在 Claude Code 用 `!` 時是 Bash）：`! git push --force-with-lease origin main`，等使用者跑完再接第 8 步。
   - 「先不要」→ 結束，回報時提醒本機和 GitHub 目前分岔、備份分支還在。
8. push 成功後（不論誰 push），問要不要刪除備份分支（AskUserQuestion）：
   - 「你幫我刪」→ 先 `git rev-parse --short backup/squash-<時間>` 記下它指向的 commit，再 `git branch -D backup/squash-<時間>`，跑 `git branch`、`git status -sb` 確認。
   - 「我自己刪」→ 給指令：`! git branch -D backup/squash-<時間>`。
   - 「先保留」→ 不動，告訴使用者還原指令 `git reset --hard backup/squash-<時間>`。
   - 刪掉後說明：該 commit 仍可從 reflog 找回（預設約 90 天）。
   - 還沒 push 就不要問刪除（備份是唯一能回到合併前的指標）。
9. 「實際改動」：本機 git 歷史（main 指向新 commit、備份分支新增／刪除）、有沒有 push 及結果；檔案內容、郵件、紀錄、排程、`D:\msimail\` 都沒動。這不是郵件操作，不寫操作紀錄。

## 給使用者自己跑的說明（使用者問怎麼用時）
- 在 Claude Code 裡：`! pwsh -NoProfile -ExecutionPolicy Bypass -File tools/Squash-ToFirstCommit.ps1 -DryRun`，確認後把 `-DryRun` 換成 `-Yes`（`!` 無法回答 y/N 詢問）。路徑一定用正斜線，反斜線會被 Bash 吃掉。
- 在一般 PowerShell 視窗：路徑用反斜線也可以，不加 `-Yes` 會詢問 y/N。
