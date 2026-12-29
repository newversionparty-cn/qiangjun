# 强军 · qiangjun

把目标和底线交给 Agent，让它决定自己完成、分工协作，还是先比较几种方案。重要假设先找反例，成品交给没参与制作的人复验。

> 强军，全军出击。周五前要交齐这批订单。核对库存和停机窗口，给出可执行的排产方案，不能靠加班。只交方案，不下发。

强军会先核查“周五能交齐”是否成立。库存和设备窗口可以分开查。如果排产顺序有争议，就让两名求解者用同一批订单独立排一次，先淘汰需要加班的方案，再比较延期和换线次数。最后按原始订单逐单核对，交不齐就列出缺口。若只有一句话要改，直接改完自检。

## 四个模块

| 模块 | 单独调用的例子 | 交付物 |
| --- | --- | --- |
| Swarm It | 强军，分头核对库存和产能，再汇总。 | 互补成果和集成检查 |
| Zerg It | 强军，两种方法独立排同一批订单，准时交付优先。 | 同条件比较、淘汰依据和复测结果 |
| 红队反证 | 强军，只反证“现有库存够用”，不要修改计划。 | 可复现反例、结论边界或证据缺口 |
| 独立验收 | 强军，验收战果。按交付清单验收这一版，只报问题。 | 对应版本的逐项证据和结论 |

[主技能](SKILL.md)按任务含义选择模块。优先使用宿主允许的 `$swarm-it`、`$zerg-it` 和原生派工能力。仓库也内置了四种操作流程。没有可用子代理就串行处理并标明自检，不能据此宣称完成了独立验收。

## 安装

在目标技能目录下执行以下命令。已有同名技能时先核对版本，避免重复安装。

```sh
git clone https://github.com/newversionparty-cn/qiangjun.git qiangjun
```

在支持项目技能的 Codex 环境，可将仓库放在项目的 `.agents/skills/qiangjun/`，开新会话用 `$qiangjun` 调用。受 Agent Hub 管理的环境按宿主的审核、签名和更新流程启用。仓库不携带任何机器的密钥、签名或全局钩子。

## 验证调度

在仓库根目录使用 Python 3.9 或更高版本，无需安装依赖。

```sh
python3 -IB tests/test_dispatch.py
python3 -IB scripts/dispatch.py <<'JSON'
{"parts":["核库存","核设备窗口"],"decision":"订单排序","metric":"先保交期，再比换线次数","claim":"周五能交齐","risk":true,"workers":2}
JSON
```

日常使用时由主 Agent 提取上述事实。命令行用于检查调度结果，无需用户手填。输出的 `steps` 是计划，`workers` 是并发上限。真正的派工仍需宿主提供工具和名额。将 `intent` 设为 `red-team`、`acceptance`、`swarm-it` 或 `zerg-it` 即可单独调用。缺少比较指标时，先完成不依赖该指标的反证和分工，暂停方案竞争和最终验收。补齐指标后只传入剩余工作。

Python 宿主可以调用 [dispatch.run(facts, invoke)](scripts/dispatch.py)。宿主实现 `invoke(module, packet)`，按顺序接收模块名、策略、时机和各项任务。宿主负责附上受信任的输入、隔离上下文、调度资源、等待回传和集成。每个阶段返回 `{"status":"done","evidence":"可复核依据"}`，验收阶段用下面的 `report` 代替 `evidence`。遇到 `revise`、`blocked`、`stop` 或缺少证据就停止后续调用。脚本不会直接联网、启动模型或执行发布。

## 检查验收记录

```sh
python3 -IB scripts/dispatch.py check <<'JSON'
{"version":"r2","authors":["planner"],"criteria":["due","overtime"],"reviewer":"checker","checked":"r2","results":{"due":{"ok":true,"evidence":"订单 A 于周四 16 时完工，交期为周五"},"overtime":{"ok":true,"evidence":"所有工序均在 08 至 17 时班次内"}}}
JSON
```

`PASS` 表示记录完整且全部达标，`FAIL` 表示存在未达标项，`BLOCKED` 表示无法确认，例如验收人与作者重合、结果过期或漏项。脚本不能凭一份 JSON 证明人员身份或证据真实性，主 Agent 必须向宿主核实。测试中的示例数据和回调不代表真实派工。
