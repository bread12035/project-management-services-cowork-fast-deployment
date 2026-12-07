# ops 一覽（`pm-changes/1` 的 `ops[]`）

W＝寫資料庫；R＝只回 `agent_todo`。必填欄位以 **粗體** 表示。

## 任務
| op | 欄位 |
|---|---|
| `task.add` | **title**、**stage**、status、owner、skill、spec_id、start_date、end_date、parent_id、pct、note、after[]、id |
| `task.set` | **id**、title、stage、status、pct、owner、approval、start_date、end_date、…、expect{} |
| `task.shift` | **id**、**days**（正＝延後、負＝提前，工作天）、cascade（預設 true） |
| `task.remove` | **id**、**confirm: true** |
| `dep.add` / `dep.remove` | **task**、**after** |
| `advice.add` | **body**、**source_skill**、task、spec |
| `advice.adopt` | **id** |
| `handoff.confirm` | **id**（handoff_state pending → accepted，負責人改成對方） |

## 規格與畫面（R）
`spec.sync`（W，可帶 `paths[]`）、`spec.expand`(R, **spec**)、`view.refresh`(R)、`report.refresh`(R)、`handoff.commit`(R, **to**、items[]、message、stack)

## DAG
`feature.add`（**title**、summary、status、spec_id、parents[]、tasks[]）、`feature.set`（**id**、title／summary／status／spec_id、expect）、`feature.remove`（**id**）、`feature.link`／`feature.unlink`（**src**、**dst**）、`feature.tasks`（**id**、add[]、remove[]）、`dag.commit`（**title**、tag、note）、`dag.tag`（**name**、commit）、`dag.restore`（**to**）

## SDD
`sdd.start`（**feature**、task、q_total）、`sdd.ask`（**session**、**question**、options[]）、`sdd.answer`（**session**、**seq**、**answer**）、`sdd.skip`、`sdd.skill`（**session**、**skill**）、`sdd.stage`（**session**、**stage**）、`sdd.item`（**session**、**kind**、**text**、from_seq）、`sdd.propose`（**session**、**temp_id**、**title**、**parents**）、`sdd.proposal`（**session**、**temp_id**、**decision** accept|reject）、`sdd.finish`（**session**）

## 架構
`arch.node.add`／`set`／`remove`、`arch.edge.add`／`remove`、`arch.diagram.set`、`arch.assess`（**feature**、**diagram**、**verdict** ok|ok_optimize|adjust|gap、**rationale**）、`arch.reassess`(R)、`arch.redraw`(R, **diagram**、**skill**)、`asset.register`（**file**、**kind**）、`asset.set`（**id**、mounted、note）、`infra.sync`（**file**）、`infra.apply`／`infra.dismiss`（ids[]，省略＝全部）

## Dreaming
`dream.run.start`／`finish`、`dream.run`(R, **job**)、`dream.sync`、`note.add`（**path**、**title**、**source_kind**）、`review.add`（**page**、**kind**、**proposed**、**confidence**）、`review.approve`（**id**、resolution）、`review.reject`（**id**、reason）、`domain.draft`（**name**、**path**）、`domain.approve`（**id**）、`dream.job`（**id**、enabled、cron）
