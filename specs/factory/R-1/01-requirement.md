## 優化 Coding Factory（用系統開發系統本身）

接下來使用這個系統開發、改進系統本身。需求如下：

1. **Code 頁面**：完成需求／review，並且產出 job task、timeline 之後，需要選取 feature 進行開發，因此會進入 Code 頁面。Code 頁面使用 `/anthropic-skills:ryan-coding-skills` 進行開發；該 skill 的步驟若與原本流程的動作重複，重複部分沿用既有的就好。輸入想要寫 code 的 repo，如果沒有輸入就反問。
2. **Code Review 頁面**：輸入 code 所在的 repo，配合 Feature Map 做 code review，參考 `/anthropic-skills:code-sanity-security-check`。
3. **Skills Diagnosis 頁面**：把 skills 貼上去，整理 skills 的目的以及大致上的執行步驟，並提出修改建議。
4. **整合 branch `v3-request-design-feature-map`**。
