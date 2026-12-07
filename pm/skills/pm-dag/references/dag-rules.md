# DAG 規則

- id：根需求 `F1`；子需求 `F1-3`；孫 `F1-2-1`。多個上游時，id 跟第一個上游走。
- 狀態：todo → draft → doing → review → done。上游沒 done 的節點算「被擋」。
- snapshot hash：以節點（id、標題、狀態）與邊的正規化內容計算；commit 時若與 HEAD 相同就不產生新 commit。
- 唯一索引：`ux_dag_root`（只有一個根 commit）、`ux_dag_parent`（每個 commit 最多一個子）、`ux_dag_tag`（tag 唯一）→ 結構上就是一條線。
- `dag.restore`：有未 commit 的修改時先自動存一個 commit；再把節點（標題、狀態、規格）與邊還原成指定 commit 的 snapshot，最後接一個 commit，標題「還原到 …」。
- 交接時 DAG 只送切片：`focus + descendants + upstream1`（設定在 `pm/config.json` 的 `dag_slice`）。
