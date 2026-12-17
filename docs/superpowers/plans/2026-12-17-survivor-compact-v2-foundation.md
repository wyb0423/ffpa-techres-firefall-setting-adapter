# 幸存者协定 2.0 体验重构 · 共享契约

适用 [12 月 16 日施工文档](../specs/2026-12-16-survivor-compact-v2-rework-brief.md)。以下条目覆盖 [原契约](2026-12-08-survivor-compact-rework-v2-contracts.md) 的对应条目，其余约束继续生效。以本轮新局和同版读档为目标。G、C 分别为全局、国家变量，表中后缀均加 `ffpa_sc_`。标记用存在性，计数从 0 初始化，失效对象引用删除，读取前查存在。

## 会员、理事与主席

- `ffpa_sc_eligible` 为独立且非分散。建会计数与发起仍要求稳定、有首都和已研发国际组织（`ffpa_sc_v2_qualified`），门槛 15/3，AI 连续 6 月。建会以 G:epoch 为届次，C:invited_epoch 防重，.101 区分发起国与受邀国，后发国家首次可加入时收到普通 .117。入会和普通投票不查科技。退出、霸权锁定与过期事件检查仍生效。
- 现会员一律读 `ffpa_sc_member`，包括 `REPLACE:ztr_is_un_member`。三个无上下文 JE 用 `is_involved_in_journal_entry` 比对实际成员。组织与迁徙局势跟随会员，霸权局势另含仍合格的会外挑战国。只有有效实例能增删，刷新通过 `ffpa_sc_v2_refresh_cmf` 的隐藏效果执行。
- 理事和总部候选须满足 `ffpa_sc_v2_qualified`，理事席按未计入理事与主席加成的实力排序。C:council_member、council_rank 与 G:council_1…5 保留。主席候选亦须满足科技门槛。主席模块接管 G:chair_country 的写入，移除按第一席重置主席的旧逻辑。读取统一用国家触发器 `ffpa_sc_v2_is_chair`。换届、失格、制裁、解体均需对应刷新。主席红线只读恶名和多轴违宪，不调用含侵略判据的制裁归责触发器。

## 时钟与表决

只由全局日期去重的 `ffpa_sc_v2_monthly` → `ffpa_sc_v2_session_tick` 推进。建会且至少两会员时，依次调用常规、总部、主席时钟。紧急轨沿用独立 3 月规则。各轨可同时开放，开议当天不扣表决月。重复刷新与读档不走时钟。共用一个临时日志 `ffpa_sc_ballot`，`ffpa_sc_v2_has_ballot` 对会员取所有开放标记的并集，最后一个关闭时才结束。公共页只导航，本国日志办事务，临时日志表决。

| 轨道 | 月度 effect（前缀 ffpa_sc_v2_） | G 开放标记 | G 轮号 / 余月 | 议程与职责 |
|---|---|---|---|---|
| 常规 | regular_tick | ballot_open | regular_round / regular_months_left | 36+6 月，regular_motion 仅 1…8。联署 3 国或任一理事，按总权重决胜 |
| 总部 | bid_tick | bid_ballot_open | bid_round / bid_months_left | bid_hq 1…4，独立择期逐座处理，6 月投票，过半 .108，禁止再占用 regular_* |
| 主席 | chair_tick | chair_ballot_open | chair_round / chair_months_left | chair_term_months 独立长任期，异常补选；罢免另用 recall_ballot_open、recall_round、recall_months_left |
| 紧急 | emergency_tick | emergency_ballot_open | emergency_round / emergency_months_left | 仅制裁与解禁，落槌复核目标 |

- 开议对会员快照 C:{轨}_eligible 和 C:{轨}_round。只有本轮快照内仍在会者计入，退会立即清理，重入不补票。普通和紧急按赞成超过反对且达到含中立总权重 35% 通过。候选制按有效票重取最高、平票看威望，零票不得暗选。轮号跨期单调递增。延迟动作复核 epoch、轨道、轮号及目标。
- 票约按轨、轮与卖方隔离。候选失格先移除对应承诺再重算。单一有效承诺锁定，多名有效候选人同时持约则强制中立，计入分母。只有本轨能清本轨票约与计票缓存，解体才全清。常规清票不得碰 bid、chair 或 emergency。
- 共享挂载由整合节点一次接线。接入 session_tick 的 bid_tick、chair_tick；在 refresh_public 计票处调用 `ffpa_sc_v2_refresh_bid` 与 `ffpa_sc_v2_refresh_chair`，两者不得回调 refresh_public；在 remove_member 清票段调用 `ffpa_sc_v2_clear_bid_voter`、`ffpa_sc_v2_clear_chair_voter`，在 wind_up 调用 `ffpa_sc_v2_close_bid`、`ffpa_sc_v2_close_chair`。各域提供幂等初始值及清理入口，汇报额外挂载点。选举产生/移除主席、理事换届后重算权重，不递归改选。

## 公开唱票

- TRACK 取 bid 或 chair。G:{TRACK}_candidate_N、{TRACK}_weight_N 为候选国家与票重，bid 的 N 为 1…3，chair 为 1…5。C:{TRACK}_choice 为主动票，{TRACK}_effective_choice 为剔除无效候选并执行票约后的票（0 未表态或弃权）。C:{TRACK}_pledge_locked 与 {TRACK}_forced_neutral 为互斥标记。
- 每次计票后调 `ffpa_sc_v2_roll_call = { TRACK = bid }` 或 chair。公共效果清旧名单，按 `ffpa_sc_v2_rank_order` 降序重建全局国家列表 `ffpa_sc_{TRACK}_supporters_N` 及 `ffpa_sc_{TRACK}_undecided`。每名有效选民只出现一次。关轨删除开放标记后再调用一次清空。GUI 用 `GetGlobalList` 只读同一批国家引用，展示旗帜、C:diplo_weight、锁票或强制中立，折叠后保留完整名单入口。
- 两场局势分别以 G:crisis_{hegemony,migration}_{left,right}_power 及同前缀的 left_supporters / right_supporters 列表展示实力。会外挑战国取 `ffpa_sc_v2_weight`，不可从会员缓存读到 0。按双方差额分档，限制月度进度变化，禁止截断国家权重。

## 原生通知

`charters_notify` 负责 `common/messages/ffpa_sc_v2_notifications.txt` 与国家作用域入口 `ffpa_sc_v2_notify = { KIND = member_joined }`。入口隐藏执行，面向人类接收国，展开为 `post_notification = ffpa_sc_$KIND$`。每个 KIND 必有同名消息对象（type = country、notification_type = toast、有效 texture），及 `notification_ffpa_sc_<kind>_name`、`_desc` 双语键。先保存涉及的对象，再发送，正文写明原因与实际得失。原版先例为 common/messages/01_event_messages.txt 的 help_from_ig。

`ffpa_sc_v2_notify_changes` 在 refresh_country 末尾按国家比较已生效快照，覆盖会员、理事、主席、宪章、制裁、总部、贷款与服务。公信力跨 70、35、15 分别检测。退会与提前解禁在清理前保留原因。初始化和同值刷新不重播。其他域提供状态变化及必要的事件上下文，通知域统一去重。全员应知的重大议案结案含中立国，重大转折另用普通事件。超事件只保留 .101、.112、.114、.116。

## 外交权重

国家脚本值均加 `ffpa_sc_v2_weight_`。主权 3，rank 位阶加分依次为列强 42、主要列强 18、未获认可主要列强 14、小国 4、未获认可地区强国 3，其余 0。GDP（百万英镑）和威望各计入直接附庸的 50%。各项使用连续函数 `上限 × x / (x + 半值点)`，先折算单位再乘除，避免过早截顶。

| 构成 | 脚本值后缀 | 上限 | 半值点 |
|---|---|---|---|
| GDP | gdp | 1600 | 8000 |
| 威望 | prestige | 1200 | 24000 |
| 陆军投射 | army | 300 | 15000 |
| 海军投射 | navy | 300 | 12000 |

bloc 集团领袖加 12，另每个其他成员加 2，额外最多 18。base 为上述总和。保留海事院 PM、有效制裁减半与霸权阵营加成，得到 standing。institution 为理事 ×1.08，主席按公信力低、中、高另乘 1、1.05、1.10。最终 `ffpa_sc_v2_weight` 向最近整数取整且至少 1，存 C:diplo_weight。各页悬浮展示各项、附庸折算与乘数。AI 可买的中立票门槛统一用 `ffpa_sc_v2_ai_vote_worth_buying`（≥16，覆盖典型小国，排除微国）。联署人数和比例型门槛不随绝对分数放大。离线代表样本见 scripts/check_compact_v2_model.py，不能替代实际存档分布。

## 文件分工

- charters_notify 负责 charters、assembly、常规 AI（原 ai 文件）、sanctions、services、messages。删除 assembly 与原 AI 中的总部议程、候选计票与旧投票逻辑，保留常规/紧急二元接口。新增事件 .120–139。
- hq_bidding 负责 headquarters、pledges、总部条约和独立 bid 文件，接管从 assembly 移出的候选触发器及效果、总部 AI、.108，以及共享旧事件文件内 .102 的总部选项。新增事件 .140–159。其他域不改旧事件文件，必要改动由整合节点接线。
- chair_election 负责独立 chair、recall 文件和 core 效果内主席交接、退会、失格钩子。新增事件 .160–179。crises_rework 负责 crises 文件、战斗回调、运动与领袖倾向，新增事件 .180–199。两者均不改已有 AI、表决和票约总文件。
- 各节点新增事件、按钮、修正和回归分别放入域名文件，保留原 ID，按需新增单独成对 BOM 翻译，勿并行写本地化总表、GUI、JE、公共检查脚本或其他域文件。每域交付所需挂载、文本、界面读取点及测试证据。ui_loc_integration 汇总这些接口与分支差异，完成接线、双语、界面、门禁扩展及验收记录。禁止启动游戏、合并或推送。
