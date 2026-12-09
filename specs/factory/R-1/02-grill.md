# Grill-me：優化 Coding Factory（R-1）

## Q1　v3 分支和目前的 Coding Factory 分支都從 main 分出去，兩邊都大改了 app.js、style.css、ops.py、schema、tests。v3 是「全英文、移除 Dreaming、Feature Map 取代需求 DAG、新增 Request & Design 頁（來源→grill→spec→review→提案變 feature）」；我們是「Requirement Clarification 8 步驟 + cf_* 資料表 + 每頁進度圖」。兩者的 Request & Design 與 Requirement Clarification 功能高度重疊。整合時重疊的部分要怎麼取捨？

選項：A. 以 Coding Factory 為主：Requirement Clarification 取代 Request & Design 頁／只合入 v3 其餘部分（Feature Map、拖曳看板、移除 Dreaming、英文化）|B. 以 v3 為主：保留 Request & Design／8 步驟改接在它上面|C. 兩頁並存：Request & Design 當輕量入口／Requirement Clarification 當完整流程|D. 其他（請說明）

- 建議：A。Coding Factory 的 8 步驟已涵蓋 v3 Request & Design 的全部功能（來源輸入、grill、spec、review），還多了驗收標準與 approve 關卡；v3 獨有、值得合入的是 Feature Map 樹狀/建置順序、拖曳看板、移除 Dreaming 與英文化。
- 答：（尚未回答）
