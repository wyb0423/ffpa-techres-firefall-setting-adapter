# 幸存者协定 2.0（Survivor's Compact Rework）总设计规格书

- **日期**：2026-12-08
- **适用仓库**：`ffpa-techres-firefall-setting-adapter`（`com.wyb.ffpa-techres-firefall-setting-adapter`）
- **目标运行栈**：Victoria 3 `1.15.*`（核对 `1.15.3`）、`[1.15] Community Mod Framework`（核对 `1.68.1`）、`[1.15] Tech & Res`、`2050: The Fire Falls`、`2050 Firefall — Victoria 3 1.15 Compatibility`
- **参考范式**：吸收 `2050-firefall-myflavor` 的核心玩法哲学（[flavor-design-toolkit.md](../../../2050-firefall-myflavor/docs/flavor-design-toolkit.md)）、统一文风（[agent-style-guide.md](../../../2050-firefall-myflavor/docs/agent-style-guide.md)）与 12-05 日志表现层/零裸变量/事件窗口收口规约（[2026-12-05 规约](../../../2050-firefall-myflavor/docs/superpowers/specs/2026-12-05-je-ui-and-event-window-standard-design.md)），**但不引入对 `2050-firefall-myflavor` 的硬依赖**（全仓仅使用 Victoria 3 原版深色富文本标签与 CMF 公开接口）。
- **状态**：头脑风暴与 6 轮深度访谈定稿（Design Tree 前沿清空）；作为后续分阶段实施的唯一设计基准。本文正式替代旧版 `2026-09-07` / `09-08` / `09-09` 的幸存者协定机制文档。

---

## 0. 核心设计卡（为什么重做）

### 0.1 旧版（0.3.0）四大体验病灶

1. **存在感极弱**：过度去政治化、无强制力、无赢家与输家、无利益集团反应；甚至协调国多付 `-5%` 影响力却毫无实权。
2. **收益鸡肋**：会员三档给 `+2% / +4% / +6%` 创新产出（不加创新上限），基础协议捆绑令人厌烦的抵消型 debuff，五个援助资金池本质是换皮的“付钱买 3 年限时数值包”。
3. **伪互动与按钮膨胀**：22 个杂乱日志按钮，6 个事件里 4 个是单按钮“知悉”通告，玩家与地图上其他国家之间几乎没有真实外交交易。
4. **高频打卡疲劳**：休会 9 个月 + 表决 3 个月 = 每 12 个月循环表决一次，且每次开议弹出超事件（`superevent`），缺乏时代起伏。

### 0.2 幸存者协定 2.0 设计卡

- **一句话玩家幻想**：在核战与大崩溃后的多极新世界里，亲手争夺或改写全球秩序规则——用外交权重与条约交易左右 3.5 年一届的全球宪章，在首都竞建独一无二的国际机构总部，并在秩序裂变与跨洲迁徙风暴中决定是成为“新秩序的缔造者”，还是亲手把它砸成一纸空文的“修正主义霸权”。
- **核心矛盾**：**多边秩序红利与主权/路线自由之间的永恒张力**——协定越有公信力，宪章红利、机构特权与国际制裁就越强，但逆势国家的制度摩擦与大国承担的霸权责任也越沉重；每一届全会、每一次总部竞标、每一场危机都会明确制造**赢家与输家**。
- **彻底抛弃的旧设计**：
  - 废除 5 个同质化援助资金池（教育/人才/生产/社会/军事池）、旧 3 项开关协议与 12 个月高频循环；
  - 废除无实权的“报名制协调国”；
  - 不依赖“全球变暖”（实测 Firefall 存档未启用）与“核武器”（玩家常开无核流程，保留 `ztr_is_un_member` 兼容识别即可，不将核武作为协定主轴）；
  - 不为旧版 0.3.0 幸存者协定存档变量做复杂平滑继承（旧档载入执行一次**安全清理旧状态 + 按 2.0 规则重新评估/初始化**）。
- **明确保留的本仓库既有模块**：
  - 14 项时代科技与人口恢复适配不变；
  - 2050 年后历史剧情屏蔽模块不变；
  - `ztr_is_un_member = { ffpa_sc_member = yes }` 对上游核条约的身份兼容接口保留；
  - 2026-12-06 批次已落盘的 10 件 `ffsc_*` 定制美术资产全面复用。

---

## 1. 成立时机与会员体量收口

### 1.1 基于 Firefall 实测开局数据的成立门槛

经核查本地 `2050: The Fire Falls` 开局脚本（`START_DATE = 2050.1.1`）：
- 全图开局共有 **12 个边陲/岛国政权**（`tff_tech_mid` 5 国 + `tff_tech_advanced` 7 国：`wak/wfi/wgl/why/wis/wmg/wmn/wnz/wpt/wpx/wts/wuy`）自带 `international_organizations`（Era 5）；
- 其余 **789 个大陆继承国** 为 `tff_tech_low`（133 项科技，尚缺前置 `feminism` 与 `international_exchange_standards`）。

为使协定既不在 2050 年开局第一天由边缘小国草率建立，又能自然落在 **开局 10–20 年（约 2060–2070）** 第一批大陆强国崛起进入 5 时代时水到渠成，采用**双重有机门槛（不写死年份）**：

1. 全球已研发 `international_organizations` 的合格独立国家总数 **≥ 22 国**（即在开局 12 国基础上，至少新增 10 个大陆重建国研发出该科技）；
2. 上述国家中，至少包含 **3 个主要列强或列强**（`country_rank >= rank_value:major_power`）。

**触发流程**：
- 满足门槛后，任何已研发 `international_organizations` 且位列**主要列强及以上**的合格国家均可点击决议「发起幸存者协定」；若达标满 12 个月仍无玩家发起，由全球威望最高的合格列强/主要列强 AI 发起；
- 成立时弹出 **超事件（`superevent`）**，向所有合格独立国家发送邀请（AI 按外交、政体与地区格局理性选择加入或暂观）；至少 2 个合格正式会员即进入正常运转。

### 1.2 会员资格与“百国噪声”收口

实机存档显示 Firefall 存在上百个碎片继承政权。2.0 采用**“宗主整合 + 焦点展示”**原则：

- **正式席位资格（`ffpa_sc_eligible`）**：独立（`is_subject = no`）、非分散政权（`NOT = { is_country_type = decentralized }`）、非革命/分裂临时政权、拥有首都。
- **附庸国处理**：附庸国不单列席位、不单独投票、不在公屏刷名单，其威望与 GDP 按 `50%` 折算进**宗主国的外交权重**；宗主国入会或退会时，附庸国同步受协定贸易/制裁大环境波及。
- **会员基础红利（告别旧版蚊子腿）**：
  - 正式合规会员享有清晰的**单层常驻会员身份**（随公信力三档缩放，取消繁琐的三阶段累计器）：
    - 满公信（`70–100`）：`country_tech_spread_mult = 0.15`、`country_diplomatic_play_maneuvers_add = 10`、`state_trade_capacity_mult = 0.10`、`country_influence_mult = -0.05`；
    - 中公信（`35–69`）：按约 `70%` 折算；
    - 国联化（`< 35`）：暂停会员基础红利与影响力占用。

---

## 2. 权力架构、外交权重与 5 席理事会

### 2.1 外交权重（Diplomatic Weight）

彻底告别“百个边缘小国淹没列强”的纯一国一票。每个正式会员的外交权重 `ffpa_sc_diplo_weight` 由全局单点脚本定期重算并缓存为国家变量（避免 UI 重复计算）：

$$\text{Diplomatic Weight} = \text{Base}(10) + \text{RankBonus} + \text{PrestigeTerm} + \text{GDPTerm} + \text{SubjectBlocTerm}$$

再乘以 **身份/总部/制裁系数**：

| 构成项 | 计算方式（均用原生可读量级，封顶防溢出） | 设计目的 |
|---|---|---|
| 基础主权席位 | `10` | 保证中小国联合起来仍有一定声量 |
| 国家等级加成 | 列强 `+40` / 主要列强 `+20` / 次要国家 `+8` / 未受认可列强 `+15` | 确立国际地位阶梯 |
| 威望项 | `min(prestige / 20, 120)` | 奖励外交、军事与文化成就 |
| GDP 规模项 | `min(gdp / 5000000, 120)`（每 500 万 GDP +1，上限 120） | 防止纯靠刷威望压过工业霸主 |
| 附庸与势力集团项 | 每拥有 1 个附庸 `+4`（上限 `+24`）；为势力集团领袖 `+20`，每多 1 名集团成员 `+3`（上限 `+18`） | 深度联动 V3 附庸与 Power Bloc |
| 总部与身份乘数 | 持有「航运与贸易仲裁庭总部」且启用对应 PM 时 `+15%`～`+25%`；正在遭受「协定联合制裁」时 `-50%` | 赋予总部执法杠杆与制裁失权感 |

### 2.2 5 席理事会与协定主席国

- **自动排座（告别旧版倒贴影响力的报名制）**：每届全会换届（每 3.5 年）及会员退会/解体时，自动取外交权重排名前 **5** 且未被制裁的正式会员组成**协定理事会**（`ffpa_sc_council_member`）；
- **协定主席国**：理事会第 **1** 名自动担任**协定主席国**，直接接入 CMF 原生 `com_interorg_leader_var`、`com_interorg_chair_var`（取其国家元首）与 `com_set_international_organization_headquaters_effect`（取其首都州区域）；
- **理事国实权（不收冤枉维护费）**：
  1. **直接立案权**：联署任意合格议案时免最低联署国数门槛；
  2. **紧急动议权**：独家拥有通过紧急通道发起「联合制裁」或「解除制裁」动议的资格；
  3. **竞标背书**：参与机构总部竞标时享有基础外交声望加分；
  4. **公信力连带责任**：理事国若高恶名破约、带头退会或触发霸权危机，对协定全球公信力造成的扣减为普通会员的 **2 倍**。

---

## 3. 慢节奏双轨日程与“一次性条约买支持”引擎

### 3.1 双轨日程（彻底终结 12 个月打卡循环）

| 轨道 | 周期节奏 | 允许审议的议题 | 上会遴选规则 |
|---|---|---|---|
| **常规全会** | 固定 **42 个月（3.5 年）** 一届：<br>**36 个月休会筹备** + **6 个月正式辩论与表决** | ① 将 4 条宪章轴线之一向某侧推进 1 步（或回中立）；<br>② 满足 8 年间隔（或空缺/失格）时，对 4 座实体机构总部之一发起**总部设立/迁址竞标**。 | 休会期每国可联署 1 项议题；休会结束时取**合格议题中支持外交权重总和最高者**上会（彻底防止海量小国把玩家/大国关心的重大议题挤掉）。 |
| **紧急动议** | 独立于 3.5 年常规周期：<br>**3 个月紧急辩论与表决** | 仅限对高恶名/破约国发起**「协定联合制裁」**，或提前**「解除既有制裁」**。 | 由任意未受制裁的理事国发起；发起国进入 **48 个月** 紧急提案冷却，同一时间全球最多进行 1 场紧急动议。 |

**表决通过条件**：辩论期满结算，支持方总外交权重 **严格大于** 反对方总外交权重，且支持方权重至少占全协定有效总权重的 **35%**（总部竞标则取 2–3 名入围候选国中支持权重最高者胜出，平票时威望高者胜）。

### 3.2 一次性“条约买支持”与“双向购买强制中立”（V3 `1.15` 原生 `treaty_articles`）

把维 3 原生“起草条约”界面打造成最核心、最低微操的外交博弈场：

1. **自动免微操基底**：同势力集团成员与高好感同盟（关系 `≥ 50` 且有同盟/防卫条约）在 AI 投票打分中**自带强正加权**，玩家无需为盟友重复签条约。
2. **仅在关键窗口开放**：只有当全会进入 **6 个月常规辩论期** 或 **3 个月紧急制裁期** 时，原版起草条约界面才显示协定定向条款（`kind = directed`，`source_country` = 出售票权的会员国，`target_country` = 购买票权的请求国，`maintenance_paid_by = target_country`）：
   - 常规宪章/制裁表决期开放：`ffpa_sc_pledge_support`（承诺本轮投赞成）、`ffpa_sc_pledge_against`（承诺本轮投反对）；
   - 总部竞标期开放：`ffpa_sc_pledge_bid`（承诺本轮支持 `target_country` 竞得总部）。
3. **一次性自动消耗（零垃圾长期条约）**：
   - 依托 Victoria 3 `1.15` 原生 `requirement_to_maintain = { trigger = { has_global_variable = ffpa_sc_ballot_open ... } }`（已验证与上游 `ztr_un_vote_commitment` 同构）；
   - 签字生效期间，受约国票权被锁定；**表决落槌结算瞬间，`ffpa_sc_ballot_open` 清除，引擎自动终止所有本轮表决条款**，无需玩家手动点“兑现”或“解约”。
4. **双向购买 → 强制中立（核心反制玩法）**：
   - 同一国家 X 在同一轮表决中，允许被立场相反的两个不同国家 A、B 分别购买表决条款（仅禁止同一购买方对 X 同时签赞成与反对，并禁止 X 自己卖票给与自己立场相同的重复项）；
   - 计票脚本检查国家 X 的有效承诺标记：
     - 仅持赞成承诺 → X 本轮强制计入**赞成**；
     - 仅持反对承诺 → X 本轮强制计入**反对**；
     - **同时持有赞成与反对承诺（或在总部竞标中同时被两位不同候选国买票）** → 触发**「外交抵消 · 强制中立」**：X 本轮强制计为**弃权中立（0 票重计入任一方）**，落槌后两份条款同步消耗！
   - 玩家战略价值：即便买不动敌对大国的铁杆盟友倒戈，也可精准花钱把它“冻成中立”，用极少操作量打赢关键票战。

---

## 4. 四大“维 3 原生循环”全球宪章轴线

每条轴线拥有 **3 个互斥档位**：`左侧路线 (-1)` ↔ `中立不干预 (0，默认开局状态)` ↔ `右侧路线 (+1)`。每次全会只能向一侧移动 1 步（从 `-1` 到 `+1` 须先经 `0` 中立过渡，避免一夜翻转带来违和感）。

所有宪章修正均按 **协定公信力三档** 缩放（下表数值为 `70–100` 满公信基准；`35–69` 为七折；`< 35` 暂停生效）。**所有 modifier ID 与 law ID 均已对照本地 V3 `1.15.3` 源码核验**。

### 4.1 轴①：经贸与重建资本（Market, Trade & Capital）

| 档位 | 顺势法律条件 | 逆势法律条件 | 顺势会员强力收益 | 逆势会员摩擦（未改革时） |
|---|---|---|---|---|
| **多边自由商路** (`-1`) | `law_free_trade` 或 `law_mercantilism` 或 `law_laissez_faire`（且非孤立主义） | `law_isolationism` 或 `law_command_economy` | `state_trade_capacity_mult = 0.25`<br>`state_import_advantage_mult = 0.20`<br>`state_export_advantage_mult = 0.20`<br>`country_company_throughput_bonus_add = 0.05`<br>`interest_group_ig_industrialists_approval_add = 2` | `state_import_advantage_mult = -0.15`<br>`state_export_advantage_mult = -0.15`<br>`interest_group_ig_industrialists_approval_add = -3` |
| **国家统筹与重建信贷** (`+1`) | `law_interventionism` 或 `law_command_economy` 或 `law_cooperative_ownership` | `law_laissez_faire` | `state_construction_mult = 0.15`<br>`country_loan_interest_rate_mult = -0.15`<br>`country_government_dividends_reinvestment_add = 0.10`<br>`interest_group_ig_trade_unions_approval_add = 2` | `state_capitalists_investment_pool_efficiency_mult = -0.15`<br>`interest_group_ig_industrialists_approval_add = -2`<br>`interest_group_ig_trade_unions_approval_add = -2` |

### 4.2 轴②：民生休养与工业冲刺（Pops, Welfare & Industry）

| 档位 | 顺势法律条件 | 逆势法律条件 | 顺势会员强力收益 | 逆势会员摩擦（未改革时） |
|---|---|---|---|---|
| **社会保障与人口休养** (`-1`) | `law_slavery_banned` 且非 `law_child_labor_allowed` 且非 `law_no_health_system` | 存在任意奴隶制，或 `law_child_labor_allowed`，或 `law_no_health_system` | `state_birth_rate_mult = 0.08`<br>`state_mortality_mult = -0.08`<br>`state_pop_qualifications_mult = 0.20`<br>`state_standard_of_living_add = 0.5`<br>`interest_group_ig_trade_unions_approval_add = 2` | `state_radicals_from_political_movements_mult = 0.20`<br>`country_diplomatic_reputation_add = -1`<br>`state_trade_capacity_mult = -0.10` |
| **战后超速工业化** (`+1`) | `law_no_workers_rights` 或 `law_regulatory_bodies` 或 `law_no_social_security` 或 `law_poor_laws` | `law_worker_protections` 且 (`law_wage_subsidies` 或 `law_old_age_pension`) | `building_group_bg_manufacturing_throughput_add = 0.12`<br>`building_group_bg_mining_throughput_add = 0.12`<br>`state_construction_mult = 0.10`<br>（全顺势国同步承受：`state_mortality_mult = 0.05`、`interest_group_ig_trade_unions_approval_add = -2`） | `country_bureaucracy_mult = -0.08`<br>`building_group_bg_manufacturing_throughput_add = -0.05`<br>`interest_group_ig_industrialists_approval_add = -3` |

### 4.3 轴③：迁徙、人才与文化秩序（Migration, Talent & Culture）

| 档位 | 顺势法律条件 | 逆势法律条件 | 顺势会员强力收益 | 逆势会员摩擦（未改革时） |
|---|---|---|---|---|
| **开放走廊与跨国聚才** (`-1`) | `law_no_migration_controls` 且 (`law_cultural_exclusion` 或 `law_multicultural`) | `law_closed_borders` 或 `law_ethnostate` 或 `law_national_supremacy` | `state_migration_pull_mult = 0.30`<br>`state_migration_quota_mult = 0.35`<br>`country_acceptance_no_shared_heritage_trait_add = 10`<br>`country_tech_spread_mult = 0.15`<br>`interest_group_ig_intelligentsia_approval_add = 2` | `state_pop_qualifications_mult = -0.15`<br>`country_tech_spread_mult = -0.10`<br>`interest_group_ig_intelligentsia_approval_add = -3` |
| **本土固本与文化主权** (`+1`) | `law_migration_controls` 或 `law_closed_borders` 或 `law_national_supremacy` 或 `law_ethnostate` 或 `law_racial_segregation` | `law_no_migration_controls` 且 `law_multicultural` | `state_assimilation_mult = 0.35`<br>`state_birth_rate_mult = 0.05`<br>`country_acceptance_primary_culture_add = 10`<br>`state_turmoil_effects_mult = -0.15`<br>`interest_group_ig_petty_bourgeoisie_approval_add = 2` | `state_migration_quota_mult = -0.25`<br>`interest_group_ig_petty_bourgeoisie_approval_add = -3` |

### 4.4 轴④：疆界、扩张与安全秩序（Borders, Expansion & Security）

| 档位 | 顺势条件 | 逆势条件 | 顺势会员强力收益 | 逆势会员摩擦 |
|---|---|---|---|---|
| **集体安全与遏制扩张** (`-1`) | 恶名 `< 25` 且未被制裁 | 恶名 `≥ 35` | `country_infamy_decay_mult = 0.25`<br>`country_military_goods_cost_mult = -0.10`<br>`country_legitimacy_base_add = 5`<br>（降低和平期维稳成本，增强威慑） | `country_infamy_decay_mult = -0.25`<br>`state_import_advantage_mult = -0.15`<br>`state_export_advantage_mult = -0.15`<br>（且理事国对其发起联合制裁的门槛从恶名 `50` 降至 `35`！） |
| **实力政治与疆界重划** (`+1`) | 列强/主要列强，或具备强军法律（`law_professional_army` / `law_mass_conscription`） | 非列强且非主要列强的弱小会员 | `state_incorporation_speed_mult = 0.25`<br>`country_infamy_generation_mult = -0.15`<br>`country_diplomatic_play_maneuvers_add = 15`<br>`country_prestige_from_army_power_projection_mult = 0.15` | 失去集体保护红利；**且全协定公信力上限受压（每月自然回升上限封顶于 `75`）** |

### 4.5 防死循环核心设计：「履约立法顺风」补偿机制

针对逆势国“想改革却因国内利益集团阻挠改不动、陷入永久吃 debuff 死循环”的风险，设置三层保护：

1. **审议即豁免**：只要逆势会员正在审议任意一项可消除该轴冲突的法律（检测 `enacting_any_law` 且 `currently_enacting_law` 属于目标集合），**该轴的逆势摩擦修正立即暂停移除**，UI 显示「正在履约改革（摩擦豁免）」。
2. **强制提供强力立法顺风**：逆势会员在日志中获得**「协定履约立法顺风」**（在审议契合法律时自动激活，或点击「援引协定宪章造势」按钮激活 36 个月，冷却 48 个月）：
   - `country_law_enactment_success_add = 0.15`
   - `country_law_enactment_speed_mult = 0.15`
   - `country_law_enactment_stall_mult = -0.20`
3. **配套抉择事件**：逆势国启动契合立法时，有概率触发事件「国际观察团与改革派游说」（事件 E06），允许玩家以小幅影响力/保守集团短期不满，换取一次性立法进度推进与额外通过率。
4. **永远保留外交与退出出口**：若玩家根本不想改法，可选择在下届全会拉票把宪章翻回中立/对立档，或直接退会启用「自主霸权姿态」。

---

## 5. 四座独特实体总部建筑（12 套可切换 PM）、8 年竞标与全员主动功能

### 5.1 建筑底层规则（完全兼容 `Auto-Apply PMs` 与 `building-pruning`）

- **每国严格限持 1 座总部**：一个国家同时只能拥有 4 座实体机构总部中的 **至多 1 座**。一旦持有某座总部，不可竞标其余 3 座（必须先放弃现有总部方可参选其他机构），以此彻底杜绝第一列强通吃并催生四极政治格局。
- **实体建筑结构**：
  - 定义独立建筑组 `bg_ffpa_compact_hq`（`parent_group = bg_government`，`can_build_government = no`，`can_build_private = no`，政府自动支付工资与运营商品开销，不受原版 `monument_effects` 游戏规则误伤）；
  - 4 座建筑全部设为 `unique = yes`、`expandable = no`、`downsizeable = no`、`buildable = no`；
  - 竞标胜出后由脚本通过 `create_building = { building = building_ffpa_hq_<id> level = 1 }` 自动落户在主办国**首都州**；
  - 建筑内部真实雇佣官僚/学者/资本家/职员并消耗真实商品（纸张 `paper`、服务 `services`、电讯 `telephones` 等），修正挂在 `country_modifiers = { workforce_scaled = { ... } }` 与 `state_modifiers = { workforce_scaled = { ... } }` 下——**既产生真实有机经济成本，又能被玩家在原版建筑界面随时切换 3 套战略生产方式（PM）**！
  - 已核查 `Auto-Apply PMs`（`3353797125`）仅作用于显式白名单原版/T&R 建筑，`ffpa-building-pruning` 亦不触碰自有机构建筑组，因此 12 套 PM 切换 **100% 零冲突**。

### 5.2 四座总部建筑：硬门槛、3 档可选 PM 与运营代价总表

#### ① 全球重建开发银行总部（`building_ffpa_hq_recon_bank`）
- **竞标硬门槛（100% 可脚本判定）**：正式未受制裁会员 + 未持有其他总部 + `country_rank >= rank_value:major_power` + GDP 位居协定会员前 10 + 已研发 `central_banking` + 非违约且 `scaled_debt < 0.50`。
- **基础有机运营成本（建筑雇佣与投入）**：雇佣 `2000` 官僚 + `1500` 职员 + `500` 资本家，周耗 `40` `paper` + `20` `telephones` + `30` `services`；另附带外交维护（`country_influence_mult = -0.05`）。
- **3 档可切换生产方式（PM，纯金融与资本市场定位，不附带违和的建造速度加成）**：
  1. **`pm_ffpa_bank_sovereign_credit`（主权廉价信贷）**：全国 `country_loan_interest_rate_mult = -0.30`、`state_capitalists_investment_pool_efficiency_mult = 0.20`；首都州 `building_trade_center_throughput_add = 0.25`。
  2. **`pm_ffpa_bank_capital_hub`（跨国资本枢纽）**：全国 `state_capitalists_investment_pool_efficiency_mult = 0.30`、`country_company_throughput_bonus_add = 0.08`；首都州 `building_trade_center_throughput_add = 0.35`、`state_trade_capacity_mult = 0.25`。
  3. **`pm_ffpa_bank_clearing_reserve`（战时清算储备）**：全国 `country_minting_mult = 0.15`、`country_loan_interest_rate_mult = -0.15`、`country_government_dividends_reinvestment_add = 0.10`；首都州 `state_standard_of_living_add = 0.5`。
- **额外分红**：每当有其他会员调用「重建低息贷」，银行主办国按申贷档位获得**静态分档财政利息分红**（彻底避开动态 `multiplier` 实机 `+1` 隐患）。
- **失格即撤回条件**：国家破产（`in_default = yes`）、退会、被协定制裁、或首都州易主。

#### ② 世界高等研究院与技术标准局总部（`building_ffpa_hq_academy`）
- **竞标硬门槛（100% 可脚本判定）**：正式未受制裁会员 + 未持有其他总部 + **`techs_researched`（已研科技总数）位居协定会员前 8** + `literacy_rate >= 0.60` + 首都州建成 `building_university >= 10` 级。
- **基础有机运营成本**：雇佣 `2500` 学者 + `1500` 官僚 + `1000` 职员，周耗 `60` `paper` + `25` `telephones` + `30` `services`；且强制附带国内政治代价 **`interest_group_ig_intelligentsia_pol_str_mult = 0.25`**（学术界影响力剧增，对保守/专制政权形成真实政治约束）。
- **3 档可切换生产方式（PM）**：
  1. **`pm_ffpa_academy_frontier`（前沿基础科学）**：全国 **`country_weekly_innovation_max_add = 35`**、`country_tech_spread_mult = 0.10`；首都州 `building_university_throughput_add = 0.35`。
  2. **`pm_ffpa_academy_applied`（应用工程与产业转化）**：全国 **`country_weekly_innovation_max_add = 20`**、`country_production_tech_research_speed_mult = 0.15`、`country_military_tech_research_speed_mult = 0.15`；首都州 `state_pop_qualifications_mult = 0.40`、`building_university_throughput_add = 0.20`。
  3. **`pm_ffpa_academy_open_net`（全球开放学术网）**：全国 **`country_weekly_innovation_max_add = 15`**、`country_tech_spread_mult = 0.35`、`state_education_access_add = 0.08`；首都州 `building_university_throughput_add = 0.25`、`state_pop_qualifications_mult = 0.25`。
- **失格即撤回条件**：识字率跌破 `0.45`、首都大学拆除低于 `5` 级、退会、被制裁或首都州易主。

#### ③ 国际卫生与人口安置署总部（`building_ffpa_hq_health`）
- **竞标硬门槛（100% 可脚本判定）**：正式未受制裁会员 + 未持有其他总部 + 已颁布 `law_public_health_insurance` 或 `law_charitable_health_system` + 医疗机构等级 `institution_level:institution_health_system >= 3` + 全国平均生活水平 `average_sol >= 12`。
- **基础有机运营成本**：雇佣 `2000` 官僚 + `2000` 学者/医务人员 + `1000` 职员，周耗 `40` `paper` + `40` `services` + `15` `telephones`；附带 `country_institution_cost_institution_health_system_mult = 0.15`。
- **3 档可切换生产方式（PM）**：
  1. **`pm_ffpa_health_recovery`（妇幼与人口复苏）**：全国 `state_birth_rate_mult = 0.10`、`state_mortality_mult = -0.10`、`state_devastation_decay_mult = 0.30`；首都州 `state_standard_of_living_add = 1.0`、`state_mortality_mult = -0.10`。
  2. **`pm_ffpa_health_resettlement`（跨国移民安置中枢）**：全国 `state_migration_pull_mult = 0.35`、`country_acceptance_shared_heritage_trait_add = 10`、`state_pop_qualifications_mult = 0.25`；首都州 `state_migration_pull_mult = 0.50`。
  3. **`pm_ffpa_health_public_assim`（本土公共卫生与同化）**：全国 `state_mortality_mult = -0.12`、`state_assimilation_mult = 0.35`、`country_acceptance_primary_culture_add = 10`；首都州 `state_standard_of_living_add = 1.0`、`state_assimilation_mult = 0.30`。
- **失格即撤回条件**：退回 `law_no_health_system` 或 `law_private_health_insurance`、或重开奴隶制/放任童工（立即剥夺总部并扣减威望）、退会、被制裁或首都州易主。

#### ④ 跨洋航运与贸易仲裁庭总部（`building_ffpa_hq_maritime`）
- **竞标硬门槛（100% 可脚本判定）**：正式未受制裁会员 + 未持有其他总部 + 首都或国内拥有沿海港口且全国港口总等级 `≥ 15` + 非 `law_isolationism` + 威望位居协定前 10。
- **基础有机运营成本**：雇佣 `2000` 官僚 + `1500` 职员 + `500` 资本家，周耗 `30` `paper` + `25` `merchant_marine` + `20` `telephones`；附带 `country_influence_mult = -0.05` 与 `state_tariff_import_add = -0.05`、`state_tariff_export_add = -0.05`。
- **3 档可切换生产方式（PM）**：
  1. **`pm_ffpa_maritime_freeport`（世界自由大港）**：全国 `state_trade_capacity_mult = 0.35`、`state_import_advantage_mult = 0.25`、`state_export_advantage_mult = 0.25`；首都州 `building_port_throughput_add = 0.40`、`building_trade_center_throughput_add = 0.35`。
  2. **`pm_ffpa_maritime_escort`（海权航道护航）**：全国 `state_trade_capacity_mult = 0.20`、`country_prestige_from_navy_power_projection_mult = 0.20`、`ship_power_projection_mult = 0.15`；**外交权重额外 `+15%`**；首都州 `building_port_throughput_add = 0.30`。
  3. **`pm_ffpa_maritime_arbitration`（仲裁与制裁执法署）**：**外交权重额外 `+25%`**、全国 `country_diplomatic_play_maneuvers_add = 15`、`country_influence_mult = 0.15`；**强化全协定联合制裁威力 `+30%`**；首都州 `building_trade_center_throughput_add = 0.25`。
- **失格即撤回条件**：改行 `law_isolationism`、丧失全部沿海港口、退会、被制裁或首都州易主。

### 5.3 总部 8 年竞标周期与迁址流程

- **首建与常规迁址**：协定成立满 1 年后，4 座总部处于“待落户”状态，可在常规全会中作为议题上会竞标；某座总部落户后进入 **8 年（96 个月）任期保护**，期满后才允许其他达标国在休会期联署发起迁址竞标；
- **异常提前空缺**：现主办国破产、退会、被制裁、不达硬门槛或失首都时，脚本立即拆除其总部建筑（`remove_building`）并开放提前竞标；
- **竞标入围与财政承诺**：发起竞标时，最多 3 名达标候选国入围（原主办国如仍达标自动入围卫冕），通过 **6 个月全会辩论 + 外交权重投票 + 一次性条约买票** 决出胜者；胜者须履行 **24 个月竞标筹建拨款**（按 GDP 比例分档支出），建筑同步落成首都。

### 5.4 全体合规会员的四大慢节奏主动功能（非总部国也能爽玩）

只要对应实体机构已建成（且协定未进入国联化停滞），**所有合规未受制裁会员**均可按需调用以下高感知主动行动（共享或独立 **36–48 个月** 慢节奏冷却，对齐 `my-flavor` 范式）：

| 机构 | 全员主动功能 | 冷却 | 真实效果与代价 |
|---|---|---|---|
| **重建开发银行** | **申请低息重建贷** | 60 个月 | 按本国 GDP 规模匹配 **6 档静态定额方案**，通过原生 `add_treasury` 一次性注入可观现金，随后附加 60 个月对应档位的**静态定额周度偿还支出**（总还本付息约 `108%`）；同时为银行总部主办国触发对应档位的**静态定额周度利息分红**（直接绕开动态 `multiplier` 历史 `+1` 引擎隐患，保证 100% 准确到账）。 |
| **世界高等研究院** | **专项技术标准认证** | 48 个月 | 支付一笔中等行政/财政认证费，自选 **生产 / 社会 / 军事** 之一获得 36 个月对应研究速度 `+25%` + 科技扩散 `+15%`（无需再走繁琐的投票与资金池报名！）。 |
| **卫生与人口安置署** | **战后防疫与复原专员团** | 48 个月 | 支付适度财政费用，获得 36 个月全国 `state_devastation_decay_mult = 0.60`、`state_mortality_mult = -0.08`、`state_birth_rate_mult = 0.05`（大战之后立竿见影的救命工具）。 |
| **航运与贸易仲裁庭** | **多边商路通关护航** | 48 个月 | 支付少量影响力与经费，获得 36 个月 `state_trade_capacity_mult = 0.25`、`state_import_advantage_mult = 0.15`、`state_export_advantage_mult = 0.15`；若本国为理事国，此机构还解锁对高恶名国发起「联合制裁」的执法加成。 |

---

## 6. 协定公信力（0–100）、联合制裁与“硬刚/修正主义”反制路线

### 6.1 全球公信力（`ffpa_sc_credibility`，0–100）

采用原生进度条展示于 CMF 公共页与国家日志（初始值 `60`）：

- **上升因素**：每届常规全会正常通过议案（`+4`）；每建成/维持 1 座机构总部（年化 `+1`）；成功执行联合制裁或在「霸权破约」局势中维护派胜出（`+15`～`+25`）；世界主要列强入会（每国 `+3`）。
- **下降因素**：列强/理事国主动退会（普通列强 `-8`，理事国 `-15`）；「实力政治」宪章生效压低自然上限至 `75`；某理事国或列强会员恶名 `≥ 50` 却未被制裁（每年 `-3`）；联合制裁遭公然违背或在「霸权破约」局势中霸权胜出（`-25`～`-35`）。
- **三档全局缩放**：
  - **黄金秩序（`70–100`）**：会员基础红利、4 条宪章正负面效果与制裁威力均 **`100%` 满额生效**；
  - **摇摇欲坠（`35–69`）**：宪章与制裁威力衰减至 **`70%`**，界面亮起预警；
  - **国联化危机（`< 35`）**：全协定进入停滞——4 条宪章全局效果与制裁全部暂停（仅 4 座已建总部建筑保留基础运作），CMF 危机区展开 **「协定瓦解倒计时（60 个月）」红色危机条**；若连续 60 个月低于 `15`，触发 **超事件「协定的终结」**，协定正式解体（拆除 4 座总部建筑，10 年后若列强重新达成共识可再次重建）。

### 6.2 联合制裁（有牙齿的外交武器）

- **发起门槛**：仅理事国可在紧急通道对满足以下条件之一的目标国（含会员或非会员列强）发起：
  - 目标国恶名 `≥ 50`（当「集体安全与遏制扩张」宪章生效时，门槛骤降至 `≥ 35`！）；
  - 目标国正在对正式会员发动高恶名侵略战争；
  - 目标国在持有机构总部期间因严重违约被剥夺总部。
- **制裁实效（持续 60 个月，若航运仲裁庭启用执法 PM 则威力 `+30%`）**：
  - 目标国承受 `state_import_advantage_mult = -0.35`、`state_export_advantage_mult = -0.35`、`state_trade_capacity_mult = -0.25`、`country_loan_interest_rate_mult = 0.35`、`country_infamy_decay_mult = -0.30`；
  - 若目标国仍在会内，其外交权重减半并剥夺理事/总部资格；
  - 制裁通过时，全协定所有赞成制裁的列强/主要列强与目标国关系立即下降 `-30`（且 AI 大幅提高对其使用原版 `embargo` 禁运的权重！）。

### 6.3 退会与“自主霸权 / 修正主义强权”反制路线

为保证“不加入 / 悍然退会 / 顶着制裁硬刚”也是一条完整爽快的战略路径：
- 任何**非会员或已退会/遭制裁的列强或主要列强**，只要协定处于运作中，可启用决议/姿态**「自主霸权宣言（修正主义强权）」**：
  - *代价*：不可加入协定与机构（至少锁定 5 年）、与所有协定理事国关系恶化 `-25`、无法享受协定科技扩散与贸易便利；
  - *强力反制收益*：`country_authority_mult = 0.20`、`country_military_goods_cost_mult = -0.15`、`state_incorporation_speed_mult = 0.20`、`country_prestige_from_army_power_projection_mult = 0.20`、`country_diplomatic_play_maneuvers_add = 20`，且**完全免疫 4 条协定宪章的逆势摩擦**；
  - 若已有 `≥ 2` 个列强开启自主霸权姿态，协定公信力每年持续流失 `-4`，形成真正的“反协定修正主义轴心 vs 协定秩序派”冷战对峙！

---

## 7. 两大非核 CMF 国际局势（Situation）

全程不依赖核武与全球变暖，100% 在每局 Firefall 正常游玩中自然触发，使用 CMF `situation_widgets.gui`（`com_international_situation_effects.txt`）承载左右阵营领袖肖像、阶段进度与结局预览，**爆发时触发限量超事件（`superevent`）**：

### 7.1 局势①：「霸权破约与秩序裂变」（对抗型）
- **触发条件**：协定成立满 10 年 + 协定公信力 `≥ 35` + 任意列强/主要列强满足（恶名 `≥ 60` 且正在与会员交战，或刚吞并会员州且开启自主霸权姿态）；冷却 20 年。
- **双边阵营**：
  - 左方（秩序维护派）：协定主席国（若主席国即当事国，则取次席合规理事国）；
  - 右方（修正主义霸权）：当事强权。
- **拉锯机制（持续最长 36 个月，0–100 双方拉锯条）**：
  - 会员国经由开场事件或局势按钮选边：**加入联合遏制（获秩序声望与外交权重，承担短期商贸摩擦）** / **保持观望中立** / **暗中破制裁走私供货（赚取短期贸易与铸币横财，但助长霸权、拉低公信力并惹怒理事会）**；
  - 双方还可在战场上通过战争胜负、外交博弈与一次性条约买票左右局势得分。
- **两极历史结局**：
  - **秩序维护派胜出**：霸权承受长达 **8 年** 的严厉「全球遏制制裁」、协定公信力暴涨 `+25`、宪章轴④自动向「集体安全」推进一步；所有坚定执行制裁的会员获得 10 年「秩序缔造者」威望与贸易红利。
  - **修正主义霸权胜出**：协定公信力暴跌 **`-35`**（极易直接砸入国联化危局！）、既有制裁即刻瓦解、宪章轴④倒向「实力政治」；当事霸权获得 10 年**「强权秩序」**（`Realist Order`）遗产修正（`country_prestige_mult = 0.25`、`country_infamy_generation_mult = -0.20`、`country_authority_mult = 0.15`）。

### 7.2 局势②：「跨洲迁徙与人才风暴」（人口与文化博弈型）
- **触发条件（放宽门槛，确保常规流程易触发）**：协定成立满 **6–8 年**（且会员总数 `≥ 10`），满足以下**任意一项**即进入高权重触发池：
  1. 全球存在至少 **3 个** 荒废度 `≥ 15%` 的州（常见区域战争即可点燃难民潮）；
  2. 全协定最高与中位生活水平差值 **`≥ 3.5`**（工业先发国与后发国拉开梯度即点燃人才虹吸）；
  3. 宪章轴③「迁徙、人才与文化秩序」已被推向任意非中立档位（政策转向直接引发跨洲人口博弈）。
  - 冷却 **18 年**（每局最多触发 2 次）。
- **双边阵营**：
  - 左方（开放国际走廊派）：契合「开放走廊与跨国聚才」或多元/高 SoL 的代表大国；
  - 右方（边境配额与原籍稳定派）：契合「本土固本与文化主权」或严格移民管制的代表大国。
- **拉锯机制（持续最长 36 个月）**：
  - 各国通过开场与中盘抉择事件投入资源：是斥资建设跨洲安置港抢夺技工与难民（暴涨人口与资质，但承受短期激进派与保守集团暴怒），还是推动全球边境配额与原籍援建（稳住文化同质与同化效率，掏出一笔原籍安定费）。
- **两极历史结局**：
  - **开放走廊派胜出**：宪章轴③自动向「开放走廊与跨国聚才」推进一步，未来 10 年全球进入**「大迁徙时代」**（开放国获巨额移民配额/吸引力与科技扩散爆发，封闭国面临更严峻的人才流失压力）。
  - **边境配额与原籍稳定派胜出**：宪章轴③自动向「本土固本与文化主权」推进一步，未来 10 年全球进入**「本土复兴时代」**（强化各国文化同化、本土出生率与原籍荒废恢复，显著收窄跨洲自由人口流失）。

---

## 8. 叙事事件目录、文风标准与 UI / CMF 架构

### 8.1 16 个纯抉择事件目录（彻底消灭“单按钮知悉”弹窗）

全部事件遵循 `my-flavor` 分层历史政治笔法（保留贴合现场的庄重书面修辞，严禁“大火/烈火/天火/核浩劫”、“复归/铁序”、错位古词、广告式拔高与“科员对账味”），选项为克制果断的政务/外交决断（禁用破折号喊话与成语口号），建筑/PM/决议/修正/按钮说明平铺直叙，**日常全会不再弹超事件**：

| 编号 | 事件主题 | 窗口类型 | 核心抉择 / 互动 | 美术资源 |
|---|---|---|---|---|
| `E01` | 废墟之外的圆桌（协定成立邀请） | `event_window_superevent_modern`（限量 #1） | 签署入席 / 暂作壁上观 / 宣言独立自主 | 复用 `ffsc_scene_compact_founding_milestone.dds` |
| `E02` | 换届全会开议（每 3.5 年一次） | 默认窗（告别超事件！） | 立即在事件内表态支持/反对/观望，或转日志拉票 | 复用 `ffsc_scene_compact_assembly_event.dds` |
| `E03` | 宪章表决落槌与时代回响 | 默认窗 | 仅对**利益直接受损或大赢**的国家给出应对选择（如顺势庆祝/启动履约改革/抗议退会），不再发空壳通告 | 复用 `ffsc_scene_compact_assembly_event.dds` |
| `E04` | 经贸宪章的国内交锋 | 默认窗 | 实业家 vs 工会就新经贸宪章爆发议会摊牌（保资本/保国企/折中妥协） | 原版工业/商业视频或后续新图 |
| `E05` | 民生与工业路线的社会震荡 | 默认窗 | 劳工权益 vs 战后赶超产能的工厂/议会危机抉择 | 同上 |
| `E06` | 国际观察团与改革派造势（逆势国） | 默认窗 | 借协定顺风强推履约立法（额外通过率换保守派不满）/ 婉拒外部干预 | 复用 `ffsc_icon_compact_assembly.dds` |
| `E07` | 文化与移民走廊的国内论战 | 默认窗 | 知识分子/商界 vs 民族派就跨国移民与同化展开舆论摊牌 | 原版议会/移民视频 |
| `E08` | 总部竞标：幕后游说与承诺加码 | 默认窗 | 竞标白热化时，选择加码财政承诺拉票 / 放出条约条件 / 保守应战 | 复用 `ffsc_scene_compact_assembly_event.dds` |
| `E09` | 国际机构落户首都（4 选 1 动态文本） | 默认窗 | 庆典定调并确定初期政治倾向（偏向开放合作 / 强化主办国主导权） | 复用对应 `ffsc_icon_*` |
| `E10` | 总部失格危机（破产/法律倒退预警） | 默认窗 | 紧急补救稳住资格（重金/政治代价） / 体面移交总部 | 复用 `ffsc_icon_active_task.dds` |
| `E11` | 联合制裁落槌（受制裁国专属） | 默认窗 | 屈服让步求和 / 悍然退会并启动「自主霸权」硬刚 | 默认窗 |
| `E12` | 局势①爆发：霸权破约与秩序裂变 | `event_window_superevent_modern`（限量 #2） | 领衔或加入联合遏制 / 保持中立 / 暗中破制裁谋利（当事国为硬刚到底 vs 紧急妥协） | 复用 `ffsc_scene_compact_assembly_milestone.dds`（或新绘局势图） |
| `E13` | 局势①终局：秩序重铸 / 强权秩序 | 默认窗 | 领取十年时代遗产并处理国内政治余震 | 同上 |
| `E14` | 局势②爆发：跨洲迁徙与人才风暴 | `event_window_superevent_modern`（限量 #3） | 开放国际安置走廊抢人 / 筑起边境配额并出资稳原籍 | 新绘或复用场景图 |
| `E15` | 局势②终局：大迁徙时代 / 本土复兴时代 | 默认窗 | 固化未来十年的人口与文化政策红利 | 同上 |
| `E16` | 协定国联化与解体（公信力崩盘） | `event_window_superevent_modern`（限量 #4，仅罕见结局触发） | 理事国紧急让步注资挽救 / 宣告协定解体、重回丛林时代 | 复用 `ffsc_scene_compact_founding_milestone.dds` |

### 8.2 三层解耦表现层架构（全面对齐 12-05 规范）

1. **CMF 国际组织公共页（侧栏只读总览 `ffpa_sc_cmf_organization`）**：
   - 顶区：主席国旗帜/领袖肖像/总部州 + **协定全球公信力原生进度条**（健康蓝绿，`<35` 展开危机区红条）；
   - 标签页 1 **「议会与理事」**：5 席理事会与前 10 外交权重榜 + 其余成员聚合计数（彻底告别 200 国长列表）；休会期显示联署权重排行，表决期显示正反双方票重对比与买票中立国提示；
   - 标签页 2 **「全球宪章」**：4 条轴线当前档位图标、顺势/逆势状态提示与本国契合诊断；
   - 标签页 3 **「国际机构」**：4 座总部当前归属国、所在首都州、正在运行的 PM 与距下次竞标剩余年数。
2. **本国操作日志（收束为 1 条精简常驻国家日志 `ffpa_sc_national`）**：
   - 顶栏右侧挂接当前生效的协定/宪章/总部/履约修正图标（单图标 `35×35`，无文字效果墙，空态零残框）；
   - 日志正文 `*_reason` 采用约 `200–320` 字（弹性区间，言尽即止）的冷峻历史政治叙事，**零静态数值表**；
   - 动态按钮收束（按阶段显隐，平时仅亮 `4–6` 个清晰操作：联署下届议题 / 4 项机构主动功能 / 发起紧急制裁或履约造势；表决期才亮投票按钮），**玩家可见 `possible` 100% 零裸变量（全部收进 `hidden_trigger` + 自然语言 `custom_tooltip`）**。
3. **CMF 国际局势面板**：仅当两大局势激活时在国际局势侧栏出现，展示左右阵营领袖、拉锯进度条与选边按钮，结束自动退场。

### 8.3 美术资产与超事件配乐规格（同步纳入本轮交付）

1. **既有美术资产全盘复用（10 件 `ffsc_*`）**：横幅（`ffsc_je_group_illu_reconstruction_compact.dds`）、7 枚专属图标、3 张场景成品图继续作为主力资产复用。
2. **新增定制美术资产（纳入 `../ffpa-art-src/ffpa-techres-firefall-setting-adapter/`，遵循 [2026-12-06 美术规格](2026-12-06-setting-adapter-art-spec.md) 的学院派厚涂油画风、战后多边冷暖色板与八条禁令）**：
   - **4 枚总部建筑专属图标**（`600×600` 透明 RGBA → `.dds`，实心面积 25%–40%）：`ffsc_building_hq_recon_bank`（石砌金融穹顶与暖金天平/结算柜）、`ffsc_building_hq_academy`（古典圆顶研究院与天文/光学仪）、`ffsc_building_hq_health`（暖石公卫院舍与橄榄枝医药徽记，零红十字/宗教符号）、`ffsc_building_hq_maritime`（滨海灯塔大港与黄铜航标/仲裁钟）；
   - **2 张新超事件/局势场景母图**（`2560×1440` RGB → 按 `scripts/ffpa_art_crops.json` 裁切 `1280×800` 超事件版与 `1700×1200` 默认窗版）：
     - `ffsc_scene_crisis_hegemony`（局势①「霸权破约与秩序裂变」：阴云笼罩的议会广场、断裂条约长桌与远景重工业舰影）；
     - `ffsc_scene_crisis_migration`（局势②「跨洲迁徙与人才风暴」：晨雾中挤满远洋客轮、铁路站台与提箱人流的跨洲中转大港，匿名背影/远景人群）。
   - **12 套 PM 图标**：优先复用上述 4 枚总部图标与 Victoria 3 原版语义鲜明的 PM 图标（金融、科研、医疗、海运、外交），确保辨识度且不额外制造冗长绘制瓶颈。
3. **4 首超事件专属配乐（同步纳入交付）**：
   - 为全系统严格限量的 4 个超事件（`E01 协定成立`、`E12 霸权裂变爆发`、`E14 跨洲迁徙爆发`、`E16 协定解体`）配置高情绪张力音频（15–35 秒标志性乐段或情绪引子），素材可由执行 Agent **通过网络寻源公共领域/CC0 古典/管弦乐段**或**使用音频生成工具创作无版权配乐**；
   - 接入方案优先核验 Victoria 3 `1.15` 自定义音乐/音频挂钩（`music/` 或 FMOD `.bank` + `on_opened_soundeffect`），若受限于 FMOD 封包环境则提供清晰可执行的音频打包脚本或精选原版高张力音轨无缝兜底，并保留无损母带于仓库外素材目录。

---

## 9. AI 行为、性能预算与兼容红线

### 9.1 AI 理性决策框架

- **入会与退会**：主要/列强开局大概率入席；若某列强恶名极高（`≥ 50`）、正吃联合制裁、或与超过 2 条生效宪章严重逆势且不愿改革，AI 会理性评估退会并切换「自主霸权姿态」。
- **宪章投票与联署**：AI 对 4 条轴线各有一套真实效用函数（读取本国现行法律、GDP/贸易占比、工业化程度、识字/人口缺口、恶名与利益集团掌权情况），**绝不无脑赞成**；附庸与同势力集团成员自动获得来自宗主/领袖立场的强加权。
- **总部竞标与 PM 切换**：AI 仅在自身达标、财政健康且尚未持有总部时参选；拥有总部后，按国家当下短板自动切换 3 档 PM（如战时切清算储备/海权护航，和平缺人切人口复苏，冲科技切前沿科学）。
- **克制的条约买票（防垃圾条约）**：仅限**理事国与列强**，且仅在常规/紧急表决期的前 4 个月、当双方票重差距在 `±25%` 以内时，AI 才会评估向 1–2 个关键摇摆大国发出表决条约请求（`evaluation_chance` 严格节流）。

### 9.2 性能红线（面向 200+ 国家的 Firefall 地图）

- **全局单点调度**：全协定的权重重算、公信力结算、议会推进、总部失格检查与局势判定统一挂载在单一全局 `on_monthly_pulse`（其中重型权重排座与公信力结算仅按**季度或届期/事件触发**刷新，不每月全图 O(N²) 扫描）；
- 严禁在 `customizable_localization`、GUI 或 `script_value` 里写嵌套 `every_country` 遍历（全部读取单点预计算好的全局变量与国家缓存变量）。

### 9.3 上游兼容与旧档清理边界

- **严格遵守本仓库加载顺序**：最后加载，不使用 `replace_path`，不覆盖 CMF 源码，不反向依赖 `2050-firefall-myflavor`；
- **保留接口**：`ztr_is_un_member` 继续指向 `ffpa_sc_member`；`common/technology/`、`common/journal_entries/zzzzzz_ffpa_retired_history.txt` 与历史屏蔽脚本零破坏；
- **旧版 0.3.0 存档安全清理**：保留一次性幂等迁移入口 `ffpa_sc_v2_purge_legacy`，检测到旧版变量（`ffpa_sc_aid_*`、`ffpa_sc_cooperation_months`、`ffpa_sc_education_joined` 等）时，安静清除所有旧修正、旧变量与旧任务日志，然后按 2.0 规则重新评估成立与会员状态（不回滚任何既有国内法律、建筑或领土）。

---

## 10. 实机验收与静态校验目标

- **静态校验套件（Python 仅标准库）**：括号与顶层键检查、全部 modifier/law/tech/goods ID 实存校验、玩家可见条件零裸变量扫描（对齐 `my-flavor` 规则）、双语键 100% 同步与 UTF-8 BOM 校验、离线状态机仿真测试（覆盖 42 个月周期、双向买票强制中立、1 国 1 总部限制、公信力国联化解体、履约立法顺风豁免）、`git diff --check`。
- **实机待验收项（本机不自动启动游戏，实机阶段逐项核对）**：
  1. 2050 新开局下，协定是否如期在约 10–20 年自然跨过 `22 国 + 3 主要/列强` 门槛而非开局第一天触发；
  2. 原版“起草条约”界面中一次性表决条款的 AI 接受度、落槌自动拆约及双向买票强制中立实测；
  3. 4 座实体总部建筑在首都的生成、人口雇佣、商品消耗、3 档 PM 自由切换及迁址拆除清理；
  4. 重建开发银行 6 档静态低息贷现金注入、周度还款与主办国分红到账准确性核验；
  5. 两大 CMF 国际局势（含放宽门槛后的局势②触发率）、4 首超事件配乐与三标签 CMF 公共页在 `1.15.3 + CMF 1.68.1` 中的真实视听与帧率表现。
