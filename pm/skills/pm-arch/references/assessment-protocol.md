# 評估協議

| verdict | 條件 |
|---|---|
| `ok` | 需求所需能力都有對應節點，且 infra 版本支援 |
| `ok_optimize` | 可行，但有更合適的 infra 能力（例如 MQ 新增延遲訊息，可評估取代自建 retry 表） |
| `adjust` | 對應的 infra 版本變了或限制不符，自建部分要跟著改 |
| `gap` | 缺少元件或沒有負責人（例如告警規則沒有人維護） |

- `rationale` 一到兩句，寫**對應到哪些節點**、**依據哪個 infra 版本**、**建議怎麼處理**。
- `nodes[]` 填架構圖節點 id；`infra[]` 填 infra 元件 id（之後 infra 更新時靠它判斷哪些評估過期）。
- 沒把握的寫進 `rationale` 並標「待確認」，不要選一個 verdict 硬湊。
