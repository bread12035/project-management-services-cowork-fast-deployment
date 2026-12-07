# Claude Code 這一側怎麼做

你在 Claude Code（或任何有 shell 的環境）收到使用者貼來的 `bundle` 或封包。

1. 若剛收到 `bundle` 文字：依 `=== FILE: 路徑 ===` 分隔線，把檔案還原到專案資料夾；`handoff/config.json` 的 `side` 必須是 `code`。這些腳本只用 Python 標準函式庫。
2. 使用者貼封包時，存成檔案再驗證：
   - `python pm/skills/pm-handoff/scripts/handoff.py verify packet.txt`（只驗證）
   - `python pm/skills/pm-handoff/scripts/handoff.py show packet.txt`（轉成人讀文字給使用者看）
   - 通過後 `apply packet.txt`：規格寫到 `specs/openspec/<id>/spec.md`，其他項目寫到 `handoff/state/`，並記 log。
3. 依規格實作；完成後用 `make-report` 產生回條：
   `python pm/skills/pm-handoff/scripts/handoff.py make-report --reply-to HO-0007 --status applied --progress T-106=100:review --notes "…"`
4. 把輸出整段（含 BEGIN/END）放在單一程式碼框，請使用者貼回 Cowork。
5. 發現規格有問題**不要自己改規格**，寫進回條的 `spec_change_requests` 讓 Cowork 那邊決定。

## 錯誤處理
驗證失敗時把 `code` 與 `detail` 原樣告訴使用者；`missing_parent` 就請使用者補貼前一個封包。**不要**繞過驗證直接寫檔。
