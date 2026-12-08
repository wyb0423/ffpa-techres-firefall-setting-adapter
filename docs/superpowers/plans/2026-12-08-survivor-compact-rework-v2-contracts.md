# 幸存者协定 2.0 — Wave 0 跨 Agent 接口契约

日期：2026-12-08｜状态：冻结，供 Wave 1A / 1B / 1C 并行消费。

- 玩法基准：[总设计规格书](../specs/2026-12-08-survivor-compact-rework-v2-design.md)；文件边界及验收基准：[施工总计划](2026-12-08-survivor-compact-rework-v2-plan.md)。本表仅冻结跨文件接口，不替代相应玩法规格，也不预先规定内部算法。
- 本机核验栈：Victoria 3 1.15.3；Workshop CMF 3385002128 / 1.68.1、Tech & Res 3472248460 / 1.7'、Firefall 3768192009 / 0.1.1；本地 1.15 兼容包 1.0.0；本仓库当前元数据 0.4.1（下文「旧版」包含此前 0.3.0 机制及 0.4.x 表现层）。
- **主控已确认的契约细化**：3 类玩家可见条约对应 **5 个技术 ID**，以保证常规与紧急表决重叠时完全独立，不共用条款失效门控。其余玩法按规格执行。
- **所有权**：1A 定义/更新机制与缓存、修正、建筑、条约、按钮、决议、日志骨架及全局生命周期；1B 定义事件、展示桥接、GUI、进度条，Wave 2 才改日志 widget 挂接；1C 定义资源、双语术语及本地化。事件选项调用 1A 接口，不直接写共享变量；GUI/SGUI/自定义本地化只读，操作由原生 scripted button、决议、事件选项执行。文件中不得依赖 my-flavor。
- 以下新键是**将由相应 Wave 实现**的契约，而非已存在的游戏定义。用 `{x}` 表示文档中的有限展开模板，不是游戏宏。所有表中的标识均区分大小写。

## 1. 数据约定

`G` = global variable，`C` = country variable，`J` = journal entry scope；布尔存在标记为「有键=真、无键=假」，不以数值 0 代替删除。标量缓存始终初始化为表中默认值；不在无效 scope 上访问对象引用。国家、州、JE 引用不存在时删除变量，GUI 先判断 IsSet；整数显示不带小数。所有时间以全局月脉冲推进一次（持久日期标识防重入），不得由 JE、GUI 或每国 AI 自己推进。派生缓存由 1A 单点更新，玩家动作也要立即更新受影响的缓存；重型排行最多季度及必要事件更新。

为精简表格，以下变量表中每一项均须拼接前缀 **`ffpa_sc_`**（例如 G:`credibility` 就是 `global_var:ffpa_sc_credibility`）。

### 1.1 成立、会员、权重及公信力

| Scope | 后缀（完整键 = 前缀 + 后缀） | 类型与语义 |
|---|---|---|
| G | `v2_schema` | 存在标记，完成幂等旧档清理以后设置；旧 schema 不作为 2.0 标志 |
| G | `founded` | 存在标记，成立至正式解体；旧档先重评估，不能原样继承 |
| G | `founding_ready_months`, `eligible_tech_count`, `eligible_major_count` | 整数默认 0；达 22/3 后累计连续合格月数，满 12 月 AI 兜底；不达即归零 |
| G | `age_months`, `rebuild_cooldown` | 自成立起累计月数；解体后 120 月禁止重建 |
| G | `member_count`, `total_weight`, `other_member_count` | 合格正式会员数、外交权重合计、前 10 以外数量（max(count-10,0)）；未运转 0 |
| C | `membership` | 正式会员存在标记；由 `ffpa_sc_member` 统一读取，附庸不列席 |
| C | `diplo_weight`, `weight_rank`, `gdp_rank`, `tech_rank`, `prestige_rank` | 非负权重、会员内排序（1 最前，0 无资格）；按设计 §2.1，附庸威望/GDP 按 50% 并入宗主，封顶适用于合计项；附庸/集团加分另计 |
| G | `weight_rank_{1..10}`, `council_{1..5}`, `chair_country` | country 引用，缺位无键；候选必须为会员，理事席排除受制裁；主席=有效第一席 |
| C | `council_rank`, `council_member` | 0 或 1–5、存在标记；同权先威望再稳定次序，避免重算换座；只在换届或空缺/失格重排 |
| G | `credibility`, `credibility_tier`, `collapse_months`, `collapse_pending` | 0–100，建会 60；档 0=<35、1=35–<70、2=≥70；连续低于 15 的月数 0–60（恢复到 ≥15 重置），待解体处置存在标记 |
| C | `sanction_months`, `emergency_cooldown`, `hegemony_months` | 非负剩余月；制裁通常 60，局势严厉制裁 96；提案冷却 48；自主霸权再入会锁 60 |
| C | `hegemony_active`, `hq_breach` | 存在标记：自主霸权姿态、总部因严重违约剥夺的可制裁依据（退出/冷却按 1A 规则管理） |

成立时钟与机制的「成立」不同于「正常运转」：`ffpa_sc_operational` 要求已成立且正式合格会员 ≥2；成立后 age_months 照常记录真实经过月份，常规时钟从满足至少2个合格会员时开始运转。国联化状态不是解体。国联化时宪章、制裁数值、基础会员数值及机构新主动服务暂停，不重置既有贷款债务/会期，也不删除仍合规的实体总部。宪章轴④ +1 只限制自然回升至 75，不强行截断其他明确收益。理事国责任、入退会、制裁、胜负的公信力变化按规格 §2、§6 结算，每次状态转换只记一次。

### 1.2 双轨表决及联署

| Scope | 后缀 | 类型及语义 |
|---|---|---|
| G | `regular_month`, `regular_months_left`, `regular_round` | 已过月 0–41（0–35 筹备，36–41 表决，第 42 月结算并置 0）；当前阶段剩余月数 1–36/1–6；单调递增届号（初始 0） |
| G | `ballot_open` | **常规**表决存在标记（含总部竞标），6 个月；无键=常规条款失效 |
| G | `regular_motion`, `regular_axis`, `regular_direction`, `regular_hq` | 议题代码 0/1–12，轴/总部 0/1–4、方向 -1/+1（无议案均 0） |
| G | `agenda_weight_{1..12}`, `agenda_count_{1..12}`, `agenda_leader` | 休会实时联署票重及人数、领先合资格议题(0 无)；取票重最高；基本联署门槛 3 个会员（任一理事联署即免），不合格不入选 |
| C | `endorsement` | 0/1–12；休会一国一个，撤回或换届归零 |
| G | `emergency_ballot_open`, `emergency_round`, `emergency_months_left`, `emergency_kind`, `emergency_target`, `emergency_proposer` | 独立存在标记、单调递增轮号、3→0、0无/1制裁/2解除、两个国家引用（无键=无） |
| G | `{regular,emergency}_{support,against,neutral,total}_weight` | 有效票重缓存，total 包括弃权和强制中立；未开会 0 |
| G | `{regular,emergency}_forced_neutral_count` | 受双向购买影响的国家数，0 默认 |
| C | `{regular,emergency}_eligible`, `{regular,emergency}_vote`, `{regular,emergency}_effective_vote` | 本轮选民存在标记；主动票/计票结果 -1反对、0中立、+1赞成（默认0），竞标使用下述专用字段 |
| C | `{regular,emergency}_pledge_support`, `{regular,emergency}_pledge_against`, `{regular,emergency}_forced_neutral` | 存在标记，由当前轨道有效承诺导出，不能由事件直接赋值 |
| C | `bid_choice`, `bid_effective_choice`, `bid_forced_neutral` | 主动候选国编号、有效候选国编号（0弃权、1–3入围序号），对两不同候选国承诺则强制中立 |
| G | `last_regular_motion`, `last_regular_result`, `last_emergency_kind`, `last_emergency_result` | 最近落槌结果 0无/-1未通过/+1通过，议题/种类沿用本表；供不带时效要求的历史显示，不作延迟事件的操作授权 |

议题固定枚举：1/2=轴①向 -1/+1；3/4=轴②；5/6=轴③；7/8=轴④（由当前档位加/减 1，不能越界）；9/10/11/12=银行/研究院/卫生署/仲裁庭竞标。无合格议题仍按 42 月换届、不启动空表决或伪超事件。紧急动议不改变常规月计数。标准票以支持>反对且支持≥有效总票重×35% 通过（总权重必须>0）；HQ 投候选人票，取最高、平票威望优先，无有效票则不授予新总部。退出、失格、制裁后立即重算有效权重与候选资格，每轮不重复结算；晚入会不能重复获得本轮票权，具体选民快照以开议为准。

### 1.3 宪章与履约

| Scope | 后缀 | 类型及语义 |
|---|---|---|
| G | `charter_market`, `charter_welfare`, `charter_migration`, `charter_security` | 轴序 1–4，对应 -1/0/+1（0 初始），按规格 §4 |
| C | `charter_{market,welfare,migration,security}_status` | -1逆势、0中立/不适用、1顺势、2正在履约且摩擦豁免；矛盾法律条件先判逆势再判顺势，豁免由真实审议契合法律触发 |
| C | `reform_months`, `reform_cooldown` | 手动造势激活剩余 36 月、冷却 48 月；自动立法顺风不消耗手动冷却，可见状态须按当前在审法律即时刷新 |

匹配法律使用原版 `has_law_or_variant = law_type:...`（首选兼容 Firefall 法律变体）；国家 scope 下 `currently_enacting_law.type` 与 `enacting_any_law` 验证确实能消除该轴冲突。轴④非法律冲突不能因无关审法免除。公信力低于35时保留诊断缓存但隐藏不生效修正；手动造势不能反复刷新。所有轴修正满档取规格原数值，七折档安放独立静态 modifier。

### 1.4 总部、机构服务、贷款

以下 `{hq}` 有且仅有 `recon_bank, academy, health, maritime` 四种展开，机构编号分别 1,2,3,4。

| Scope | 后缀 | 类型及语义 |
|---|---|---|
| G | `hq_{hq}_host`, `hq_{hq}_state` | country、state 引用；无总部均无键；保存实际建筑州以便易主后拆除 |
| G | `hq_{hq}_term_months`, `hq_{hq}_pm` | R=96→0 任期保护，PM 序号 1–3（未建/非运行 0）；PM 变更后刷新对应业务乘数 |
| G | `bid_candidate_{1..3}`, `bid_weight_{1..3}`, `bid_candidate_count` | 当届单总部的 country 引用、候选票重、有效候选数（通常 2–3，空缺可只有 1），结算后清除 |
| C | `hq_kind`, `hq_bid_rank`, `hq_construction_months`, `hq_warning` | 本国持有总部 0–4、入围序号 0–3、筹建拨款 24→0、预警存在标记。每国至多 1 总部 |
| C | `{bank,academy,health,maritime}_action_cooldown` | 各机构独立，低息贷 60 月、其余 48 月；退会不得清零 |
| C | `loan_tier`, `loan_months`, `loan_bank` | 0无/1–6；60→0；签约时的银行主办 country 引用（不是当前 GUI 选中者） |

总部建成满一年门槛指协定满 12 月后才可启动首建竞标；持有任期满 96 月才允许正常迁址。硬失格立即拆原州建筑并开放空缺，不能先给玩家保护期容忍无资格；E10 可以在预警阶段补救，已拆除时只处理后果而非复活旧楼。贷款、筹建拨款属既有账务，迁址、退会或国联化不免费免债；贷款收款方为签约时主办国，灭亡后无收款 scope 不发分红，不取消借款国偿付。新服务需会员未受制裁、公信力≥35、总部有效且冷却归零；银行不向自身发放本机制贷款，避免自己付自己分红。认证类别枚举 1生产/2社会/3军事。

### 1.5 两大 CMF 国际局势

`{crisis}` = `hegemony`（编号1）、`migration`（编号2），阵营 1=左派/2=右派/0=中立；霸权局势的破制裁选项归右方但仍区分叙事。

| Scope | 后缀 | 类型及语义 |
|---|---|---|
| G | `crisis_{crisis}_active`, `crisis_{crisis}_serial`, `crisis_{crisis}_months`, `crisis_{crisis}_score` | 存在标记、单调递增触发号、36→0、0–100（0右胜、100左胜、50初始，双方显示共100） |
| G | `crisis_{crisis}_left`, `crisis_{crisis}_right`, `crisis_{crisis}_ref` | 左右代表国、独立 contextless JE 引用；无局势无键 |
| G | `crisis_{crisis}_cooldown`, `crisis_{crisis}_count`, `crisis_{crisis}_outcome` | 结束后 240/216 月冷却；全局触发次数（迁徙上限2，解体/重建不归零）；0无、-1右胜、1左胜 |
| C | `crisis_{crisis}_side`, `crisis_{crisis}_contribution`, `crisis_{crisis}_action_cooldown` | 0/1/2、非负已投入贡献、剩余月；双局势分别计量，不能互清 |

霸权门槛按规格 §7.1（成立120月、信誉≥35、合资格强权及对会员的冲突条件）。迁徙最早成立满 **72 月**、会员≥10，荒废州数≥3（每州荒废度≥15%）或会员最高/中位 SoL 差≥3.5 或轴③非0 任一达标即可进入高权重触发池；不增加额外全球变暖/核条件。1A 决定推力、理性 AI、定期投入节流及平局裁定（超时以50分界，恰好50须稳定裁定并记录）；开始/结算只单点执行。核心状态及10年历史遗产由1A结算，E13/E15 只选国内余震，不可重复发放全局结局奖励。

## 2. scripted_trigger 与 scripted_effect 签名

所有下列接口由 1A 实现。无参数调用 `= yes`，参数调用例如 `ffpa_sc_v2_endorse = { MOTION = 9 }`。大写参数为宏参数（整数/常量或明确的 scope 路径），不是游戏变量。C 为执行动作的国家，G 为无 root 的全局 effect；除说明外，C trigger 与同动作 effect 使用相同参数。Effect 必须重新检查 trigger（AI、UI、过期事件均不可绕过），不满足则 no-op，无异步副作用。可见门槛用语义 tooltip `ffpa_sc_tt_v2_<动作>` + hidden_trigger，不能把裸变量条件暴露给玩家。

| 功能 | trigger | effect | scope / 参数 |
|---|---|---|---|
| 合资格、会员、正常运转 | `ffpa_sc_eligible`, `ffpa_sc_member`, `ffpa_sc_operational` | — | C（operational 可在 G 调用）；兼容名称保留 |
| 创立、入会、退出 | `ffpa_sc_v2_can_found`, `ffpa_sc_v2_can_join`, `ffpa_sc_v2_can_leave` | `ffpa_sc_v2_found`, `ffpa_sc_v2_join`, `ffpa_sc_v2_leave` | C；入会须科技与资格，霸权锁外；离会即时清座、权重及总部 |
| 联署/撤回 | `ffpa_sc_v2_can_endorse`, `ffpa_sc_v2_can_withdraw_endorsement` | `ffpa_sc_v2_endorse`, `ffpa_sc_v2_withdraw_endorsement` | C；前者 MOTION=1–12（在休会期） |
| 常规/紧急投票 | `ffpa_sc_v2_can_vote` | `ffpa_sc_v2_vote` | C；TRACK=regular/emergency, CHOICE=-1/0/1；总部竞标不能用二元票入口 |
| 总部竞标投票 | `ffpa_sc_v2_can_vote_bid` | `ffpa_sc_v2_vote_bid` | C；CANDIDATE=0–3（0弃权），按入围槽，非国家 tag |
| 立案与解制裁 | `ffpa_sc_v2_can_emergency` | `ffpa_sc_v2_start_emergency` | C；KIND=1制裁/2解除、TARGET=country scope；标记与资格独立于常规会期 |
| 立法顺风 | `ffpa_sc_v2_can_reform`, `ffpa_sc_v2_is_reforming` | `ffpa_sc_v2_reform`, `ffpa_sc_v2_reform_observer` | C；前者手动造势，后者 E06 契合在审法律的额外政治选项；自动审议豁免不走手动入口 |
| 总部入围资格与主动放弃 | `ffpa_sc_v2_can_bid`, `ffpa_sc_v2_can_relinquish_hq` | `ffpa_sc_v2_relinquish_hq` | C；can_bid 参数 HQ=1–4，含原主办国卫冕例外；relinquish 仅本国实际持有 |
| HQ E08–10 选项 | `ffpa_sc_v2_can_bid_commit`, `ffpa_sc_v2_can_hq_choice` | `ffpa_sc_v2_bid_commit`, `ffpa_sc_v2_hq_choice` | C；E08 MODE=1加码/2条约方案/0保守，E09 MODE=1合作/2主导，E10 MODE=3补救/4移交。各事件保存当届/所属 HQ 上下文，过期无效 |
| 低息重建贷 | `ffpa_sc_v2_can_borrow` | `ffpa_sc_v2_borrow` | C；无参数，GDP 自动按第4节档位锁定；不能从按钮传金额 |
| 专项技术认证 | `ffpa_sc_v2_can_certify` | `ffpa_sc_v2_certify` | C；CATEGORY=1/2/3 |
| 复原专员团 | `ffpa_sc_v2_can_recover` | `ffpa_sc_v2_recover` | C |
| 多边商路护航 | `ffpa_sc_v2_can_escort` | `ffpa_sc_v2_escort` | C |
| 自主霸权 | `ffpa_sc_v2_can_hegemony`, `ffpa_sc_v2_can_end_hegemony` | `ffpa_sc_v2_declare_hegemony`, `ffpa_sc_v2_end_hegemony` | C；不得绕过五年锁；制裁态硬刚先离会（同次动作处理） |
| 制裁落槌应对 | `ffpa_sc_v2_can_sanction_response` | `ffpa_sc_v2_sanction_response` | C；MODE=1让步/2硬刚；让步不直接免除已通过的制裁 |
| 局势选边/投入 | `ffpa_sc_v2_can_choose_side`, `ffpa_sc_v2_can_contribute` | `ffpa_sc_v2_choose_side`, `ffpa_sc_v2_contribute` | C；CRISIS=hegemony/migration, SIDE=0/1/2（contribute 仅1/2），选边与资源投入分别校验并节流；当事国不许选自己对手阵营 |
| 崩盘挽救/解体 | `ffpa_sc_v2_can_rescue`, `ffpa_sc_v2_can_dissolve` | `ffpa_sc_v2_rescue`, `ffpa_sc_v2_dissolve` | C（仅有授权的当前主席/代理理事）；60月连低于15触发一次裁决，付真实代价且恢复至≥15方能中断；放弃、超时、无可救代表即解体 |
| 旧档安全清理/初始化 | — | `ffpa_sc_v2_purge_legacy`, `ffpa_sc_v2_initialize` | G；清理幂等、初始化不重置已有 2.0 状态 |
| 联合月脉冲、缓存刷新 | — | `ffpa_sc_v2_monthly`, `ffpa_sc_v2_refresh_country`, `ffpa_sc_v2_refresh_public` | G/C/G；后两者同步不推进时间，不重复创建 JE/发事件 |

跨文件 scripted_value（只读，1A 定义）：`ffpa_sc_v2_credibility_value`（G，0–100）；`ffpa_sc_v2_collapse_progress`（G，0–60）；`ffpa_sc_v2_loan_quote_tier`（C，1–6、无资格时0）；`ffpa_sc_v2_loan_quote_cash`、`ffpa_sc_v2_loan_quote_weekly`、`ffpa_sc_v2_loan_quote_dividend`（C，0或第4节数值）。其余 GUI 直接读取第1节缓存，不自行全图统计。内部 helper、AI 效用、财政价格、冷却及分支策略可由 1A 扩展，但不得改变以上枚举/ID。

原生操作对象命名：国家日志 `ffpa_sc_national`；决议 `ffpa_sc_v2_{found,join,leave,declare_hegemony,end_hegemony}_decision`；按钮 `ffpa_sc_v2_{endorse,withdraw_endorsement,vote_regular,vote_emergency,vote_bid,start_emergency,reform,relinquish_hq,borrow,certify,recover,escort,choose_side,contribute}_button`，具体参数型按钮如需多个实例按以上稳定基名加 `_<枚举值>`（负数用 against、0 neutral、正数 support；参数选择不能藏在只读 SGUI 中）。1A 在 JE 骨架挂实际实例，1B 不依赖未登记的按钮 ID。原生按钮/决议的 ID 同时是本地化基名，下划线 `_desc` 或原版对应后缀。

### 2.1 一次性条约：按轨、按轮，双向承诺原子结算

| 类型 | frozen treaty_article ID | 会期维护门控 | 本地化含义 |
|---|---|---|---|
| 常规赞成 | `ffpa_sc_pledge_support` | `ffpa_sc_ballot_open`，且议题1–8 | 承诺本轮赞成（常规） |
| 常规反对 | `ffpa_sc_pledge_against` | 同上 | 承诺本轮反对（常规） |
| HQ竞标 | `ffpa_sc_pledge_bid` | `ffpa_sc_ballot_open`，且议题9–12、买方仍为有效入围国 | 承诺支持总部竞标 |
| 紧急赞成 | `ffpa_sc_pledge_emergency_support` | `ffpa_sc_emergency_ballot_open` | 承诺本轮赞成（紧急） |
| 紧急反对 | `ffpa_sc_pledge_emergency_against` | 同上 | 承诺本轮反对（紧急） |

全部 `kind = directed`、卖方 source、买方 target、`maintenance_paid_by = target_country`。按本地 `common/treaty_articles/treaty_articles.md` 及 T&R 同构条款：维护条件 scope:source_country / target_country，签约 `scope:article_options.source_country`、`scope:article_options.target_country`；实际失效为引擎的 **next update**，并非当帧删除整个 treaty。1A 的配套入口：

- `ffpa_sc_v2_can_pledge = { TRACK = regular/emergency CHOICE = support/against/bid BUYER = <country> }`（C=卖方）；`ffpa_sc_v2_register_pledge` 同签名；`ffpa_sc_v2_unregister_pledge` 同签名（双方映射须以实际 article 方向处理）；`ffpa_sc_v2_refresh_pledges = { TRACK = regular/emergency }`（C）。
- 以有效的**卖家×买家×轨道×轮号**记录承诺（可按组用 country scope list，内部结构由1A定），禁止同一买家对同一卖家同轨同轮相反承诺；不能复制上游直接清掉整个国家 committed flag 的做法。撤回/失效只撤该对该轨该方向，不能清除另一买家的承诺或另一轨。若引擎回调无法可靠识别方向，按活跃条款重新生成缓存，不凭猜测删双方旗标。
- 同轨两个相反买方（HQ为两个不同候选）才导出强制中立；不可手动覆盖，有效票归0但 total 仍含其外交权重；同轨独向承诺覆盖自选票。常规紧急可同时具有不同立场。
- 结算先更新有效承诺并锁定计票 → 应用结果 → 取下**本轨**会期存在标记及本轮所有承诺/投票/候选缓存；另一轨不变。维护条件同时核对该轮有效报名/候选和双方承诺；新轮前确保旧条款已被引擎消费（至少一个维护更新窗口），避免旧条款复活。条款只应自动失效，不解除混合条约中的其他合法外交条款。
- AI 条款购买：仅理事/列强，常规前4个月、紧急三个月窗口内，差距≤25%，节流到1–2名摇摆方；AI 不给已知不可能的表决或无效候选报价。以上只是游戏引擎行为，Wave 3 仿真及实机分别验收。

## 3. 建筑、PM、修正与图标契约

四座独立于通用建筑的唯一总部共用**一个自有建筑组** `bg_ffpa_compact_hq`（parent_group=`bg_government`），不新增四个重复的组；每座各有独立 PMG。雇佣、商品消耗、竞标与失格门槛、三档 PM 数值详见设计 §5，不复制到本表。总部首都州生成/拆除需用实际 state 引用，非州区域；仅 CMF 总部所在地显示需 state_region。不改变现有建筑/原版 PM。

| HQ 序号 / building ID | PMG ID | PM1 / PM2 / PM3（精确 ID，顺序也是 PM 缓存值） | 新图标 DDS basename |
|---|---|---|---|
| 1 `building_ffpa_hq_recon_bank` | `pmg_ffpa_hq_recon_bank` | `pm_ffpa_bank_sovereign_credit` / `pm_ffpa_bank_capital_hub` / `pm_ffpa_bank_clearing_reserve` | `ffsc_building_hq_recon_bank` |
| 2 `building_ffpa_hq_academy` | `pmg_ffpa_hq_academy` | `pm_ffpa_academy_frontier` / `pm_ffpa_academy_applied` / `pm_ffpa_academy_open_net` | `ffsc_building_hq_academy` |
| 3 `building_ffpa_hq_health` | `pmg_ffpa_hq_health` | `pm_ffpa_health_recovery` / `pm_ffpa_health_resettlement` / `pm_ffpa_health_public_assim` | `ffsc_building_hq_health` |
| 4 `building_ffpa_hq_maritime` | `pmg_ffpa_hq_maritime` | `pm_ffpa_maritime_freeport` / `pm_ffpa_maritime_escort` / `pm_ffpa_maritime_arbitration` | `ffsc_building_hq_maritime` |

新图标 `gfx/interface/icons/ffsc_icons/<basename>.dds`（源 `../ffpa-art-src/ffpa-techres-firefall-setting-adapter/icons/<basename>.png`，600×600→150×150 RGBA）。运营加成走 PM workforce_scaled，开发银行三套 PM 只提供金融、投资池、公司、铸币/贸易吞吐，**没有 state_construction_mult 或其他建造效率加成**。仲裁庭 escort、arbitration 的额外权重为15%、25%，freeport 无额外权重；arbitration 执法制裁威力×1.30，再乘信誉档。数值作用域按设计，首都与全国同类项如明确规定可以叠加。

### 3.1 静态 modifier ID（1A 定义，1B 读取图标，1C 同基名本地化）

| ID／有限模板（每项完整键） | 含义/展开及显示 |
|---|---|
| `ffpa_sc_v2_member_{full,mid}_modifier` | 会员单层满档/七折，低档无；协定印章图标 |
| `ffpa_sc_v2_charter_{market,welfare,migration,security}_{left,right}_{aligned,opposed}_{full,mid}_modifier` | 轴线(4)×方向(2)×顺/逆(2)×信誉(2)，同一轴至多一个修正；无设计逆势数值的轴④right 可省略空修正、保留状态诊断；各轴用语义图标，国联化/立法豁免按规则移除 |
| `ffpa_sc_v2_reform_modifier`, `ffpa_sc_v2_observer_modifier` | 履约+15%通关/+15%速度/-20%停滞；E06 额外短期选项；不重复叠加同一顺风 |
| `ffpa_sc_v2_sanction_{full,mid}_{normal,enforced}_modifier` | 制裁四个变体（正常/仲裁庭执法；满/中公信），身份标记和持续期与数值修正分离 |
| `ffpa_sc_v2_hegemony_modifier` | 自主霸权姿态 |
| `ffpa_sc_v2_hq_{recon_bank,academy,health,maritime}_commitment_modifier` | 24月筹建费显示基名（如分档后加 `_1..6`，所有变体共用语义图标）；总部实体 PM 不是国家授予修正 |
| `ffpa_sc_v2_loan_repay_{1..6}_modifier`, `ffpa_sc_v2_loan_dividend_{1..6}_modifier` | 六档周还款/分红修正的公开基名；分红多笔精确叠加办法见第4节 |
| `ffpa_sc_v2_certify_{production,society,military}_modifier`, `ffpa_sc_v2_recovery_modifier`, `ffpa_sc_v2_escort_modifier` | 三类技术认证、复原专员团、商路护航（36月） |
| `ffpa_sc_v2_crisis_{hegemony,migration}_{left,right}_modifier` | 局势期间左右阵营修正，可按选项添加私有短期事件修正 |
| `ffpa_sc_v2_legacy_{order_maker,iron_order,great_migration,native_revival}_modifier` | 两局势四种十年历史遗产，本地化名称由1C |
| `ffpa_sc_v2_containment_{full,mid}_{normal,enforced}_modifier` | 霸权局势严厉遏制（96月），同一目标的联合制裁与严厉遏制不双重计费/重复权重惩罚 |

1B 顶栏使用国家当前有效修正/有效总部的同类语义标识去重，而非列出每个分档及每笔财政修正。多变体、本地化 tooltip 统一概念。事件独有临时政治代价由 1A/1B 先登记独立命名后添加（不可由1B另写 common/static_modifiers）；不要在 GUI 推演修正是否有效。

## 4. 六档静态重建低息贷

设计目标是一次性「可感知」现金、五年低息摊还（约108%），不是另外一套援助池。单位为游戏内 £，GDP 为年额。以现有 `ffpa_sc_aid_full_quote` 的 GDP/52 和约0.4%–0.6%年援助支出为规模参照，结合本地 Firefall 小地块国家至数亿经济体、设计权重的500万 GDP级距设六档；两个拜占庭资料的存档为二进制（已只读核对 1.15.3 头，未解码 GDP），**以下为待经济实机校准的确定初版梯度**。

| tier | 申请时 GDP（下界含、上界不含，正GDP） | 一次到账本金 | 每周偿本金 | 每周银行利息分红 | 每周合计还款 | 按260周合计还本付息 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | < 2,000,000 | 13,000 | 50 | 4 | 54 | 14,040 |
| 2 | 2,000,000–<10,000,000 | 65,000 | 250 | 20 | 270 | 70,200 |
| 3 | 10,000,000–<40,000,000 | 260,000 | 1,000 | 80 | 1,080 | 280,800 |
| 4 | 40,000,000–<120,000,000 | 780,000 | 3,000 | 240 | 3,240 | 842,400 |
| 5 | 120,000,000–<400,000,000 | 2,600,000 | 10,000 | 800 | 10,800 | 2,808,000 |
| 6 | ≥ 400,000,000 | 7,800,000 | 30,000 | 2,400 | 32,400 | 8,424,000 |

- 60 月期限（游戏日历约260–261周），申请时固定档位，GDP后续波动不改金额。C借款者 `add_treasury = <本金>`；还款 modifier 用已核验 `country_expenses_add = <每周合计还款>`；银行分红用 `country_minting_add = <每周利息>`（财政收入显示，绝非建造加速）；不对任何金额用动态 modifier multiplier。
- 1A 维护逐借款国单笔账务（档位/收款方/月数），同档多借款不得后一次覆盖前一次。若不能证明同 ID 原生 modifier 实例独立堆叠与到期，按每个收款国各档在贷笔数生成固定金额的二进制份额修正 `ffpa_sc_v2_loan_dividend_{tier}_n{1,2,4,8,...}_modifier`（只到实际可支持的国家数上界，金额=表中分红×份额；每份额单独 ID、绝不使用 multiplier；只在笔数变化时刷新）。所有份额共同语义 tooltip；没有贷款即无对应分红。验收多人同档重叠、错期到期、迁址、退会、崩盘后的净额。
- 借款端不允许同一未完贷款再发放，冷却≥60月，非违约且有基本偿付能力（1A 可基于现有净固定收入、储备与 GDP 判定，向用户展示原因）。不因离会、国联化或总部移交注销尚未到期债务；银行破产/迁址不回写本金。1A 不得把这六档实现成建设效率补贴。

## 5. 事件、资源及调用时机

事件 namespace `ffpa_sc`；旧 .1–.6 退役，不复用编号。事件定义 1B 独占，1A 在实际状态变更处触发。事件根为受影响国家；保存对应轮/局势/总部 context（不持有跨事件临时 scope），事件触发时的标量通过 `save_scope_value_as`、对象通过 `save_scope_as`，命名如下，不依赖会后可能被下一轮覆盖的全局最后结果：

- `scope:ffpa_sc_event_round`（届号/紧急轮号）、`scope:ffpa_sc_event_motion`（议题）、`scope:ffpa_sc_event_result`（-1/+1）、`scope:ffpa_sc_event_axis`（轴序）、`scope:ffpa_sc_event_hq`（总部编号）、`scope:ffpa_sc_event_target`（country）、`scope:ffpa_sc_event_crisis`（1/2）、`scope:ffpa_sc_event_crisis_serial`（局势轮次）。E01/E16 还使用 `scope:ffpa_sc_event_epoch`（见下）；用于判断陈旧选项并生成文本。不存在的 payload 不读。事件实例必须检查轮/目标仍有效，重复/过期事件不可再次应用机制。
- 补充 G: `ffpa_sc_epoch` 单调递增的建会代数，从1起，解体后保留；E01/E16 与总部结算事件带 epoch。调用前 snapshot，无副作用的 UI 直接用当前状态。
- 标题/正文/风味键统一 `ffpa_sc.<id>.t/.d/.f`，选项 `ffpa_sc.<id>.a/.b/.c/.d_option`（额外分支后缀由1B登记给1C）；原版事件窗口不得以普通图标 DDS 当超事件场景图。表中图像 basename 前缀 `gfx/event_pictures/ffsc/`，后缀 `.dds`；图标前缀 `gfx/interface/icons/ffsc_icons/`。事件特有国内选项的成本/AI 权重/叙事由1B与1A协作，不直接写公信力、计票及总部字段。

| 事件 ID | 触发点/对象 | 关键共享调用与 payload | 窗口/场景 |
|---|---|---|---|
| E01 `ffpa_sc.101` | 成立后给合资格非会员一次邀请 | join / declare_hegemony / 暂观；epoch | **超** `ffsc_scene_compact_founding_milestone` |
| E02 `ffpa_sc.102` | 有实际常规议题开议，当前选民 | vote(regular) 或 vote_bid、暂观；round,motion | 默认 `ffsc_scene_compact_assembly_event` |
| E03 `ffpa_sc.103` | 宪章结果，仅直接获益/受损会员 | reform / leave / 国内响应；round,motion,result,axis | 默认 `ffsc_scene_compact_assembly_event` |
| E04 `ffpa_sc.104` | 经贸轴转向受影响国 | 国内资本/统筹/折中选项（不自行修改宪章）；axis=1 | 默认 `ffsc_scene_compact_assembly_event` |
| E05 `ffpa_sc.105` | 民生轴转向受影响国 | 国内劳工/工业选项；axis=2 | 默认 `ffsc_scene_compact_assembly_event` |
| E06 `ffpa_sc.106` | 逆势国启动契合法律，节流一次 | reform_observer / 婉拒；axis | 默认 `ffsc_scene_compact_assembly_event`；图标 compact_assembly |
| E07 `ffpa_sc.107` | 迁徙轴转向受影响国 | 国内文化/移民路线选项；axis=3 | 默认 `ffsc_scene_compact_assembly_event` |
| E08 `ffpa_sc.108` | 总部竞标中盘候选国 | bid_commit MODE1/2/0；round,hq | 默认 `ffsc_scene_compact_assembly_event` |
| E09 `ffpa_sc.109` | 总部已创建胜者 | hq_choice MODE1/2；epoch,round,hq | 默认 `ffsc_scene_compact_assembly_event`；对应新HQ图标 |
| E10 `ffpa_sc.110` | 总部资格恶化预警/失格通知，主办国 | hq_choice MODE3/4；epoch,hq；硬失格不能延误拆楼 | 默认 `ffsc_scene_compact_assembly_event`；图标 active_task |
| E11 `ffpa_sc.111` | 联合制裁通过后目标国 | sanction_response MODE1/2；target,round | 默认 `ffsc_scene_compact_assembly_event` |
| E12 `ffpa_sc.112` | 局势①爆发，会员及主要当事国 | choose_side hegemony + 可选 contribute；crisis,serial,target | **超** `ffsc_scene_crisis_hegemony_milestone` |
| E13 `ffpa_sc.113` | 局势①结算，受影响国 | 国内时代余震；crisis,serial,result | 默认 `ffsc_scene_crisis_hegemony_event` |
| E14 `ffpa_sc.114` | 局势②爆发，会员 | choose_side migration + 可选 contribute；crisis,serial | **超** `ffsc_scene_crisis_migration_milestone` |
| E15 `ffpa_sc.115` | 局势②结算，受影响国 | 国内人口与文化政策余震；crisis,serial,result | 默认 `ffsc_scene_crisis_migration_event` |
| E16 `ffpa_sc.116` | 连续60月<15，授权理事/主席一次裁决 | rescue / dissolve；epoch；超时默认 dissolve | **超** `ffsc_scene_compact_founding_milestone` |

E02/E03 等绝不使用超事件。4 个超事件 ID 固定，对有冷却/可重建的局势按实际新一轮触发一次，不连续广播给同一国；常规开议/落槌绝不触发超事件。紧急投票通过原生按钮/条款交互，E11 只发受制裁方。事件不应仅有单按钮知悉、无生效选项的空窗；E04–07 叙事可以使用1C/1B共同确认的原版合法视频或同尺寸已有场景替代默认表中图像，禁止新增未经登记的依赖。

### 5.1 图像与 FMOD 接口（1C 落盘，1B 引用）

- 复用现有 3 件场景成品、7 件 `ffsc_icon_*` 和 1 件 JE 横幅（规格口径「10件」中完整路径实际共11件；不删除、不重绘）。横幅 `gfx/interface/illustrations/journal/ffsc_je_group_illu_reconstruction_compact.dds`；图标名 `ffsc_icon_{active_task,compact_assembly,compact_seal,education_exchange,public_works_compact,technical_aid,trade_corridor_compact}.dds`。旧 assembly_milestone 保留，可作美术参考；新常规窗口不引用超事件裁切。
- 新母图 `scenes/ffsc_scene_crisis_{hegemony,migration}.png`，两张 2560×1440；各生成 `gfx/event_pictures/ffsc/ffsc_scene_crisis_{hegemony,migration}_{milestone,event}.dds`，milestone 1280×800，event 1700×1200。1C 在 `scripts/ffpa_art_crops.json` 重新绑定新事件 .101/.102 等实际使用关系（旧 .1/.2/.3 不再活跃），4 HQ 图标 150×150、源透明不带文字。
- 四个超事件使用 `gui_window = event_window_superevent_modern`、`on_created_soundeffect = "event:/SFX/UI/Alerts/event_appear"`（原版现用）、`on_opened_soundeffect` 音频接口，初版路径如下；**最终若有可装载自定义银行，以1C提供的真实 GUID/事件路径替换，不得先写未封包占位路径**。下表 fallback 均在原版 `sound/GUIDs.txt` 中确有其名，仍须实机验证播放、响度及不冲突。自定义音频仅在用户明确的本轮资产范围内制作，不因音频工具限制改变事件上限。

| 事件 | 母带/授权源 basename（`../ffpa-art-src/ffpa-techres-firefall-setting-adapter/audio/`） | fallback FMOD event 路径 |
|---|---|---|
| .101 | `ffsc_music_founding` | `event:/MUSIC/Stingers/events/political` |
| .112 | `ffsc_music_hegemony` | `event:/MUSIC/Stingers/events/dramatic` |
| .114 | `ffsc_music_migration` | `event:/MUSIC/Stingers/events/civil` |
| .116 | `ffsc_music_dissolution` | `event:/MUSIC/Stingers/events/sadness` |

## 6. CMF 与表现层生命周期契约（1.68.1）

| 对象 | 冻结 ID / 引用 | 实现边界 |
|---|---|---|
| 公共组织 JE | `ffpa_sc_cmf_organization`；G: `ffpa_sc_v2_public_ref`；group `je_group_ffpa_sc_cmf`（沿用） | contextless 单例，成立注册、解体失效并安全清引用，重建按需创建；三标签只读 |
| 本国 JE | `ffpa_sc_national`；C: `ffpa_sc_v2_national_ref` | 每国最多一个，仅合资格会员/受影响需要时显示；旧 JE 实例不继承旧 widget |
| 局势 JEs | `ffpa_sc_cmf_crisis_hegemony`, `ffpa_sc_cmf_crisis_migration`；G ref 见 1.5；group `je_group_global_international_situations` | 两个不同 contextless JE，仅各自 active 时存在；结束及时 invalid/清 ref，不清除其他 CMF 局势 |
| public/native progress bars | `ffpa_sc_v2_credibility_bar`, `ffpa_sc_v2_collapse_bar`（第二个仅危机区可见） | 1B 定义 `common/scripted_progress_bars` 绑定第2节数值；不覆盖 CMF 原生进度容器，不挂自定义 `com_custom_widget_container_scripted_progress_bars` |
| Public widgets | `ffpa_sc_cmf_organization_widget`, `ffpa_sc_cmf_details_widget`（沿用） | `gui/ffpa_compact_cmf.gui` / `gui/ffpa_compact_cmf_details.gui`；1B 布局三标签与最多固定5/10个 scope slots |
| National widgets | `ffpa_sc_v2_national_header_widget`, `ffpa_sc_v2_national_crisis_widget` | `gui/ffpa_compact_cmf.gui`，分别挂 `custom_widget_container_je_icon`（120px横幅、35px去重图标、空态隐藏底框）与 `custom_widget_container_4`（健康态零高度） |

本地已核验公开接口的调用协议（不是另发明的 CMF 数据模型）：

- 组织注册：`com_add_journal_group_to_interorg_list_and_hide_from_journal = { name = je_group_ffpa_sc_cmf }`、`com_activate_interorg_sidebar = yes`、`com_add_interorg_journal_entry = { type = ffpa_sc_cmf_organization }`；Firefall 可能缺 CMF 原始 history 注册，沿用现有 `custom_button_list_flag` 中 `flag:com_international_organizations_sgui` 的存在检查及幂等添加；其他 Mod 注册项不清。不能靠旧 `ffpa_sc_cmf_organization_created` 标志判断引用仍有效。
- 组织 J scope：`com_interorg_leader_var`=主席 country，`com_interorg_chair_var`=其 ruler character（无元首则删），`com_set_international_organization_headquaters_effect = { state_region = <首都州区域scope> }`（CMF 原代码拼写 headquaters），`com_hide_all_journal_elements_for_interorg_effect = yes` 隐藏默认杂项。主席换人/首都变更由1A刷新，不允许 GUI 侧写。
- 局势：`com_add_journal_group_to_situations_list = { name = je_group_global_international_situations }` 仅缺项时执行，使用原生 `add_contextless_journal_entry` 创建，J immediate `com_hide_all_journal_elements_for_situation_effect = yes` + `com_situation_start_date_today_effect = yes`。widget 原型来自 `gui/com_journal_injects/situation_widgets.gui` / `widget_com_international_situation`。J scope 两角色 `com_set_situation_left_character = { character = <ruler> }`、right 同理，左右标题 `com_set_situation_{left,right}_title = { title = <loc_key> }`，缺失角色/标题可调用匹配 `com_remove_situation_{left,right}_{character,title}`。
- 局势两极图：`com_set_situation_illustration_background_effect = { texture = <ig_trait_ID> }`（它实际存 ig_trait 引用，**不能把 DDS 路径传给 texture 参数**）；如该方式与1C图像直读布局不合适，1B在自有 GUI 绑定 DDS，不必新增 IG trait 定义。J scope 原生 indexed progress：`com_set_indexed_situation_phase_progress_details_effect = { index = 1 next_phase_name = <loc> next_phase_icon = <flag> progress_value = <缓存> min_value = 0 max_value = 100 factors = <loc> }`；第二条 index=2；更新 `com_update_indexed_situation_phase_progress_effect = { index = 1 progress_value = <缓存> }`；结束可 `com_remove_indexed_situation_phase_progress_details_effect = { index = 1 }` 同理2。1A 用唯一月脉冲刷新 J，1B 依第1.5缓存渲染；需要额外 phase/结局预览时在本地 definitions 查参数并登记所需 loc key。
- 1A 独占 JE 与 CMF 状态初始化/失效 effect，1B 提供 progress bar / read-only UI 定义和 Wave2 widget 挂接，不在 GUI/SGUI/自定义本地化执行这些 effect。注册后无副作用显示的 `scripted_gui` scope=country 或 journal entry 按现有先例核对，GUI 不调用带写入的脚本、不盲读不存在的 country/JE，也不建新的投票时钟。

## 7. 旧档退役与兼容（原仓库考古清单）

清理源自 `common/scripted_effects/{ffpa_survivor_compact,ffpa_compact_agenda,ffpa_compact_aid_pools,ffpa_compact_aid_integration,ffpa_compact_migration,ffpa_compact_cmf}.txt`、旧日志、GUI、静态修正及本地化。用 `ffpa_sc_v2_purge_legacy` 在首次全局初始化/月脉冲先清旧、后建新，再置 `ffpa_sc_v2_schema`；定义与保存清理并行，不能只删文件丢下旧激活修正。先停旧调度、关闭旧票/注册；旧国/上游身份仅作候选快照，按2.0成立/资格和加入规则重评估。若尚不具成立条件则不提前成立。已存在核条约不主动改动、解除或重置锁定；老会员兼容识别仍由下述接口。

### 7.1 原样保留

| 对象 | 处理原因 |
|---|---|
| `ztr_is_un_member = { ffpa_sc_member = yes }` | T&R 原版 `common/treaty_articles/ztr_pause_nuclear_weapons_development.txt`、`ztr_nuclear_de_escalation_treaty.txt` 及上游其他脚本引用；不复活旧 ONU 修正 |
| `ffpa_sc_eligible`、`ffpa_sc_member`、`ffpa_sc_operational` | 保留符号，按2.0语义；`ffpa_sc_membership` 与 `ffpa_sc_founded` 是需先重估再重建的同名状态键 |
| `ztr_un_institution_iaea` 以及上游 IAEA / 核项目、已签核条约相关键 | 核条约可能还检查 IAEA 状态；本卡不把它当协定机制，不删除/改设，不回滚核条约 |
| `ztr_decolonization_age_active = { always = no }` 与既有 `ztr_un_compliance_triggers.txt` false overrides | 保持历史屏蔽及已退役的干涉/强制履约不复活 |
| 原 T&R 兼容墓碑 | `common/decisions/ztr_{un,decolonization}_decisions.txt`、`common/journal_entries/ztr_je_{un,un_institutions,decolonization}.txt`、`common/scripted_buttons/ztr_{un,imf}_buttons.txt`、`common/script_values/ztr_decolonization_values.txt`、`common/scripted_effects/ztr_un_{scripts,institutions_scripts,law_opinion_functions}.txt`、`common/treaty_articles/ztr_un_vote_commitment.txt` 中现存退役定义全部保留（原版触发器/空 effect/隐藏条款）。不删除 override 使上游 UN 恢复；已有 ztr 事件墓碑亦保留 |
| 其他模块 | 14科技、人口恢复、历史屏蔽、非协定 CMF/Firefall 功能、既有法律/建筑/领土；`common/on_actions/00_code_on_actions.txt` 历史适配保持原样，不恢复上游整表 |

尤其不能全局清理 `ztr_*`、`com_*` 或历史事件键：例如历史屏蔽独立使用的 `house_bonaparte` 不属于旧协定。核条约仍检查身份/可能检查 IAEA，仅静态证据，实机签约锁定不在本卡验收。

### 7.2 必须清理的旧运行变量（有限展开，均前缀 ffpa_sc_）

| Scope | 后缀（显式列举；各项逗号分隔） |
|---|---|
| G schema/旧议会 | `schema_1`, `membership_schema_2`, `agenda_schema_1`, `founded`(快照后重建), `against`, `support`, `electorate`, `cooldown`, `last_result`, `last_vote`, `months_left`, `occupied_seats`, `pending`, `quorum_support`, `seats_reviewed`, `vote`, `agenda_best_support`, `agenda_members`, `agenda_threshold`, `motion_{1..8}_support` |
| G 协议/援助 | `education_open`, `trade_open`, `works_open`, `aid_distribution_remainder`, `aid_distribution_total`, `aid_distribution_weight_total`, `aid_{pool}_{months,phase,providers,recipients,result,strength,total}` |
| G 旧CMF引用 | `cmf_organization_created`, `cmf_public_ref`（先记录/失效旧 JE，勿使重复实例） |
| C 会员/议会 | `membership`(快照后重建), `cooperation_months`, `coordinator`, `agenda_choice`, `ai_rest`, `ballot_eligible`, `best_proposal`, `best_score`, `choice`, `proposer`, `seat_rest`, `seat_score`, `vote_score`, `willing` |
| C 旧协议/日志 | `education_joined`, `education_months_left`, `education_retry`, `education_served`, `education_window`, `trade_joined`, `trade_months_left`, `trade_retry`, `trade_served`, `trade_window`, `works_months_left`, `works_retry`, `works_window`, `reform_retry`, `task`, `cmf_overview_ref` |
| C 援助 | `aid_alternative`, `aid_annual_rate`, `aid_applied_strength`, `aid_distribution_weight`, `aid_kind`, `aid_paid_fee`, `aid_quote`, `aid_reduced`, `aid_review_offered`, `aid_reviewed`, `aid_strength`, `aid_{pool}_{provider,income,paid_income}` |

`{pool}` = education,talent,production,society,military；例如 `ffpa_sc_aid_military_recipients` 是全局键，`ffpa_sc_aid_military_paid_income` 是国家键。模板来自旧脚本 `$POOL$` 真实调用，而不是按前缀猜测；短期 scope `ffpa_sc_aid_recipient`、`ffpa_sc_aid_provider` 等只属旧调用上下文，不继承给新事件。

T&R schema1 的既有清理需在来自更老存档时仍有效：G `ztr_global_decolonization_pressure_var`, `ztr_un_button_opened`, `ztr_un_law_{member_selection,veto_right,voting_model}`, `ztr_un_vote_{active,against_count,against_percent,cd,in_progress,months_remaining,neutral_count,neutral_percent,proposal,subject,support_count,support_percent,total_count}`；C `ztr_un_vote_{choice_against,choice_neutral,choice_support,eligible,proposer,weight,committed}`, `ztr_decolonization_pressure_var`。G `ztr_un_hr_{children_rights,decolonization,slavery,women_rights}`, `ztr_un_institution_{icc,imf,unesco,wto}` 继续明确置0，防止遗留上游条件；`un_founded_var` 只用于旧状态识别，不为2.0主动设置/激活联合国，不盲删可能的外部标记。IAEA 明确保留。

### 7.3 旧修正、JE、定义入口

- 旧 28 个国家修正完整集合（均 `ffpa_sc_` 前缀）：`membership_{1,2,3}_modifier`, `coordinator_modifier`, `education_modifier`, `trade_modifier`, `works_modifier`, `aid_fee_modifier`, `aid_{pool}_{benefit,provider,income}_modifier`, `aid_{pool}_benefit_modifier_alternative`。对存档所有国家逐项 remove（包括非会员），不返还过去付款、不恢复法律等。T&R 老迁移的32个修正按下列清单清理；旧 `ztr_onu_member`、`ztr_onu_permanent_member` 一律移除，先读出旧身份。保留必要墓碑直到验证旧档安全清理，不能删除定义后仍引用孤儿 modifier。
- T&R 旧国家修正（30项）：`{extreme,big,medium,small,tiny}_imf_help_modifier`；`imf_{austerity_accepted,brain_drain,development_plan,emigration_restriction,foreign_investment,foreign_scholarships,joint_venture,media_literacy,modernization_commitment,modernization_research_bonus,nationalization,partial_austerity,political_cooperation,political_repression,public_consultation,religious_education,rural_schools,scholarship_fund,technical_mission}_modifier`；`ztr_{icc_investigation,icc_member,unesco_member,wto_member}_modifier`；`ztr_onu_member`, `ztr_onu_permanent_member`。另在每个 interest group scope 清理 `imf_ig_cooperation_modifier`, `imf_ig_repression_modifier`（2项）。全部32个定义在本机合并栈实存；不触及核计划/核条约修正。
- JE：`ffpa_sc_overview`、`ffpa_sc_task_journal` 静默 invalid/outcome，旧 `ffpa_sc_cmf_organization` 旧实例无 2.0 immediate 时需清/重建（公共 ID 沿用，防重复）。对原 T&R `ztr_je_un*`、IMF、decolonization 的原有 disabled definitions 保持现状；不得弹旧结算奖励或恢复长期任务。CMF 旧实例的 `com_hide_scripted_buttons` 等本地 flags 随实例清理；共享 `custom_button_list_flag` 与 `com_international_organization_journal_groups` 只保留/重建自己注册项，不清整个列表，更不清全局 `com_international_organization_panel_active`。
- 旧事件 `ffpa_sc.1`–`.6`，旧 pending events 出现时静默无机制作废；取消旧玩家投票 UI/五援助注册。删除或失活旧 `ffpa_sc_aid_*`、`ffpa_sc_motion_{1..8}_*`、`ffpa_sc_agenda_*`、教育/贸易/公共工程专属旧入口；核查所有 caller，不能只删旧定义。旧 `ffpa_sc_monthly`、`ffpa_sc_ensure_initialized`、`ffpa_sc_refresh`、`ffpa_sc_cmf_initialize`、`ffpa_sc_cmf_bind_overview`、旧 join/leave/vote/select_seats/AI/改革脚本和 `ffpa_sc_aid_war_refresh` 旧调度全部换到2.0，不与新脉冲并跑。原始定义全表由现有专属文件可直接枚举，不全仓前缀删除，兼容墓碑见7.1。
- 旧决议 `ffpa_sc_{found,join,leave,volunteer,resign}_decision` 退役/换新；旧 buttons 14个基础 +11个援助按钮，旧 script_values、旧14个 CMF filter SGUIs、旧29个自定义 loc 入口、旧本地化键按专属文件引用核对后移除/换新（保留 14科技/历史/通用文字）。原版 AI 策略仅精准移除旧协定额外组，不覆盖其他 Firefall AI。
- 迁移检测覆盖旧 schema 已完成、五池未开始/活跃、旧 UI 已注册，以及直接 T&R UN 旧存档；重跑、读档、解体后重建均不得重复迁移。保留旧墓碑/迁移术语所需本地化键直至安全通过验证，其他旧叙事键由1C删除。

## 8. 本地实查清单与 Wave 3 门禁

本卡已只读核查下列定义位置，所有原版 modifier/law/tech/goods 以合并栈当前文件为准。数字仍以设计为准；语法存在与实际效果、运行期 UI、FMOD 播放是不同验收层级。

| 查询项 | 相对本地数据位置与已找到的内容 |
|---|---|
| 原版 modifier | `game/common/modifier_type_definitions/{00_modifier_types,01_building_modifier_types,06_country_modifier_types,99_todo_sort_into_other_files}.txt`：规格中引用的57个唯一 modifier ID 均有定义，包括 `state_capitalists_investment_pool_efficiency_mult`, `country_government_dividends_reinvestment_add`, `country_weekly_innovation_max_add`, `country_law_enactment_success_add`, `country_law_enactment_speed_mult`, `country_law_enactment_stall_mult`；新增认证 `country_society_tech_research_speed_mult`、定额财政 `country_expenses_add`、`country_minting_add` 均有定义 |
| 法律 | `game/common/laws/{01_trade_policy,01_economic_system,02_slavery,02_childrens_rights,01_health_system,02_labor_rights,02_welfare,02_migration,00_citizenship,00_army_model}.txt`：规格全部30项 law ID 存在；奴隶制另有 `law_colonial_slavery`、`law_debt_slavery`、`law_slave_trade`、`law_legacy_slavery`，使用非 `law_slavery_banned` 的反判定；Firefall/T&R 变体用 has_law_or_variant |
| 科技 | `game/common/technology/technologies/30_society.txt`：`central_banking`, `feminism`, `international_exchange_standards`；T&R、Firefall `common/technology/technologies/ztr_new_society.txt` 与本仓库 `zzzz_ffpa_techres_firefall_society.txt` 有 `international_organizations`；中档开局5国、高档7国（wak/wfi/wgl/why/wis/wmg/wmn/wnz/wpt/wpx/wts/wuy），在 Firefall `common/history/countries/*.txt` 与 `common/scripted_effects/tff_country_techs.txt` 匹配，均含该科技；禁止改科技定义 |
| 商品/建筑/机构/人口类型 | `game/common/goods/00_goods.txt`：paper、services、telephones、merchant_marine；`common/buildings/{07_government,11_private_infrastructure}.txt`：building_university、building_port、building_trade_center；`common/institutions/00_institutions.txt`：institution_health_system；`common/pop_types/{bureaucrats,clerks,capitalists,academics}.txt`；`common/country_ranks/00_country_ranks.txt`：great_power,major_power,minor_power,unrecognized_major_power |
| 脚本先例 | 原版 `common/customizable_localization/ip3_custom_loc.txt` 使用 `techs_researched`；`common/on_actions/00_code_on_actions.txt` 使用 `currently_enacting_law.type`；本仓库旧 triggers 使用 `institution_investment_level = { institution = institution_schools value >= 1 }`（医疗同一接口），原版 `common/scripted_effects/00_sepoy_mutiny_scripted_effects.txt` 使用 remove_building，`common/scripted_buttons/poland_buttons.txt` 使用 create_building，`events/brazil/cristo_redentor.txt` 使用数值 add_treasury |
| 条约维护、国际局势、公共页 | 原版 `common/treaty_articles/treaty_articles.md`；T&R `common/treaty_articles/ztr_un_vote_commitment.txt`；CMF `common/scripted_effects/com_international_{organization,situation}_effects.txt`、`common/journal_entries/com_international_{organization,situation}.txt`、`common/journal_entry_groups/0_com_journal_entry_groups.txt` 与第6节 GUI/source consumers；CMF `gui/com_gui_journal_entry.gui` 实有两 widget slot、原生进度容器；CMF `gui/com_event_windows` 下的超事件窗口 |
| 视听 | 本仓库 `gfx/event_pictures/ffsc/` 与 `gfx/interface/`、`scripts/ffpa_art_crops.json`；原版 `sound/GUIDs.txt` 4 个 fallback event；原版事件与 CMF `events/iberia_events/regency_events.txt` 的 on_opened_soundeffect 现成示例 |

本卡文本核验范围：旧运行变量模板实际展开后 G=70、C=56，与旧脚本引用集合双向一致；28个旧自有 modifier、32个旧 T&R 迁移 modifier 已全部登记，设计57项与本卡新增3项原版 modifier、设计30项与补充4项 law、4 tech、4 goods、3原版 building、2 institution、4 pop_type、4 rank、20 CMF effect 以及旧图标/场景/音频 GUID 源均实查。新定义仅为冻结接口，不冒充现有脚本。

**并行合流门禁**：三方以本表做同一 ID 及定位，不引入同名不同 scope；1A/1B 通报任何新公开 effect/trigger/modifier/事件选项给1C，中英成对登记且 UTF-8 BOM；1B 条件文本全隐藏变量、带自然语义 tooltip；1C 资源路径对大小写及裁切，更新旧 art checker/manifest 的事件集合（1A 不在1C写入 manifest 时同时编辑）。如有 ID 或玩法语义变更，先经主控确认再更新契约并通知三方；本轮不让各 Agent 自行改接口。

**Wave 3 最小专项验证**：22/3及连续12月兜底、附庸权重和席位空缺、42+3月双轨重叠及两轨清理隔离、同轨双买方强制中立及单方撤约、35%分母、信誉35/70/15边界和60月解体、立法豁免、4楼/12PM/一国一楼/96月保护/失首都拆楼、6档金额与同档同收款国多笔独立到期、两个局势放宽或正常触发/各自结局、旧档重复清理与核条约身份；括号、重复顶层键、所有外部 ID、双语 BOM、零裸变量、DDS、check_history、git diff --check。以上是后续验收目标，不代表本卡已执行或存在新运行脚本；禁止本机启动游戏，实机签约维护、财政周结算、雇佣/PM、GUI 帧率、FMOD 播放需玩家运行后核验。
