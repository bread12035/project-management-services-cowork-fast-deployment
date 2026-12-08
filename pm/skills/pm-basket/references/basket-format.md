# 指令籃細節

- 籃子存在瀏覽器 localStorage（`pm:<project>:basket`；同一前綴還有 `prefs`、`seen`、`notes`、`handoff:stage`，那些只是「怎麼看」與私人備註，不會進指令籃、也不會送給 Claude）；不可用時退回記憶體，重新整理會消失。
- `batch_id` 在第一次產生後固定：重複複製不會變成新批次（apply 是冪等的）。籃子內容改變也不會換 id，所以**改內容後請先清空籃子或確認尚未貼過**。
- 「複製給 Cowork」會附一段說明文字＋ JSON 程式碼框；「只複製 JSON」只有 JSON。
- 複製只在點擊事件內呼叫 `navigator.clipboard.writeText`；失敗時畫面下方的文字框可手動全選。
- R 類操作（`spec.expand`、`view.refresh`、`dream.run`…）也能放進籃子；套用後看結果的 `agent_todo` 接著做。
