# 霍巴特协约（Hobart Accord）平行飞地国际组织 & 开局飞地重铸 Codex 施工说明书（C1–C9）

- **日期**：2026-12-19
- **状态**：经三轮 `/grill-me` 深度设计定稿并完成本机 Victoria 3 `1.15.3` / Firefall / Tech & Res / CMF 数据库实证，直接交由 **GPT 单模型 `/codex-executor` 跨仓多路并行流水线**施工（全程仅使用 GPT 模型，不涉及多模型分工切换）
- **涉及仓库与加载顺序**：
  1. `2050-firefall-core-balance`（上游，负责开局世界改造：西澳新飞地 `WWA`、`WTS` 南澳/维多利亚立足点、5 国低人口补员、12 沿海飞地大舰队与 `building_naval_administration` + 财政补贴）
  2. `ffpa-techres-firefall-setting-adapter`（本仓，负责霍巴特协约核心机制、2 套专属国家集团、联合自由邦 `CTY`、CMF 平行组织界面、事件链、与「幸存者协定」互斥及 15→8 门槛适配；同时优雅兼容启用/未启用 `core-balance` 两种组合）
- **关联权威文档**：
  - 本仓总规约：[AGENTS.md](../../../AGENTS.md)、[README.md](../../../README.md)
  - 幸存者协定 2.0 契约：[2026-12-17-survivor-compact-v2-foundation.md](2026-12-17-survivor-compact-v2-foundation.md)
  - 上游平衡仓规约：`../2050-firefall-core-balance/AGENTS.md`
  - 文风与表现层参照：`../2050-firefall-myflavor/docs/agent-style-guide.md`（仅遵循深色富文本标签与现代书面语规范，不跨包复制脚本）
- **目标运行环境**：Victoria 3 `1.15.*`（本机核对 `1.15.3`）、CMF `1.68.2`、`[1.15] Tech & Res`、`2050: The Fire Falls`、`2050-firefall-v115-compat`、`2050-firefall-core-balance`、`ffpa-techres-firefall-setting-adapter`

---

## 0. 设计总纲、三轮定稿映射与 Victoria 3 `1.15.3` 引擎硬红线

### 0.1 霍巴特协约与幸存者协定

霍巴特协约（Hobart Accord）由《霍巴特议定书》（Hobart Protocol）的原签约方组成。两套组织各有成员名册和议事规则。

| 维度 | 幸存者协定（Survivor Compact 2.0） | 霍巴特协约（Hobart Accord，本次新建） |
|---|---|---|
| **世界观定位** | 废土重建时代的公开多边议会，由后发世界共同缔造 | 战后各地政府相互承认在当地行使职权的资格，保留对旧国家代表权的争议 |
| **存续周期** | 开局不存在，须 ≥8 个非飞地合格国研究国际组织后建立 | **开局即存在**，仅纳入开局幸存飞地（12 基础 / 13 含西澳 `WWA`），**永无外部加入途径** |
| **成员互斥** | 开放加入，`ffpa_sc_eligible` 排除霍巴特协约现任成员国 | 退约或除名后不能恢复席位。退约、除名、协约解散或转向对等外交后解除互斥 |
| **底层机制** | 42 月届期议会、条约买票、主席选举、4 座总部建筑、低息贷款、四轴宪章 | 无常设议会投票、买票或总部竞标。按武装自守、修约磋商、决议生效三个阶段推进，设履约程度和修约压力两项 0–100 指标、4 项本国事务与违规扩张追责 |
| **前期体验** | 中后期外交博弈舞台 | 限制扩张，攻弱守强，域外拓殖最高减速 85%，禁止加入其他集团。维持贸易，提供医疗、科研和生产等民用援助 |
| **后期终局** | 公信力维持、两场非核国际局势、国联化解体 | 特别全会表决三项提案。①武装干预可组建协约同盟，须承担扩张负担。②筹建联邦先组建协约经济共同体，再筹组联合自由邦 `CTY`。③对等外交解除与幸存者协定的互斥，过渡期满后霍巴特协约解散 |

---

### 0.2 跨仓职责边界与双仓解耦原则

1. **`2050-firefall-core-balance`（Lane 1A 独占修改）**：
   - 通过其既有确定性 Python 管线（`scripts/opening_spec.py`、`scripts/opening_economy.py`、`scripts/generate_opening_rebalance.py` + 新增舰队生成逻辑）统一落地开局世界改造，**禁止绕过生成器手改生成物**：
     - 新建第 13 个幸存飞地 **`WWA`（西澳珀斯飞地 / Western Australian Enclave）**；
     - 划给 `WTS`（塔斯曼契约）在 `STATE_SOUTH_AUSTRALIA` 与 `STATE_VICTORIA` 各 2 块连通沿海立足地块；
     - 对 5 个低人口飞地（`WIS`/`WPX`/`WFI`/`WGL`/`WAK`）执行有零有整的自然开局人口补员；
     - 为全部 12 个沿海飞地（除纯内陆 `WMN`）配置**显著扩编的蓝水舰队** + 充足冗余的 **`building_naval_administration`** + 100 年衰减财政补贴修正；
     - 同步更新 `scripts/check_opening_rebalance.py` 并核查 `ffpa-building-pruning` 不会误拆 `building_naval_administration`。
2. **`ffpa-techres-firefall-setting-adapter`（Lane 1B–1D、Wave 2、Wave 3）**：
   - 不对 `2050-firefall-core-balance` 增加硬依赖（`.metadata/metadata.json` 仍维持 4 项既有硬依赖）；
   - 通过 `c:WWA ?= { ... }` 动态探测 `WWA`：加载 `core-balance` 时自动以 **13 成员（8 核心 + 5 普通）**开局，未加载时自动以 **12 成员（7 核心 + 5 普通）**开局，零报错；
   - 将幸存者协定成立门槛从 `15` 下调为 **`8`**（仍要求 ≥3 个主要列强/列强），并在 `ffpa_sc_eligible` 中排除所有处于 `ffpa_cp_member = yes` 状态的霍巴特协约现任成员国。

---

### 0.3 Victoria 3 `1.15.3` 引擎避坑与仓库硬红线（全员必读）

> **弹性边界**：本文档冻结全部玩法规则、数值总账、文件所有权隔离矩阵、ID/变量/事件号段契约、引擎硬红线与验证门禁；各 Lane 内部局部 helper 拆分、非冻结提示语及事件叙事润色（须守 2050 冷峻技术官僚文风与双语一致）由 GPT Codex worker 结合本机最终数据库自主打磨。

1. **已核验 `1.15.3` 合法修正词条（严禁编造不存在的词条！）**：
   - **已实证不存在、绝对禁止使用**：`unit_navy_offense_mult`、`unit_navy_defense_mult`、`state_radicals_from_sol_change_mult`。
   - **已在本机 `1.15.3` + Tech & Res + Firefall 100% 核验通过的替换词条**：
     - 海军作战与投射：`ship_hull_damage_mult`、`ship_power_projection_mult`、`ship_naval_invasion_efficiency_mult`、`ship_blockade_strength_mult`、`ship_crew_experience_gain_mult`、`ship_max_distance_to_port_mult`、`country_sailors_max_add`、`country_navy_goods_cost_mult`；
     - 陆军与战争：`unit_army_offense_mult`、`unit_army_defense_mult`、`building_training_rate_mult`、`country_infamy_generation_mult`、`country_infamy_decay_mult`、`country_initiator_war_goal_maneuver_cost_mult`、`country_diplomatic_play_maneuvers_mult`、`country_diplomatic_play_maneuvers_add`、`country_radicals_from_conquest_mult`；
     - 隔离/外交/集团：`country_cannot_join_power_bloc_bool`、`country_cannot_be_subjugated_bool`、`country_influence_mult`、`country_influence_add`、`country_migration_restrictiveness_add`、`country_diplomatic_reputation_add`、`country_prestige_mult`、`country_prestige_from_army_power_projection_mult`、`country_prestige_from_navy_power_projection_mult`；
     - 人口/种田/科研/财政：`state_birth_rate_mult`、`state_mortality_mult`、`country_weekly_innovation_max_add`、`country_weekly_innovation_add`、`country_tech_research_speed_mult`、`country_tech_spread_mult`、`state_pop_qualifications_mult`、`state_education_access_add`、`state_construction_mult`、`building_group_bg_manufacturing_throughput_add`、`building_group_bg_heavy_industry_throughput_add`、`building_group_bg_power_throughput_add`、`building_group_bg_infrastructure_throughput_add`、`building_port_throughput_add`、`state_turmoil_effects_mult`、`state_radicals_and_loyalists_from_sol_change_mult`、`state_radicals_from_political_movements_mult`、`country_loyalists_from_legitimacy_mult`、`country_bureaucracy_mult`、`country_legitimacy_base_add`、`country_authority_add`、`country_authority_mult`、`country_tax_income_add`、`country_minting_mult`、`country_expenses_add`、`country_max_companies_add`、`country_company_throughput_bonus_add`、`state_trade_capacity_mult`、`state_incorporation_speed_mult`、`state_colony_growth_speed_mult`；
     - 国家集团：`power_bloc_customs_union_bool`、`power_bloc_allow_port_access_bool`、`power_bloc_disallow_war_bool`、`power_bloc_allow_wider_migration_area_bool`、`power_bloc_cohesion_add`、`power_bloc_cohesion_per_member_add`、`power_bloc_mandate_progress_mult`、`power_bloc_mandate_progress_per_great_power_member_add`、`power_bloc_mandate_progress_per_major_power_member_add`、`power_bloc_mandate_progress_per_minor_power_member_add`、`power_bloc_invite_acceptance_add`、`power_bloc_leverage_generation_mult`、`power_bloc_income_transfer_to_leader_factor`、`power_bloc_trade_advantage_add`、`country_join_power_bloc_member_in_defensive_plays_bool`、`country_subject_income_transfer_mult`、`country_liberty_desire_of_subjects_add`。
2. **V3 `1.15.3` 海军重做铁律（绝不沿用 1.13/1.14 写法！）**：
   - 开局舰队在 `common/history/military_formations/` 中用 `create_military_formation = { type = fleet hq_region = sr:... name = ... ship = { type = ship_type:... count = N } }` 创建，**不得使用 `combat_unit`**；
   - 水兵建筑 ID 为 **`building_naval_administration`**（PM 为 `pm_simple_sailor_recruitment`，每级提供 `1,000` 水兵上限，雇佣 900 士兵 + 100 军官），配套数量须满足总水兵上限 ≥ 满编舰队需求 × `1.45`（稳超 V3 AI `1.25` 警戒线）；
   - 开局已核实解锁舰型：`tff_tech_advanced` 已解锁 `ship_type_aircraft_carrier`(600)、`ship_type_super_dreadnought`(1200)、`ship_type_dreadnought`(1200)、`ship_type_light_cruiser`(500)、`ship_type_destroyer`(200)、`ship_type_submarine`(200)、`ship_type_modern_troop_ship`(200)；`tff_tech_mid` 已解锁上述全部（除两栖运兵舰改用 `ship_type_troop_ship`(200)）。严禁使用未研究的 `ship_type_modern_battleship` / `ship_type_nuclear_carrier` / `ship_type_modern_destroyer`。
3. **域外拓殖精准免减速铁律**：
   - `on_game_started` 时遍历所有霍巴特协约初始成员国的 `every_scope_state`，将每个州对应的 `state_region` 存入该国变量列表 `ffpa_cp_starting_state_regions`（`add_to_variable_list = { name = ffpa_cp_starting_state_regions target = state_region }`）；
   - `on_colony_created` 及月脉冲中，对所有处于武装自守期或修约磋商期的成员检查每个 `is_under_colonization = yes` 的州：若该州 `state_region` **不在** `owner` 的 `ffpa_cp_starting_state_regions` 列表中，则挂载州级修正 `ffpa_cp_quarantine_colony_freeze`（`state_colony_growth_speed_mult = -0.85`）；在列表中则绝不挂载，保障 `WAK`/`WPT`/`WGL`/`WMN`/`WWA` 以及持有南澳与维多利亚立足块的 `WTS` 均可正常速度殖民开局本州！退约或决议生效时立即清理全部 `ffpa_cp_quarantine_colony_freeze`。
4. **专属国家集团 `1.15.3` 铁律与 DLC 兼容**：
   - 两套自定义 `power_bloc_identity` 各自配套独占 `primary_for_identity` 原则组；`create_power_bloc` 必选匹配其 `primary_for_identity` 的 1 级原则，且不锁 `has_dlc_feature = power_bloc_features` 以便基础版玩家同样能建立专属国家集团；
   - 仅在通过脚本为集团追加第 2/3 个原则槽时，包裹 `if = { limit = { has_dlc_feature = power_bloc_features } ... }` 防止无 DLC 报错；
   - `create_power_bloc` 前若发起国已在外部集团中，须先 `leave_power_bloc = yes`。
5. **本仓库 CMF / GUI / 门禁铁律**：
   - **全部 `scripted_guis` 严格只读（禁止 `effect` 块）**（`scripts/check_cmf.py` 全局断言）；
   - **所有 `scripted_progress_bar` 的 `desc` 及其展开引用必须单行、严禁 `\n`**（`scripts/check_compact_v2_guardrails.py` 全局断言）；禁止混用 `default_green = yes` 与自定义贴图/marker；
   - **全部 CMF 视觉同步封装在 `hidden_effect` 内**；所有游标读取前必先 `has_global_variable` 守卫；
   - **玩家可见条件（JE `possible`/`should_be_involved`/`should_show_when_not_involved`、按钮 `possible`）严禁裸露 `has_variable`/`var:`**，一律用 `custom_tooltip` + `hidden_trigger` 包装；
   - **固定日志键**：本国常驻日志 `ffpa_cp_national` 必须使用 `should_be_pinned_by_default_uninvolved_or_context = yes`（1.15 禁用裸键 `should_be_pinned_by_default`），且仅对霍巴特协约现任成员国激活/刷新（模仿 `ffpa_sc_national` 实例防重挂模式）；
   - **超事件注册同步**：`scripts/check_cmf.py` 当前白名单断言了全仓 `events/ffpa*.txt` 仅含 4 个 `event_window_superevent_modern`（`ffpa_sc.101/112/114/116`）；本案新增 **2 个超事件**（`ffpa_cp.100`, `ffpa_cp.200`），须在 **Sync Gate 2 / Stage 3B** 显式更新 `scripts/check_cmf.py` 白名单与 `AGENTS.md` 说明；
   - **零缺失资产 & UTF-8 BOM & 不启游戏**：代码波次所有图标/场景路径 100% 选用 §4 已核验存在的 `.dds`；全部中英文 `.yml` 保留 UTF-8 BOM 与 100% 键对称；施工全程不启动本地 Victoria 3 游戏进程。

---

### 0.4 全局数值总账

#### A. 13 个幸存飞地开局花名册、自然人口补员与大舰队配置（`core-balance` Lane 1A）

| Tag | 中文名 / 英文名 | 科技与成员类别 | 开局目标人口（有零有整） | 开局持有州（免域外殖民减速） | 开局舰队编成（艘数 / 满编水兵） | `building_naval_administration` | 额外衰减舰队财政补贴（100年） |
|---|---|---|---|---|---|---|---|
| `WNZ` | 奥特亚罗瓦残部 / Aotearoa Remnant | 高科 · 核心 | 保持现值 (~6,822,233) | `NORTH_ISLAND`, `SOUTH_ISLAND` | **26 艘 / 9,200** (2CV+2SBB+4CL+8DD+4SS+6MTP) | **14 级** (14k) | `ffpa_enclave_fleet_subsidy_major` (+25k税, 海军物资-25%) |
| `WHY` | 夏威夷延续体 / Hawaiian Continuity | 高科 · 核心 | 保持现值 (~4,249,584) | `HAWAIIAN_ISLANDS` | **26 艘 / 9,200** | **14 级** (14k) | `major` |
| `WUY` | 乌拉圭避难所 / Uruguayan Shelter | 高科 · 核心 | 保持现值 (~3,473,730) | `URUGUAY` | **26 艘 / 9,200** | **14 级** (14k) | `major` |
| `WPT` | 巴塔哥尼亚联盟 / Patagonian League | 高科 · 核心 | 保持现值 (~3,146,706) | `PATAGONIA`, `ARAUCANIA` | **26 艘 / 9,200** | **14 级** (14k) | `major` |
| `WWA` | **西澳珀斯飞地 / Western Australian Enclave**（新建） | **高科 · 核心** | **2,947,600**（从 `K48` 珀斯沿海12块聚落划出+补员） | `WESTERN_AUSTRALIA` | **26 艘 / 9,200** | **14 级** (14k) | `major`（另含基础 `tff_startup_*` 3件套） |
| `WTS` | 塔斯曼契约 / Tasman Compact | 高科 · 核心 | 保持本岛 (~2,784,631) + 南澳/维多利亚立足点各约 **74,200 / 88,600** | `TASMANIA`, **`SOUTH_AUSTRALIA`(+2块)**, **`VICTORIA`(+2块)** | **26 艘 / 9,200** | **14 级** (14k) | `major` |
| `WAK` | 阿拉斯加自由区 / Alaska Free Zone | 高科 · 核心 | 2,106,807 → **2,638,500** (+531,693) | `ALASKA`, `YUKON_TERRITORY` | **26 艘 / 9,200** | **14 级** (14k) | `major` |
| `WIS` | 冰岛据点 / Icelandic Holdout | 高科 · 核心 | 389,740 → **1,243,800** (+854,060) | `ICELAND` | **17 艘 / 5,400** (1CV+1BB+2CL+6DD+2SS+5MTP) | **8 级** (8k) | `ffpa_enclave_fleet_subsidy_mid` (+18k税, 海军物资-25%) |
| `WMN` | 蒙古草原当局 / Mongol Steppe Authority | 中科 · 普通 | 保持现值 (~3,278,290) | `URGA`, `ULIASTAI` | **0 艘（纯内陆）** | 0 级 | 无（保留原有陆军与基础补贴） |
| `WMG` | 马达加斯加庇护所 / Madagascar Sanctuary | 中科 · 普通 | 保持现值 (~2,856,060) | `NORTH_MADAGASCAR`, `SOUTH_MADAGASCAR` | **15 艘 / 4,900** (1BB+3CL+5DD+2SS+4TP) | **8 级** (8k) | `mid` |
| `WFI` | 斐济大洋节点 / Fiji Oceanic Node | 中科 · 普通 | 1,638,580 → **2,241,700** (+603,120) | `FIJI` | **15 艘 / 4,900** | **8 级** (8k) | `mid` |
| `WGL` | 格林兰飞地 / Greenland Enclave | 中科 · 普通 | 1,640,972 → **2,164,900** (+523,928) | `GREENLAND` | **15 艘 / 4,900** | **8 级** (8k) | `mid` |
| `WPX` | 巴布亚高地 / Papuan Highlands | 中科 · 普通 | 1,409,668 → **2,186,400** (+776,732) | `EASTERN_NEW_GUINEA`, `WESTERN_NEW_GUINEA` | **15 艘 / 4,900** | **8 级** (8k) | `mid` |

> 舰型缩写精确映射：`CV = ship_type_aircraft_carrier`、`SBB = ship_type_super_dreadnought`、`BB = ship_type_dreadnought`、`CL = ship_type_light_cruiser`、`DD = ship_type_destroyer`、`SS = ship_type_submarine`、`MTP = ship_type_modern_troop_ship`、`TP = ship_type_troop_ship`。
> 战略区归属（`hq_region`，均已核验本机 `1.15.3` `common/strategic_regions/`）：`WNZ`/`WHY`/`WTS`/`WWA`/`WFI` → `sr:region_oceania`；`WAK` → `sr:region_pacific_coast`；`WIS`/`WGL` → `sr:region_northern_europe`；`WUY` → `sr:region_brazil`；`WPT` → `sr:region_la_plata`；`WMG` → `sr:region_east_africa`；`WPX` → `sr:region_indonesia`。

#### B. 武装自守期的扩张限制与民用援助（零经贸惩罚、零军备开销惩罚）

| 履约程度档位 | 对外约束（静态） | 域外拓殖（州级动态） | 民用援助（静态，违规扩张后暂停） |
|---|---|---|---|
| **严格限制扩张（`≥ 65`）** | `country_cannot_join_power_bloc_bool = yes`<br>`country_cannot_be_subjugated_bool = yes`<br>`country_influence_mult = -0.35`<br>`unit_army_offense_mult = -0.25`<br>`unit_army_defense_mult = 0.25`<br>`country_infamy_generation_mult = 0.75`<br>`country_initiator_war_goal_maneuver_cost_mult = 0.50`<br>`country_migration_restrictiveness_add = 25` | 非开局州殖民地：`state_colony_growth_speed_mult = -0.85`；开局州 **0 减速** | `state_birth_rate_mult = 0.20`<br>`state_mortality_mult = -0.10`<br>`country_weekly_innovation_max_add = 20`<br>`country_tech_research_speed_mult = 0.15`<br>`state_pop_qualifications_mult = 0.25`<br>`state_education_access_add = 0.10`<br>`state_construction_mult = 0.15`<br>`building_group_bg_manufacturing_throughput_add = 0.10`<br>`state_turmoil_effects_mult = -0.20` |
| **限制扩张（`35–64` 或修约磋商期上限）** | 布尔锁保留；数值按七折缩放：影响力 `-0.25`、攻 `-0.18` / 防 `+0.18`、恶名 `+0.50`、机动力耗 `+0.35`、移民壁垒 `+18` | 非开局州殖民地：`-0.60` | 七折：生育 `+0.14`、死亡 `-0.07`、创新上限 `+14`、科研 `+0.10`、资质 `+0.18`、教育 `+0.07`、建造 `+0.10`、制造吞吐 `+0.07`、动乱 `-0.14` |
| **放宽扩张限制（`< 35`）** | 布尔锁保留；数值按四折缩放：影响力 `-0.14`、攻 `-0.10` / 防 `+0.10`、恶名 `+0.30`、机动力耗 `+0.20`、移民壁垒 `+10` | 非开局州殖民地：`-0.35` | 四折：生育 `+0.08`、死亡 `-0.04`、创新上限 `+8`、科研 `+0.06`、资质 `+0.10`、教育 `+0.04`、建造 `+0.06`、制造吞吐 `+0.04`、动乱 `-0.08` |

> **严格禁项**：上述任何档位**均不得包含 `state_trade_capacity_mult` 负值或 `country_military_goods_cost_mult` 正值**！

#### C. 双全局仪表、三项提案、扩张负担制衡与退约总账

- **双仪表规则（均钳位 `0–100`）**：
  - **履约程度 `ffpa_cp_integrity`**（初始 `85`）：正常期按成员数维持缓慢稳态（成员 ≥10 时 `+0.05/月`，7–9 时 `0`，≤6 时 `-0.25/月`）；违规扩张 `-10`、退约 `-12`、外敌攻打飞地 `-6`、成员「加强履约检查」`+6`（每国 48 月冷却）。连续 **24 个月 `< 15`** 或活跃成员 `< 3` 时霍巴特协约解散。
  - **修约压力 `ffpa_cp_awakening`**（初始 `0`，通常逐月增加，执行「加强履约检查」时 `-3`）：
    - 时间底速：前 120 月 `+0.15/月`，第 121 月起 `+0.40/月`；
    - 外部催化：**幸存者协定首次成立**一次性 `+18` 且存续期间 `+0.35/月`；非飞地废土列强每 1 个 `+0.15/月`（上限 `+0.60/月`）；任意霍巴特协约成员国被外敌发起外交博弈或割地一次性 `+12`（12 月防刷冷却）；
    - 内部催化：成员执行「倡议修约」`+7`（48 月冷却）、违规扩张 `+8`、退约 `+10`。
    - 修约压力 ≥ `60` 时从阶段 I 武装自守期（`1`）转入阶段 II 修约磋商期（`2`）。磋商至少 **48 个月**，期间依次触发 4 场抉择事件。满 48 月且修约压力达到 `100` 后召开**特别全会 `ffpa_cp.100`**。届时若压力 `< 100`，则按 `+2.0/月` 增至达标。表决后进入阶段 III 决议生效（`3`），锁定路线（`1` 武装干预 / `2` 筹建联邦 / `3` 对等外交）。
- **三项提案与扩张负担制衡**：
  - **路线①「武装干预」**：解除扩张限制，授予 `ffpa_cp_awakened_reclamation`（`unit_army_offense_mult = 0.15`、`building_training_rate_mult = 0.20`、`ship_hull_damage_mult = 0.15`、`ship_naval_invasion_efficiency_mult = 0.20`、`country_diplomatic_play_maneuvers_mult = 0.25`、`country_infamy_generation_mult = -0.20`、`country_prestige_from_navy_power_projection_mult = 0.25`），解锁协约同盟 `identity_ffpa_cp_hegemony`。同时按**扩张负担 `ffpa_cp_overextension`（`0–100`）**计费：每持有 1 个非主流文化故土且未整合/新征服的外部州 `+6`、恶名 `≥50` 每月 `+1.5`（低恶名且无新增征服时每月 `-1.0`）；分四档（`<25` 无罚、`25–49` 轻度、`50–74` 中度、`≥75` 重度：官僚 `-10%/-20%/-30%`、军费工资 `+10%/+20%/+35%`、征服激进派 `+15%/+30%/+50%`、动乱效应 `+10%/+20%/+35%`）。
  - **路线②「筹建联邦」**：解除扩张限制，授予 `ffpa_cp_awakened_convergence`（`unit_army_defense_mult = 0.15`、`ship_power_projection_mult = 0.20`、`state_trade_capacity_mult = 0.15`、`country_tech_research_speed_mult = 0.15`、`country_weekly_innovation_max_add = 15`、`building_port_throughput_add = 0.15`、`country_company_throughput_bonus_add = 0.10`），解锁协约经济共同体 `identity_ffpa_cp_directorate` 与联合自由邦的筹建流程（集团存续 ≥36 月 + 凝聚力 ≥70 + 联邦筹备进度 `0→100` → 成立 `CTY`）。
  - **路线③「对等外交」**：立即解除扩张限制并解除与幸存者协定互斥，全员获 120 月 `ffpa_cp_awakened_integration`（`state_trade_capacity_mult = 0.25`、`country_tech_spread_mult = 0.30`、`country_influence_mult = 0.20`、`country_prestige_mult = 0.15`、`state_birth_rate_mult = 0.10`、`state_migration_pull_mult = 0.15`）；若幸存者协定已成立则向全体成员发免冷却入会照会并为协定注入公信力 `+10`；霍巴特协约进入 36 个月过渡期，期满后解散（`phase = 4`）。

---

## 1. GPT 单模型 `/codex-executor` 跨仓多路并行拓扑与零重叠文件隔离

### 1.1 `codex-executor` 双仓计划授权模板（纯 GPT 单模型）

协调者开工前一次性提交含 `workspace_dirs` 的双仓写计划，所有 worker 统一使用 `"provider": "codex"`（不切模型）：

```json
{
  "action": "plan",
  "text": "在 2050-firefall-core-balance 与 ffpa-techres-firefall-setting-adapter 跨仓实现飞地国际组织霍巴特协约、开局飞地与蓝水舰队改造、双专属国家集团及联合自由邦 CTY",
  "quote": "<引用用户确认开工的逐字原话>",
  "workspace_dirs": [
    {"path": "/Users/wyb/Documents/Paradox Interactive/Victoria 3/mod/2050-firefall-core-balance", "mode": "write"},
    {"path": "/Users/wyb/Documents/Paradox Interactive/Victoria 3/mod/ffpa-techres-firefall-setting-adapter", "mode": "write"}
  ],
  "scope": {
    "owner": "codex",
    "verifier": "codex",
    "goal": "落地 12/13 飞地霍巴特协约完整机制、开局西澳 WWA 与大舰队改造、协约同盟、协约经济共同体与联合自由邦 CTY 的组建，并通过双仓全部离线校验与状态机仿真",
    "constraints": [
      "仅使用 GPT Codex 模型，不切换模型",
      "全程禁止启动本地 Victoria 3 游戏进程",
      "所有本地化保留 UTF-8 BOM 且 EN/ZH 100% 键对称",
      "严禁使用未在 1.15.3 核验的修正词条或缺失 .dds 路径"
    ],
    "outputs": ["c1_opening_world", "c2_modifiers_compat", "c3_power_blocs_cty", "c4_protocol_core", "c5_awakening_ai", "c6_cmf_gui", "c7_events_loc", "c8_prose_sweep", "c9_sim_gates"],
    "checks": ["core_balance_opening", "compact_five_roots", "cmf_contract", "cp_state_machine_sim", "bilingual_bom_guardrails", "history_and_dds", "git_diff_clean"],
    "targets": [
      {"path": "/Users/wyb/Documents/Paradox Interactive/Victoria 3/mod/2050-firefall-core-balance", "branch": "main"},
      {"path": "/Users/wyb/Documents/Paradox Interactive/Victoria 3/mod/ffpa-techres-firefall-setting-adapter", "branch": "main"}
    ]
  }
}
```

### 1.2 并行波次依赖图（Phase 0 → Wave 1 [4路] → Sync Gate 1 → Wave 2 [3路] → Sync Gate 2 → Wave 3 [2阶段串行]）

```mermaid
flowchart TD
    P0["Phase 0: 双仓基线核查、分支确认与 §3 契约冻结"]

    subgraph W1["Wave 1: 跨仓四路 100% 零文件重叠并行 (GPT Codex × 4)"]
        C1["Lane 1A · C1 (core-balance)<br/>WWA 西澳飞地 + WTS 立足点 + 5国补员<br/>12沿海飞地大舰队 + 海军机构 + 补贴"]
        C2["Lane 1B · C2 (setting-adapter)<br/>全量静态修正 + AI战略防杀穿/防背刺<br/>幸存者协定互斥/15→8 + 开局州免殖民减速"]
        C3["Lane 1C · C3 (setting-adapter)<br/>2套专属国家集团 Identity & Principles<br/>CTY 联合自由邦 Tag/动态国名/旗帜/政体"]
        C4["Lane 1D · C4 (setting-adapter)<br/>霍巴特协约状态机核心: 3阶段/双仪表/核心与普通成员<br/>各国席次/4项本国事务/退约/违规扩张/联防"]
    end

    G1["Sync Gate 1: 共享接缝合流 (on_actions 骨架 / core-balance 校验) + Checkpoint Commit #1"]

    subgraph W2["Wave 2: 终局、表现层与叙事三路零重叠并行 (GPT Codex × 3)"]
        C5["Lane 2A · C5 (setting-adapter)<br/>特别全会表决与退约限制 + 三项提案<br/>加入集团 + 组建联合自由邦 CTY + 扩张负担 + AI"]
        C6["Lane 2B · C6 (setting-adapter)<br/>CMF 第2独立组织 + 双标签只读公共页<br/>本国日志/3条单行进度条/只读SGUI/自定义本地化"]
        C7["Lane 2C · C7 (setting-adapter)<br/>2超事件 + 12标准抉择事件骨架<br/>全系统 EN/ZH 初稿本地化 (UTF-8 BOM)"]
    end

    G2["Sync Gate 2: on_actions 终局挂接 + check_cmf 超事件注册 + 跨模块契约合流 + Checkpoint Commit #2"]

    subgraph W3["Wave 3: 文风清扫、离线仿真与双仓全量门禁收口 (串行)"]
        C8["Stage 3A · C8 (双仓本地化)<br/>2050 冷峻技术官僚文风连读清扫<br/>中英 100% 键对称/单行进度条/BOM复核"]
        C9["Stage 3B · C9 (双仓校验与文档)<br/>新建 check_continuity_protocol_model.py<br/>适配既有测试 + 双仓全量门禁 + 更新文档 + Final Commit"]
    end

    P0 --> C1 & C2 & C3 & C4
    C1 & C2 & C3 & C4 --> G1
    G1 --> C5 & C6 & C7
    C5 & C6 & C7 --> G2
    G2 --> C8 --> C9
```

### 1.3 并行波次文件所有权隔离矩阵（严禁同波跨线写入同一文件）

| 波次 / Lane | 目标仓库 | 独占创建或写入文件（Allowlist） | 严禁触碰的共享接缝（留待 Sync Gate / Stage 3B） |
|---|---|---|---|
| **Wave 1 · Lane 1A (C1)** | `2050-firefall-core-balance` | `scripts/opening_spec.py`、`scripts/opening_economy.py`、`scripts/generate_opening_rebalance.py`、`scripts/check_opening_rebalance.py`、`common/static_modifiers/ffpa_enclave_fleet_modifiers.txt`、`common/history/military_formations/zzzz_ffpa_enclave_fleets.txt`、`common/flag_definitions/zzzz_ffpa_wwa_flags.txt`、`common/coat_of_arms/coat_of_arms/zzzz_ffpa_wwa_coa.txt`、由生成器重算产出的 `common/country_definitions/zzzz_ffpa_opening_countries.txt` / `common/history/{states,pops,buildings,countries}/` / `common/objectives/tff_objectives.txt`、`localization/{english,simp_chinese}/ffpa_wwa_enclave_l_*.yml` | `ffpa-techres-firefall-setting-adapter` 任何文件 |
| **Wave 1 · Lane 1B (C2)** | `ffpa-techres-firefall-setting-adapter` | `common/static_modifiers/ffpa_cp_modifiers.txt`、`common/ai_strategies/zzzzzz_ffpa_continuity_protocol.txt`、`common/scripted_triggers/ffpa_cp_colony.txt`、`common/scripted_effects/ffpa_cp_colony.txt`、定点修改 `common/scripted_triggers/zzzz_ffpa_survivor_compact.txt`（互斥）与 `common/scripted_triggers/ffpa_sc_v2_core.txt`（15→8） | `common/on_actions/`、`scripts/check_compact_v2_model.py`（留待 Stage 3B） |
| **Wave 1 · Lane 1C (C3)** | `ffpa-techres-firefall-setting-adapter` | `common/power_bloc_identities/ffpa_cp_identities.txt`、`common/power_bloc_principle_groups/ffpa_cp_principle_groups.txt`、`common/power_bloc_principles/ffpa_cp_principles.txt`、`common/country_definitions/ffpa_cp_countries.txt`、`common/dynamic_country_names/ffpa_cp_dynamic_names.txt`、`common/flag_definitions/ffpa_cp_flag_definitions.txt`、`common/coat_of_arms/coat_of_arms/ffpa_cp_flags.txt`、`common/scripted_effects/ffpa_cp_power_bloc.txt`、`common/scripted_triggers/ffpa_cp_power_bloc.txt` | `common/on_actions/`、`gui/`、`localization/` |
| **Wave 1 · Lane 1D (C4)** | `ffpa-techres-firefall-setting-adapter` | `common/scripted_triggers/ffpa_cp_core.txt`、`common/script_values/ffpa_cp_core.txt`、`common/scripted_effects/ffpa_cp_core.txt`、`common/scripted_effects/ffpa_cp_actions.txt`、`common/scripted_effects/ffpa_cp_breach.txt`、`common/scripted_effects/ffpa_cp_deterrence.txt` | `common/on_actions/`、`events/`、`gui/`、`localization/` |
| **Sync Gate 1** | 双仓 | 新建 `common/on_actions/ffpa_continuity_protocol.txt`（挂载启动/月脉冲/殖民创建/外交博弈启动/吞并失格/协定成立联动）；在 `ffpa_sc_v2_core.txt` 建会效果末尾挂接 `ffpa_cp_on_compact_founded = yes`；验证 Wave 1 语法与 `core-balance` 开局检查；双仓 Checkpoint Commit #1 | — |
| **Wave 2 · Lane 2A (C5)** | `ffpa-techres-firefall-setting-adapter` | `common/scripted_triggers/ffpa_cp_awakening.txt`、`common/script_values/ffpa_cp_ai.txt`、`common/scripted_effects/ffpa_cp_awakening.txt`、`common/scripted_effects/ffpa_cp_convergence.txt`、`common/scripted_effects/ffpa_cp_overextension.txt`、`common/scripted_effects/ffpa_cp_ai.txt` | `common/on_actions/`、`gui/`、`events/`、`localization/` |
| **Wave 2 · Lane 2B (C6)** | `ffpa-techres-firefall-setting-adapter` | `common/journal_entry_groups/ffpa_cp_cmf.txt`、`common/journal_entries/ffpa_cp_cmf.txt`、`common/journal_entries/ffpa_cp_national.txt`、`common/scripted_buttons/ffpa_cp_buttons.txt`、`common/scripted_progress_bars/ffpa_cp_progress_bars.txt`、`common/scripted_guis/ffpa_cp_cmf.txt`、`common/scripted_guis/ffpa_cp_dashboard.txt`、`common/customizable_localization/ffpa_cp_dashboard.txt`、`common/messages/ffpa_cp_notifications.txt`、`gui/ffpa_cp_cmf.gui`、`gui/ffpa_cp_cmf_details.gui` | `events/`、`localization/`、`scripts/check_cmf.py` |
| **Wave 2 · Lane 2C (C7)** | `ffpa-techres-firefall-setting-adapter` | `events/ffpa_cp_events.txt`、`localization/english/ffpa_cp_l_english.yml`、`localization/simp_chinese/ffpa_cp_l_simp_chinese.yml`、`localization/english/ffpa_cp_events_l_english.yml`、`localization/simp_chinese/ffpa_cp_events_l_simp_chinese.yml` | 任何 `common/`、`gui/`、`scripts/` |
| **Sync Gate 2** | `ffpa-techres-firefall-setting-adapter` | 更新 `common/on_actions/ffpa_continuity_protocol.txt` 补齐 Wave 2 全会决议/扩张负担/集团/GUI 刷新钩子；确认 `ffpa_cp_core.txt` 与 `ffpa_cp_awakening.txt` / `ffpa_cp_events.txt` 调用 100% 闭合；Checkpoint Commit #2 | — |
| **Wave 3 · Stage 3A (C8)** | 双仓 | 仅修改 `localization/{english,simp_chinese}/ffpa_cp*_l_*.yml` 与 `core-balance` 的 `ffpa_wwa_enclave_l_*.yml`（文风统一、单行进度条检验、键对称与 BOM 校验） | 逻辑脚本 |
| **Wave 3 · Stage 3B (C9)** | 双仓 | 新建 `scripts/check_continuity_protocol_model.py`；适配 `scripts/check_cmf.py`（超事件白名单增 `ffpa_cp.100/200` + `ffpa_cp` 只读/按钮/条件校验）、`scripts/check_compact_v2_model.py`（15→8 与飞地互斥回归）；更新两仓 `README.md`、`AGENTS.md`；执行全量离线门禁；Final Commit | 禁止启动游戏 |

---

## 2. 分单元详细施工规格（GPT Codex Worker 任务卡 C1–C9）

### Phase 0：双仓基线检查与契约冻结（Orchestrator 开工前执行）

1. 分别在 `2050-firefall-core-balance` 与 `ffpa-techres-firefall-setting-adapter` 执行 `git status --short --branch`，确认主分支干净（保留任何无关用户改动，禁止清扫）。
2. 组装本机只读根路径变量（仅作命令参数，严禁硬编码进脚本或数据）：
   ```sh
   STEAM_APPS="$HOME/Library/Application Support/Steam/steamapps"
   GAME="$STEAM_APPS/common/Victoria 3/game"
   WORKSHOP="$STEAM_APPS/workshop/content/529340"
   CMF="$WORKSHOP/3385002128"
   TECHRES="$WORKSHOP/3472248460"
   FIREFALL="$WORKSHOP/3768192009"
   COMPAT="../2050-firefall-v115-compat"
   CONTENT_LOAD="$HOME/Documents/Paradox Interactive/Victoria 3/content_load.json"
   ```
3. 核实基线状态：
   - 在 `2050-firefall-core-balance` 跑 `python3 scripts/check_opening_rebalance.py --game-root "$GAME" --firefall-root "$FIREFALL" --compat-root "$COMPAT" --techres-root "$TECHRES" --load-order "$CONTENT_LOAD"`；
   - 在 `ffpa-techres-firefall-setting-adapter` 跑 `python3 scripts/check_compact_v2_guardrails.py` 与 `python3 scripts/check_compact_v2_model.py`。
4. 核对 §3 全部新增 Tag（`WWA`、`CTY`）、变量、修正、集团 Identity、事件号段在两仓零冲突后派发 Wave 1（4 路并行）。

---

### C1（Wave 1 · Lane 1A · `2050-firefall-core-balance`）：开局世界改造（`WWA`、`WTS` 立足点、自然人口补员与蓝水舰队）

**目标**：在不破坏 `core-balance` 确定性生成与 `check_opening_rebalance.py` 架构的前提下，完成四项开局强化。

**硬性实现要求**：
1. **新建西澳飞地 `WWA`**：
   - 在 `scripts/opening_spec.py` 中注册 `WWA`（同步加入 `SURVIVORS` 与 `TIER2` 保护集合，同步纳入 `common/objectives/tff_objectives.txt` 的 `objective_tff_survivors`）；
   - 定义参数：`color = { 46 112 138 }`、`country_type = recognized`、`tier = principality`、`cultures = { australian }`、`capital = STATE_WESTERN_AUSTRALIA`、`religion = protestant`；
   - 省份划割：在 `STATE_WESTERN_AUSTRALIA` 中从分权国 `K48` 划出以 `city = "x835810"` 与 `port = "x79C4FB"` 为核心的 **12–15 块彼此连通的沿海聚落地块**（使用 `opening_world.py` 的省份邻接图 BFS 算法确保单连通块、含 `city` 与 `port` 枢纽、且 `K48` 剩余地块合法）；
   - 历史国家档案 `common/history/countries/wwa.txt`（或统一并入 `core-balance` 的 `COUNTRY_HISTORY` 生成文件）：调用 `tff_laws_survivor_02 = yes`、`tff_tech_advanced = yes`、挂载 `tff_startup_colonization` / `tff_startup_income_survivor` / `tff_startup_construction_survivor`（均 100 年衰减）；
   - 人口与基础建筑：使 `WWA` 开局总人口精确为 **2,947,600**（合理分布于 `australian` 主文化与少量澳原住民/移民职业结构），配置兵营 20 级、行政中心 8 级、港口 2 级、基础电网/机械/钢/造船/船坞/农业与大学，确保开局经济结构与 `WTS`/`WPT` 同档健康；
   - 配套定制旗帜（`zzzz_ffpa_wwa_flags.txt` + `zzzz_ffpa_wwa_coa.txt`，冷峻深蓝银色南十字与海岸标徽风格）与双语本地化（`WWA`、`WWA_ADJ`：`Western Australian Enclave` / `西澳珀斯飞地`）。
2. **`WTS`（塔斯曼契约）南澳与维多利亚立足点**：
   - 在 `generate_opening_rebalance.py` 中从 `K48` 划给 `WTS`：
     - `STATE_SOUTH_AUSTRALIA`：**2 块相邻沿海地块**（必须包含 `port = "x90DF50"` 或与其同海岸连通的邻接沿海块，确保 `WTS` 获得合法港口接入且不制造孤立飞地），配初始人口约 **74,200** 与 1 级港口；
     - `STATE_VICTORIA`：**2 块相邻沿海地块**（优先包含 `port = "x11C030"` 及临近 1 块沿海省，直面巴斯海峡与塔斯马尼亚共用 `naval_exit_id = 3122`），配初始人口约 **88,600** 与 1 级港口。
   - 复核 `K48` 在 `STATE_SOUTH_AUSTRALIA`（原 205 省）与 `STATE_VICTORIA`（原 62 省）剩余省份连通与人口守恒，无幽灵港口。
3. **5 个低人口飞地有零有整自然补员**：
   - 按 §0.4 A 精确目标人口（`WIS` → `1,243,800`、`WPX` → `2,186,400`、`WFI` → `2,241,700`、`WGL` → `2,164,900`、`WAK` → `2,638,500`）按原有人口职业/文化比例等比缩放增补，避免整数机械感；核对 `WAK` 与 `zzzz_ffpa_alaska_compensation.txt` 叠加后的最终人口总量准确落到 `2,638,500` 附近（误差 < 0.5%）。
4. **12 个沿海飞地显著扩编蓝水舰队 + `building_naval_administration` + 财政补贴**：
   - 生成 `common/history/military_formations/zzzz_ffpa_enclave_fleets.txt`，严格按 §0.4 A 为 12 个沿海飞地（排除纯内陆 `WMN`）使用 `create_military_formation = { type = fleet hq_region = sr:... ... }` 生成舰队（施工前从游戏 `common/strategic_regions/` 复核全部 12 国精确 `sr:` ID）；
   - 在 `00_buildings.txt`（生成器同步写入）为 7 个高科大型沿海飞地（含 `WWA`）各配置 **`building_naval_administration` = 14 级**（`pm_simple_sailor_recruitment`），为 `WIS` 与 4 个中科沿海飞地各配置 **`building_naval_administration` = 8 级**，并按需补足船坞/港务等级（每国 `building_port` ≥ 2–3 级、沿海核心飞地配置适当 `building_military_shipyard`）；
   - 在 `common/static_modifiers/ffpa_enclave_fleet_modifiers.txt` 定义两档 100 年衰减舰队财政补贴并在 `COUNTRY_HISTORY` 挂载：
     - `ffpa_enclave_fleet_subsidy_major`：`country_tax_income_add = 25000`、`country_navy_goods_cost_mult = -0.25`；
     - `ffpa_enclave_fleet_subsidy_mid`：`country_tax_income_add = 18000`、`country_navy_goods_cost_mult = -0.25`；
   - **跨 Mod 核查**：只读检查 `../ffpa-building-pruning/` 脚本确认 `building_naval_administration` 在豁免清单或受军用建筑保护（若会被误清理则在回执中标明以便记录说明，**不得越权写入 `ffpa-building-pruning`**）。
5. **验收标准**：重新运行 `generate_opening_rebalance.py` 并使 `generate_opening_rebalance.py --check` 与升级后的 `check_opening_rebalance.py`（覆盖 13 幸存者、WWA/WTS 连通性与港口、5 国人口目标、12 舰队与海军机构 1.45× 水兵冗余）全部绿灯。

---

### C2（Wave 1 · Lane 1B · `setting-adapter`）：全量静态修正、AI 战略约束、幸存者协定互斥与 15→8、开局州免殖民减速

**职责与导出契约**：
1. **静态修正 `common/static_modifiers/ffpa_cp_modifiers.txt`**（所有图标复用 §4 已核验存在的 `.dds`）：
   - **武装自守和修约磋商期间的扩张限制 3 档**：`ffpa_cp_dormant_restraint_high`、`ffpa_cp_dormant_restraint_mid`、`ffpa_cp_dormant_restraint_low`（数值严守 §0.4 B，**零经贸惩罚、零军备开销惩罚**）；
   - **民用援助 3 档**：`ffpa_cp_dormant_sanctuary_high`、`ffpa_cp_dormant_sanctuary_mid`、`ffpa_cp_dormant_sanctuary_low`（数值严守 §0.4 B，与约束拆分为独立修正以便违规扩张时可单独暂停民用援助！）；
   - **域外殖民州级减速**：`ffpa_cp_quarantine_colony_freeze`（`state_colony_growth_speed_mult = -0.85`）；中、低档位同步提供 `ffpa_cp_quarantine_colony_mid`（`-0.60`）与 `ffpa_cp_quarantine_colony_low`（`-0.35`）；
   - **调阅战前档案 3 选 1（24 月）**：
     - `ffpa_cp_archive_research`（`country_weekly_innovation_max_add = 15`、`country_tech_research_speed_mult = 0.12`）；
     - `ffpa_cp_archive_industry`（`building_group_bg_manufacturing_throughput_add = 0.12`、`building_group_bg_power_throughput_add = 0.15`、`state_construction_mult = 0.10`）；
     - `ffpa_cp_archive_demographics`（`state_birth_rate_mult = 0.12`、`state_pop_qualifications_mult = 0.20`、`state_education_access_add = 0.08`）；
   - **联防物资援助（24 月）**：`ffpa_cp_deterrence_support`（`unit_army_defense_mult = 0.20`、`ship_hull_damage_mult = 0.15`、`building_training_rate_mult = 0.20`）；
   - **暂停民用援助、除名与退约惩罚**：
     - `ffpa_cp_breach_penalty`（36 月：`country_influence_mult = -0.25`、`country_diplomatic_reputation_add = -2`、`country_legitimacy_base_add = -8`）；
     - `ffpa_cp_expelled_stigma`（48 月：`country_prestige_mult = -0.20`、`country_infamy_decay_mult = -0.25`、`country_diplomatic_reputation_add = -3`）；
     - `ffpa_cp_severance_shock`（60 月常规退约：`country_bureaucracy_mult = -0.15`、`country_legitimacy_base_add = -10`、`country_prestige_mult = -0.15`、`country_weekly_innovation_max_add = -10`、`state_turmoil_effects_mult = 0.15`）；
     - `ffpa_cp_severance_shock_summit`（特别全会退约交接期 24 个月：上述减半）；
   - **武装干预、筹建联邦、对等外交三项决议的修正**：`ffpa_cp_awakened_reclamation`、`ffpa_cp_awakened_convergence`、`ffpa_cp_awakened_integration`（数值严守 §0.4 C）；
   - **扩张负担 3 档罚则**：`ffpa_cp_overextension_1`、`ffpa_cp_overextension_2`、`ffpa_cp_overextension_3`（严守 §0.4 C，且无 `country_expenses_add` 混写）；
   - **联邦初建（120 月）**：`ffpa_cp_federation_birth`（`state_incorporation_speed_mult = 0.50`、`country_bureaucracy_mult = 0.15`、`country_authority_add = 150`、`country_prestige_mult = 0.20`）。
2. **开局州免域外殖民减速系统（`ffpa_cp_colony.txt`）**：
   - 导出 `ffpa_cp_record_starting_regions`（`on_game_started` 调用，记录每国开局已持股的 `state_region` 到 `ffpa_cp_starting_state_regions`）；
   - 导出 `ffpa_cp_sync_colony_state`（state scope，供 `on_colony_created` 调用）与 `ffpa_cp_sync_country_colonies`（country scope，用于月度同步以及退约或决议生效时的清理）：仅在武装自守期或修约磋商期且州满足 `is_under_colonization = yes` 且 `NOT = { owner = { is_target_in_variable_list = { name = ffpa_cp_starting_state_regions target = prev.state_region } } }` 时按当前履约程度档位挂载对应 `ffpa_cp_quarantine_colony_*`，否则全部清除。
3. **AI 战略隔离锁（`common/ai_strategies/zzzzzz_ffpa_continuity_protocol.txt`）**：
   - `INJECT:` `ai_strategy_territorial_expansion`、`ai_strategy_colonial_expansion`、`ai_strategy_world_revolution`：若国家处于武装自守期（`has_variable = ffpa_cp_membership` 且 `global_var:ffpa_cp_phase ?= 1`），权重 `multiply = 0.01`（彻底锁死 AI 武装自守期不主动开疆拓土）；武装干预决议生效后（`global_var:ffpa_cp_phase ?= 3` 且 `global_var:ffpa_cp_route ?= 1`），权重 `multiply = 2.5`（允许 AI 展开武装干预）！
   - `INJECT:` `ai_strategy_industrial_expansion` / `ai_strategy_maintain_power_balance`：武装自守期 `multiply = 2.0`，促使 AI 飞地专心内建种田。
4. **幸存者协定互斥与成立门槛 15 → 8**：
   - 修改 `common/scripted_triggers/zzzz_ffpa_survivor_compact.txt` 中的 `ffpa_sc_eligible`：新增 `NOT = { has_variable = ffpa_cp_membership }`（霍巴特协约现任成员国不得发起或加入幸存者协定；一旦退约、被除名、霍巴特协约解散或路线③对等外交清除 `ffpa_cp_membership` 即可立刻参与！）；
   - 修改 `common/scripted_triggers/ffpa_sc_v2_core.txt` 中的 `ffpa_sc_v2_founding_ready`：将 `global_var:ffpa_sc_eligible_tech_count >= 15` 调整为 **`>= 8`**（仍保持 `ffpa_sc_eligible_major_count >= 3`）。

---

### C3（Wave 1 · Lane 1C · `setting-adapter`）：2 套专属国家集团（Identity + Principles）与联合自由邦 `CTY`

**职责与导出契约**：
1. **2 套路线专属 `power_bloc_identity`（`common/power_bloc_identities/ffpa_cp_identities.txt`）**：
   - **`identity_ffpa_cp_hegemony`（协约同盟 / Hobart Alliance）**：
     - `visible` & `possible`：仅限 `has_variable = ffpa_cp_membership` 且 `global_var:ffpa_cp_phase ?= 3` 且 `global_var:ffpa_cp_route ?= 1` 且 `this ?= global_var:ffpa_cp_prime_node`；
     - `can_join`：允许霍巴特协约成员国或领袖附庸或被强制加入的废土国；
     - `power_bloc_modifier`：含 `power_bloc_mandate_progress_per_great_power_member_add = 10`、`power_bloc_mandate_progress_per_major_power_member_add = 5`、`power_bloc_cohesion_per_member_add = -1`、`power_bloc_income_transfer_to_leader_factor = 0.05`；
     - `leader_modifier`：`country_prestige_from_army_power_projection_mult = 0.15`、`country_prestige_from_navy_power_projection_mult = 0.15`、`country_diplomatic_play_maneuvers_add = 15`；
     - `cohesion` 取决于领袖国陆军和海军力量投射占比、附属国的低独立倾向和缔约国占比。
     - **不加 `has_dlc_feature = power_bloc_features` 门锁**，兼容无 DLC 环境。
   - **`identity_ffpa_cp_directorate`（协约经济共同体 / Hobart Economic Community）**：
     - `visible` & `possible`：仅限 `has_variable = ffpa_cp_membership` 且 `global_var:ffpa_cp_phase ?= 3` 且 `global_var:ffpa_cp_route ?= 2` 且 `this ?= global_var:ffpa_cp_prime_node`；
     - `can_join`：**严格封闭**——仅限 `OR = { has_variable = ffpa_cp_membership is_subject_of = scope:power_bloc.power_bloc_leader }`（限霍巴特协约成员国及领袖国的附属国）；
     - `power_bloc_modifier`：`power_bloc_customs_union_bool = yes`、`power_bloc_allow_port_access_bool = yes`、`power_bloc_disallow_war_bool = yes`、`power_bloc_allow_wider_migration_area_bool = yes`、`power_bloc_cohesion_add = 15`、`power_bloc_mandate_progress_per_great_power_member_add = 10`、`power_bloc_mandate_progress_per_major_power_member_add = 6`；
     - `participant_modifier`：`country_join_power_bloc_member_in_defensive_plays_bool = yes`、`state_trade_capacity_mult = 0.10`；
     - `cohesion` 取决于成员国平均生活水平、成员国平均已研究科技数与核心成员占比。
2. **2 组专属 3 阶 Principles（`ffpa_cp_principle_groups.txt` + `ffpa_cp_principles.txt`）**：
   - **远征指挥 `principle_group_ffpa_cp_reclamation`**（`primary_for_identity = identity_ffpa_cp_hegemony`，`unlocking_identity = identity_ffpa_cp_hegemony`）：
     - `principle_ffpa_cp_reclamation_1 / _2 / _3` 对应「联合参谋组」「远洋补给网」「联合指挥部」，逐级增强陆军进攻（`+5%/+10%/+15%`）、海军伤害（`+5%/+10%/+15%`）、附庸自由度压制（`-0.05/-0.10/-0.15`）与宗主收入转款（`+5%/+10%/+15%`）。
   - **跨洋协作 `principle_group_ffpa_cp_convergence`**（`primary_for_identity = identity_ffpa_cp_directorate`，`unlocking_identity = identity_ffpa_cp_directorate`）：
     - `principle_ffpa_cp_convergence_1 / _2 / _3` 对应「货单互认」「统一生产标准」「共同技术局」，逐级增强港口吞吐（`+10%/+20%/+30%`）、公司上限与吞吐（2/3 级 `+1` 公司、吞吐 `+5%/+10%`）、科技传播与创新上限（`+10/+15/+20`），并被 C5 读取用于加速联邦筹备进度月增（1/2/3 级分别 `+0.5/+1.0/+1.8/月`）！
3. **集团成立与全员联动脚本（`ffpa_cp_power_bloc.txt`）**：
   - 导出 `ffpa_cp_can_form_bloc`（触发器）与 `ffpa_cp_form_exclusive_bloc`（效果）：
     - 若发起国已在外部集团中，先 `leave_power_bloc = yes`；
     - 依路线创建对应专属 Identity + 对应 1 级 primary principle（若 `has_dlc_feature = power_bloc_features` 则可按原版规则在后续开放额外槽位，绝不触发 `blocking_identity` 冲突）；
     - 标记 `set_global_variable = { name = ffpa_cp_bloc_created value = 1 }`、`set_global_variable = { name = ffpa_cp_bloc_months value = 0 }`、`set_global_variable = { name = ffpa_cp_bloc_leader value = this }`；
     - 遍历全部其余霍巴特协约现任成员国：AI 成员若在其他集团先退旧集团后直接 `join_power_bloc = prev`；人类非领袖成员收到确认事件（由 C7 的 `ffpa_cp.110` 承接）。
4. **联合自由邦 `CTY`（`ffpa_cp_countries.txt` / `ffpa_cp_dynamic_names.txt` / `ffpa_cp_flag_definitions.txt` / `ffpa_cp_flags.txt`）**：
   - Tag `CTY`：`color = { 34 62 98 }`、`country_type = recognized`、`tier = hegemony`、`cultures = { australian new_zealander anglo_american german_american }`（建国时动态 `add_primary_culture` 吸收全部实际并入飞地的主流文化）、`capital = STATE_NORTH_ISLAND`（`change_tag = CTY` 会保留发起国原首都，此处仅作兜底定义）、`religion = protestant`；
   - `CTY` 基础国名与默认、技术官僚制、委员会共和制、君主制、公司制五个动态分支均显示「联合自由邦 / United Free States」，形容词统一为「自由邦 / Federal」。保留分支触发器、优先级、各自的本地化键和专属深蓝银白旗帜。开局国名不变。

---

### C4（Wave 1 · Lane 1D · `setting-adapter`）：霍巴特协约核心状态机、双仪表、4 项本国事务、退约、违规扩张与联防

**职责与导出契约**（全部接口在 §3 冻结）：
1. **初始化与 12/13 飞地动态纳管（`ffpa_cp_initialize`）**：
   - 幂等防重入（检查 `has_global_variable = ffpa_cp_initialized`），同版读档绝不重置进度；
   - 初始成员列表：遍历 12 基础 `W*` + `c:WWA ?= { ... }`；存在且独立的国家写入 `set_variable = ffpa_cp_membership`，设置初始层级（8/7 高科国 `ffpa_cp_tier = 2` 核心成员；5 中科国 `ffpa_cp_tier = 1` 普通成员）、初始默认立场 `ffpa_cp_stance`（内陆 `WMN` 与陆军较强的成员国偏路线①或②、高科技岛屿成员国偏路线②、实行开放政策的成员国偏路线③，保证开局既有张力又不会一边倒）、调用 `ffpa_cp_record_starting_regions = yes`、挂载初始扩张限制与民用援助修正；
   - 初始化全局状态：`ffpa_cp_phase = 1`（武装自守期）、`ffpa_cp_integrity = 85`、`ffpa_cp_awakening = 0`、`ffpa_cp_route = 0`、`ffpa_cp_months_elapsed = 0`、`ffpa_cp_low_integrity_months = 0`、`ffpa_cp_fracture_months = 0`、`ffpa_cp_awakening_breach_cd = 0`；计算初始席次 `ffpa_cp_rebuild_standing`。
2. **各国席次（`ffpa_cp_rebuild_standing`）**：
   - 使用 `ffpa_cp_standing_score`（script_value）：`prestige × 0.15 + gdp_millions × 2.5 + tech_count × 0.4 + naval_army_projection_term + var:ffpa_cp_contribution_points`（玩家可通过调阅战前档案、提供联防物资或争取他国支持获得 `ffpa_cp_contribution_points`，提高会内威信，取得核心席位后可竞逐首席）；
   - 按 `has_global_variable` 安全守卫排序，写入 `global_var:ffpa_cp_prime_node`（首席国，核心成员中会内威信最高）、`global_var:ffpa_cp_second_node`（次席国，核心成员中会内威信第二，供退约限制与领袖顺延使用）及全局有序成员列表 `ffpa_cp_ranked_members`（供 CMF GUI 展示）。
3. **月度总脉冲（`ffpa_cp_monthly_pulse`）**：
   - 仅由全局 `on_monthly_pulse` 独占驱动（防每国重复扣减）：
     - 递减所有成员的冷却与惩罚计时器（档案调阅、加强履约检查、倡议修约、违规扩张衰减、联防物资援助）；
     - 推进 `ffpa_cp_months_elapsed`、刷新履约程度与修约压力（严格按 §0.4 C 公式）；
     - 同步所有成员的扩张限制/民用援助档位与域外殖民减速 `ffpa_cp_sync_country_colonies`；
     - 检测阶段跃迁（阶段 I → II 修约磋商期、修约磋商期第 6/18/30/42 月分派 4 场思潮事件、阶段 II → III 触发 `ffpa_cp_resolve_summit`）；
     - 检测解散条件（`integrity < 15` 连续 24 月或活跃成员 `< 3` → 调用 `ffpa_cp_dissolve_collapse`）；
     - 刷新各国席次与本国日志/CMF 公共页同步（所有 CMF 同步放 `hidden_effect`）。
4. **4 项本国事务（`ffpa_cp_actions.txt`）**：
   - `ffpa_cp_do_archive_sync`（36 月冷却，花费少量官僚/财政，3 选 1 挂载 24 月 `ffpa_cp_archive_*`，同时 `+15` 贡献分）；
   - `ffpa_cp_set_stance`（随时可切换本国立场 `1/2/3`，12 月切换冷却）与 `ffpa_cp_lobby_node`（修约磋商期可花影响力争取符合条件且立场不同的 AI 成员国支持本国提案，同时 `+12` 贡献分）；
   - `ffpa_cp_reinforce_quarantine`（48 月冷却，花官僚/权威，履约程度 `+6`、修约压力 `-3`、`+10` 贡献分）与 `ffpa_cp_catalyze_awakening`（48 月冷却，花影响力，修约压力 `+7`、`+15` 贡献分）；
   - `ffpa_cp_promote_core_node`（普通成员达到主要列强或研究 ≥240 项科技 / GDP 达标后可一次性晋升为 `ffpa_cp_tier = 2` 核心成员，在特别全会上有 `2×` 票重，并可竞逐首席）。
5. **主动退约（`ffpa_cp_can_voluntary_exit` & `ffpa_cp_execute_exit`）**：
   - 常规退约四项硬门槛：① `months_elapsed >= 120` 或 `phase >= 2` 或 `integrity < 50`；② 和平且未破产；③ 主要列强以上或 GDP 达标或拥有 ≥2 完整州；④ `NOT = { has_law_or_variant = law_type:law_isolationism }` 且 `NOT = { has_law_or_variant = law_type:law_closed_borders }`；
   - 执行退约：移除 `ffpa_cp_membership`、设置永久 `ffpa_cp_exited_forever`、剥离全部扩张限制/民用援助/殖民减速修正、挂 60 月 `ffpa_cp_severance_shock`（特别全会窗口为 24 月 `ffpa_cp_severance_shock_summit`）、首都加激进派、与所有留任成员关系 `-40`（特别全会窗口 `-25`）、全局 `integrity -12` / `awakening +10`、立即刷新排名与协定资格。
6. **违规扩张追责（`ffpa_cp_breach.txt`）与联防求援（`ffpa_cp_deterrence.txt`）**：
   - `ffpa_cp_on_diplomatic_play_started`（由 `on_diplomatic_play_started` 调用）：
     - **违规扩张分支**：若 `scope:initiator` 为武装自守期成员（`phase = 1`），且目标为非分散的外部国家（或另一霍巴特协约成员国），且博弈属于征服/吞并/附庸/领土夺取类 → 立即扣 `integrity -10`、`awakening +8`，发起国 `ffpa_cp_breach_count +1`（设 120 月计数窗口）：第 1 次触发 `ffpa_cp.105` 挂 36 月 `ffpa_cp_breach_penalty` 并暂停民用援助、与全员关系 `-30`；第 2 次触发 `ffpa_cp.106` **永久除名**并挂 48 月 `ffpa_cp_expelled_stigma`！
     - **联防求援分支**：若 `scope:target` 为霍巴特协约现任成员国（`phase = 1` 或 `2`）且 `scope:initiator` 为外部非成员国家 → 若 12 月防刷冷却已过，全局 `awakening +12`、`integrity -6`，设置 `ffpa_cp_deterrence_target = scope:target`（持续 24 月），向全体其余霍巴特协约现任成员国派发联防求援事件 `ffpa_cp.107`（可选拨款增援为受袭国挂 `ffpa_cp_deterrence_support` 并赚 `+20` 贡献分，且 AI 成员获得对被袭方的高协防倾向）。

---

### Sync Gate 1（Wave 1 全部通过后由单卡整合）

1. 新建 `common/on_actions/ffpa_continuity_protocol.txt`，挂接：`on_game_started`（`ffpa_cp_initialize`）、`on_monthly_pulse`（`ffpa_cp_monthly_pulse`）、`on_colony_created`（`ffpa_cp_sync_colony_state`）、`on_diplomatic_play_started`（`ffpa_cp_on_diplomatic_play_started`）、`on_become_subject`（成员沦为非成员附庸时除名）、`on_state_owner_change`（监测外部夺地触发 `awakening +12`）。
2. 在 `common/scripted_effects/ffpa_sc_v2_core.txt` 的 `ffpa_sc_v2_found` 末尾补充一行 `ffpa_cp_on_compact_founded = yes`（当幸存者协定首次建立时，一次性推进 `ffpa_cp_awakening +18` 并触发修约磋商通知标记）。
3. 验证 Wave 1 双仓括号平衡、无重复键及 `core-balance` 开局检查全绿，打 **Checkpoint Commit #1**，随后释放 Wave 2（3 路并行）。

---

### C5（Wave 2 · Lane 2A · `setting-adapter`）：特别全会三项提案、组建联合自由邦 `CTY`、扩张负担与 AI 退约限制

**核心实现**：
1. **特别全会裁决（`ffpa_cp_resolve_summit`）**：
   - 按成员当前立场加权计票（`ffpa_cp_tier = 2` 核心成员 `2` 票，`tier = 1` 普通成员 `1` 票；首席国平票时享有 `+0.5` 决胜权），锁定唯一胜出路线 `global_var:ffpa_cp_route = 1 / 2 / 3`；
   - 全员弹出居中超事件 **`ffpa_cp.100`**；
   - **全会异议与 AI 退约限制**：
     - 人类玩家若立场与胜出路线不符，在 `ffpa_cp.108` 自由选择留任或减轻处罚后退约；
     - **占据首席（`ffpa_cp_prime_node`）或次席（`ffpa_cp_second_node`）的 AI 不得在特别全会退约**。其余 AI 只有在立场同决议严重冲突且达到退出门槛时方可退约，每次全会最多 `2` 国。退约国与其余成员国一律停战 **5 年（`create_truce`）**。
2. **路线①武装干预与扩张负担（`ffpa_cp_overextension.txt`）**：
   - 全员解除扩张限制与域外殖民减速，挂载 `ffpa_cp_awakened_reclamation`；
   - 每月按非主流文化新占/未整合外部州数与高恶名（`≥50`）透明刷新每国 `ffpa_cp_overextension`（`0–100`），自动切换 `ffpa_cp_overextension_1/2/3`，超过 60 时触发一次扩张负担危机抉择事件 `ffpa_cp.111`（可选择地方留税减负或地方军管）；
   - 若幸存者协定已成立，首次碰撞触发外交对峙事件 `ffpa_cp.109`（降低双方关系、为协定方注入警觉并开放冷战对抗）。
3. **路线②筹建联邦与组建联合自由邦 `CTY`（`ffpa_cp_convergence.txt`）**：
   - 全员挂载 `ffpa_cp_awakened_convergence`，首席国解锁建立 `identity_ffpa_cp_directorate`（若 24 月未建则权限顺延给 `ffpa_cp_second_node`）；
   - 集团存续月数 `ffpa_cp_bloc_months` 达 **`36`** 且 `power_bloc.current_cohesion_number >= 70` 后，开启「联邦筹备进度 `ffpa_cp_convergence_progress`（`0→100`）」（每月受集团凝聚力、核心原则等级 `1/2/3` 及领袖「拨款起草联邦章程」按钮驱动，正常 3–5 年推进至 `100`）；
   - 满 `100` 后由领袖国提交联邦草案（`ffpa_cp_launch_grand_convergence`）：
     - 向所有非领袖国玩家先发 `ffpa_cp.112`。可维持现状、退约并签署停战协定，或由独立且会内威信至少为领袖国 85% 的玩家争取组建联邦。**严禁对玩家执行 `annex` 或 `annex_with_incorporation`**。
     - 对所有同意留任的 AI 成员（及全员皆为 AI 时的其余 AI 成员）：领袖依次收集其全部主文化并执行 `add_primary_culture`，转移其全部附庸宗主权，执行 `annex_with_incorporation`；
     - 领袖执行 `change_tag = CTY`，挂载 120 月 `ffpa_cp_federation_birth`，全图播报居中超事件 **`ffpa_cp.200`**，协约标记 `ffpa_cp_unified = 1`。
4. **路线③终局（对等外交）**：
   - 立即移除全部成员的 `ffpa_cp_membership` 互斥锁（改记历史标记 `ffpa_cp_alumni_integration` 以供 36 月过渡档案页与 10 年红利展示），颁发 120 月 `ffpa_cp_awakened_integration`；
   - 若幸存者协定已成立，为协定注入公信力 `+10` 并向各飞地发特别免冷却入会照会事件 `ffpa_cp.113`；若尚未成立，飞地立即计入幸存者协定 8 国建会池；36 个月后霍巴特协约解散（`phase = 4`）。
5. **AI 全周期决策（`ffpa_cp_ai.txt` & `ffpa_cp_ai.txt` script_values）**：
   - 武装自守期 AI 定期按财政/科技理性执行「调阅战前档案」「联防物资援助」「取得核心席位」；
   - **武装自守期 AI 几乎绝不主动退约**（仅当 `integrity < 25` 且法律已全面开放时保留极低月度概率，杜绝莫名其妙退约）；
   - 修约磋商期 AI 立场打分强锚定排名前 2 核心成员与玩家游说值，确保格局稳定有戏而非一盘散沙；
   - 决议生效后首席 AI 在 6 个月内果断成立对应专属国家集团，并在路线②达标后有序筹建联邦。

---

### C6（Wave 2 · Lane 2B · `setting-adapter`）：CMF 第二平行组织面板、本国日志、单行进度条与只读 SGUI

**核心实现**（100% 沿用本仓 `ffpa_compact_cmf*.gui` 原生深色卡片体系与只读零副作用铁律）：
1. **CMF 组织注册（`common/journal_entry_groups/ffpa_cp_cmf.txt` + `common/journal_entries/ffpa_cp_cmf.txt`）**：
   - 独立分组 `je_group_ffpa_cp_cmf`（`context = none`，`themed = yes`），在初始化时调用 `com_add_journal_group_to_interorg_list_and_hide_from_journal = { name = je_group_ffpa_cp_cmf }` 与 `com_activate_interorg_sidebar = yes`，确保在 CMF 侧栏与「幸存者协定」干净并列显示，**绝不污染普通国家日志页**；
   - 公共无上下文日志 `ffpa_cp_cmf_organization`：`should_be_involved` 包装 `ffpa_cp_member = yes`，`should_show_when_not_involved` 包装 `has_global_variable = ffpa_cp_initialized` 且 `NOT = { global_var:ffpa_cp_phase ?= 4 }`；挂载 `ffpa_cp_integrity_bar` 与 `ffpa_cp_awakening_bar` 两条原生单行进度条（`desc` 严禁 `\n`）。
2. **双标签只读深色卡片公共页（`gui/ffpa_cp_cmf.gui` + `gui/ffpa_cp_cmf_details.gui`）**：
   - **标签 1「议定书与各国立场」**显示当前阶段、履约程度、修约压力、三项提案的加权票数和全部 12/13 国的席位，标明核心成员、普通成员、当前立场、违规扩张、退约及并入状态。
   - **标签 2「席次、联防与联邦筹备」**显示各国席次，标明首席国与次席国，列出联防求援、集团存续月数与凝聚力，并在筹建联邦时显示联邦筹备进度 `ffpa_cp_convergence_bar`。
   - 公共页仅含本地切换标签与跳转本国日志，**全部 `scripted_guis`（`ffpa_cp_cmf.txt`、`ffpa_cp_dashboard.txt`）严禁出现任何 `effect` 块**！
3. **单条常驻本国日志 `ffpa_cp_national`（`common/journal_entries/ffpa_cp_national.txt` + `common/scripted_buttons/ffpa_cp_buttons.txt`）**：
   - 严格使用 `should_be_pinned_by_default_uninvolved_or_context = yes`；可见与激活均绑定 `ffpa_cp_member = yes`（采用与 `ffpa_sc_national` 一致的防重复补挂守卫）；
   - 九项操作均带 `#lore` 简述与 `possible` 条件提示，隐藏脚本变量。① 调阅战前档案。② 支持武装干预。③ 支持筹建联邦。④ 支持对等外交。⑤ 审议《霍巴特议定书》，可选「加强履约检查」或「倡议修约」，也可返回本国事务。⑥ 争取他国支持（修约磋商期）。⑦ 取得核心席位（符合条件的普通成员）。⑧ 组建国家集团、拨款起草联邦章程或提交联邦草案，按建盟资格与筹备进度显示。⑨ 永久退出霍巴特协约，展示 4 项条件与 60 个月退约冲击。

---

### C7（Wave 2 · Lane 2C · `setting-adapter`）：2 超事件 + 12 标准抉择事件与双语初稿

**全抉择事件清单（`events/ffpa_cp_events.txt`，严禁任何单按钮“知悉”空壳弹窗）**：

| 事件 ID | 窗口类型 | 触发时机 | 玩家真实政治/战略抉择（≥2 选项，均直接列出具体效果） |
|---|---|---|---|
| `ffpa_cp.100` | **居中超事件** (`event_window_superevent_modern`) | 特别全会决定路线 | 按表决结果显示「霍巴特协约授权武装干预」「霍巴特协约通过联邦筹建案」或「霍巴特协约接受对等外交原则」。可优先落实决议，或分批换岗、照常发放物资。 |
| `ffpa_cp.200` | **居中超事件** (`event_window_superevent_modern`) | 联合自由邦 `CTY` 成立 | 建国方收到「建国宣言」，选择远洋舰队部署或跨洋运输工程。外部收到「新政府的第一份公报」，选择承认或暂缓承认。 |
| `ffpa_cp.101` | 标准事件 | 修约磋商第 6 个月「最后一套轴承」 | 为中继站拨款可增加贡献分和履约程度。武装取货或向外采购会提高修约压力，分别倾向武装干预或对等外交。 |
| `ffpa_cp.102` | 标准事件 | 修约磋商第 18 个月「大使的头衔」 | 重申管辖权或维持缔约国专线会提高履约程度，分别倾向武装干预或筹建联邦。试用专线降低履约程度，倾向对等外交。 |
| `ffpa_cp.103` | 标准事件 | 修约磋商第 30 个月「失窃的校准表」 | 撤销权限、逐卷稽核会占用行政资源并提高履约程度。收取民用许可费会提高修约压力。 |
| `ffpa_cp.104` | 标准事件 | 修约磋商第 42 个月「三份申请」 | 登岸演习、联合护航和民运分别倾向武装干预、筹建联邦、对等外交，影响军队、实业家与知识分子或中层人口的支持。 |
| `ffpa_cp.105` | 标准事件 | 武装自守期「首次违规扩张」 | 接受暂停民用援助 36 个月并保留席位，或永久退出霍巴特协约。退约不撤销处罚。 |
| `ffpa_cp.106` | 标准事件 | 武装自守期再次违规「永久除名通知」 | 除名处分持续 48 个月，扩张与申请加入幸存者协定不再受议定书限制。可保留档案，或出资移交档案使关系损失减半。 |
| `ffpa_cp.107` | 标准事件 | 联防求援「一份军需清单」 | 拨款装运物资，受援国获得 24 个月联防物资援助，本国 `+20` 贡献分。只发谴责照会则降低关系与贡献分。 |
| `ffpa_cp.108` | 标准事件 | 特别全会「保留意见」 | 立场与决议不符的玩家可撤回异议并执行决议，或永久退约，承受 24 个月退约冲击并与其余成员国停战 5 年。 |
| `ffpa_cp.109` | 标准事件 | 武装干预与幸存者协定「签发国」 | 坚持战前许可优先并动员会降低与理事国的关系。暂缓裁定则维持通关，获得行政力与贸易容量加成。 |
| `ffpa_cp.110` | 标准事件 | 集团成立「加入国家集团的邀请」 | 非领袖国玩家可接受邀请或暂缓加入，均保留霍巴特协约席位。 |
| `ffpa_cp.111` | 标准事件 | 武装干预「积压的申诉」 | 扩张负担首次超过 `60` 时可让地方裁决并留税以减负，或实行地方军管，承受更高的动乱与行政成本。 |
| `ffpa_cp.112` | 标准事件 | 筹建联邦「联邦章程草案」 | 维持现状、和平退约，或由符合独立与会内威信门槛（领袖国的 85%）的玩家争取组建联合自由邦 `CTY`。未答复和落选的玩家不会被并入。 |
| `ffpa_cp.113` | 标准事件 | 对等外交「幸存者协定的特别邀请」 | 幸存者协定成立后，可接受免除再入会等待期的邀请，或谢绝邀请、日后按通常条件申请。 |

> 注：「调阅战前档案」对应标准抉择事件 `ffpa_cp.114`，可选实验记录、设备图纸或保健与培训资料。所有事件必须满足中文正文 ≥ 25 字、英文 ≥ 75 字符、零 `desc`/`option.name` 撞键、UTF-8 BOM 与双语 100% 键对称。

---

### Sync Gate 2（Wave 2 全部通过后由单卡整合）

1. 完善 `common/on_actions/ffpa_continuity_protocol.txt`，确认 Wave 1 + Wave 2 全部状态机、扩张负担刷新、集团月计数、联邦筹备及 CMF/本国日志刷新闭环贯通。
2. 逐条核对 C5/C6/C7 的跨模块调用（按钮 → 效果 → 事件 → 自定义本地化 → GUI 数据绑定），确保零未定义键、零非只读 SGUI、零进度条换行。
3. 打 **Checkpoint Commit #2**，释放 Wave 3。

---

### C8（Wave 3 · Stage 3A · 双仓本地化）：2050 冷峻技术官僚文风清扫与双语一致性

- 组织称「霍巴特协约」，签署、修订或违反的文件称《霍巴特议定书》。行文按场合使用「缔约国」「成员国」「各国政府」。两组织同场时写明「霍巴特协约」和「幸存者协定」。规则用语与日志、事件、集团和国家名称保持一致。
- 校验全部 `localization/{english,simp_chinese}/ffpa_cp*_l_*.yml` 与 `core-balance` 的 `ffpa_wwa_enclave_l_*.yml`：UTF-8 BOM、零缺键、零多余键、进度条 `desc` 展开后单行零 `\n`、英文/中文呈现完全相同的数字与动态作用域引用。

---

### C9（Wave 3 · Stage 3B · 双仓验收、仿真脚本与文档更新）

1. **新增独立状态机离线仿真回归 `scripts/check_continuity_protocol_model.py`**，实跑真实脚本分支覆盖以下 **10 项核心边界场景**：
   - ① 13 飞地（含 `WWA`）与 12 飞地（无 `WWA`）双模式初始化与同版读档幂等；
   - ② 开局州（含 `WTS` 的南澳/维多利亚、`WAK` 的阿拉斯加/育空、`WWA` 的西澳）殖民 0 减速，域外新殖民地精确挂 `-85%`（中档 `-60%` / 低档 `-35%`），退约或决议生效即时清除；
   - ③ 武装自守期零经贸惩罚、零军备开销惩罚，且民用援助（含 `+20%` 生育率）按履约程度三档正确缩放；
   - ④ 违规扩张追责：第 1 次扣履约程度/涨修约压力/停民用援助 36 月，第 2 次永久除名并挂 48 个月的除名处分；
   - ⑤ 常规退约 4 项条件校验 + 不可逆 + 60 月退约冲击 + 立刻解除幸存者协定互斥；
   - ⑥ 联防求援触发、增援 Buff 与贡献分累计；
   - ⑦ 修约磋商期与特别全会按核心成员 2 票、普通成员 1 票计票。**首席国与次席国由 AI 控制时不得退约**，其他 AI 在全会退约的合计最多 2 国，退约后停战 5 年。
   - ⑧ 路线①协约同盟 + 扩张负担 4 档升降 + 幸存者协定冷战碰撞；
   - ⑨ 路线②协约经济共同体（无 DLC 兼容）+ 36 月/凝聚力 70/联邦筹备进度 100 组建 `CTY`（含主流文化继承 + **人类非领袖玩家绝对不被 AI 强吞**）；
   - ⑩ 路线③对等外交立即解禁幸存者协定、注入公信力 `+10` 并验证幸存者协定 **8 国（含 ≥3 主要/列强）新门槛与活跃飞地互斥**。
2. **既有脚本同步适配**：
   - 更新 `scripts/check_cmf.py`：超事件白名单增补 `ffpa_cp.100`、`ffpa_cp.200`；同步校验 `ffpa_cp_cmf_organization`、`ffpa_cp_national`、只读 SGUI、所有 `ffpa_cp_*` 按钮与无裸变量条件；
   - 更新 `scripts/check_compact_v2_model.py`：成立门槛断言由 `15` 更新为 `8`，补充霍巴特协约现任成员国不计入 `ffpa_sc_eligible` 的回归用例。
3. **运行双仓全量离线门禁（§5 清单 100% 绿灯）**，同步更新 `ffpa-techres-firefall-setting-adapter` 的 `README.md` / `AGENTS.md` 与 `2050-firefall-core-balance` 的 `README.md` / `AGENTS.md`，检查 `git diff --check` 后提交 Final Commit。

---

## 3. 冻结接口契约注册表（防跨 Lane 命名漂移）

| 类别 | 冻结前缀 / 精确标识符 | 归属单元 |
|---|---|---|
| **新增国家 Tag** | `WWA`（西澳珀斯飞地，`core-balance`）；`CTY`（联合自由邦，`setting-adapter`） | C1 / C3 |
| **全局变量** | `ffpa_cp_initialized`、`ffpa_cp_phase` (`1`武装自守期/`2`修约磋商期/`3`决议生效/`4`霍巴特协约解散)、`ffpa_cp_integrity` (`0-100`)、`ffpa_cp_awakening` (`0-100`)、`ffpa_cp_route` (`0/1/2/3`)、`ffpa_cp_months_elapsed`、`ffpa_cp_fracture_months`、`ffpa_cp_low_integrity_months`、`ffpa_cp_archive_months`、`ffpa_cp_prime_node`、`ffpa_cp_second_node`、`ffpa_cp_bloc_created`、`ffpa_cp_bloc_months`、`ffpa_cp_bloc_leader`、`ffpa_cp_convergence_progress` (`0-100`)、`ffpa_cp_unified`、`ffpa_cp_deterrence_target`、`ffpa_cp_deterrence_months`、`ffpa_cp_compact_bonus_applied`、`ffpa_cp_rank_cursor` | C4 / C5 |
| **全局列表** | `ffpa_cp_ranked_members`、`ffpa_cp_exited_members` | C4 |
| **国家变量 / 列表** | `ffpa_cp_membership`、`ffpa_cp_exited_forever`、`ffpa_cp_tier` (`1`普通成员/`2`核心成员)、`ffpa_cp_stance` (`1/2/3`)、`ffpa_cp_contribution_points`、`ffpa_cp_standing_cached`、`ffpa_cp_breach_count`、`ffpa_cp_breach_penalty_months`、`ffpa_cp_archive_cd`、`ffpa_cp_stance_cd`、`ffpa_cp_action_cd`、`ffpa_cp_overextension`、`ffpa_cp_alumni_integration`；列表 `ffpa_cp_starting_state_regions` | C2 / C4 / C5 |
| **核心触发器** | `ffpa_cp_member`、`ffpa_cp_is_core_node`、`ffpa_cp_is_prime_node`、`ffpa_cp_is_top_two_node`、`ffpa_cp_can_voluntary_exit`、`ffpa_cp_can_promote_core`、`ffpa_cp_can_form_bloc`、`ffpa_cp_can_launch_convergence`、`ffpa_cp_is_starting_region` | C2 / C3 / C4 / C5 |
| **核心效果入口** | `ffpa_cp_initialize`、`ffpa_cp_monthly_pulse`、`ffpa_cp_rebuild_standing`、`ffpa_cp_record_starting_regions`、`ffpa_cp_sync_colony_state`、`ffpa_cp_sync_country_colonies`、`ffpa_cp_on_diplomatic_play_started`、`ffpa_cp_on_compact_founded`、`ffpa_cp_execute_exit`、`ffpa_cp_resolve_summit`、`ffpa_cp_form_exclusive_bloc`、`ffpa_cp_launch_grand_convergence`、`ffpa_cp_refresh_overextension`、`ffpa_cp_refresh_cmf`、`ffpa_cp_refresh_country` | C2 / C3 / C4 / C5 / C6 |
| **国家集团 ID** | 身份：`identity_ffpa_cp_hegemony`、`identity_ffpa_cp_directorate`；原则组：`principle_group_ffpa_cp_reclamation`（`_1/_2/_3`）、`principle_group_ffpa_cp_convergence`（`_1/_2/_3`） | C3 |
| **日志与进度条** | 分组：`je_group_ffpa_cp_cmf`；公共日志：`ffpa_cp_cmf_organization`；本国日志：`ffpa_cp_national`；进度条：`ffpa_cp_integrity_bar`、`ffpa_cp_awakening_bar`、`ffpa_cp_convergence_bar` | C6 |
| **事件号段** | 命名空间 `ffpa_cp`：超事件 `.100`、`.200`；抉择事件 `.101`–`.114` | C7 |

---

## 4. 已核验本地安全占位美术资产 & 可选美术升级清单

代码施工波次（Wave 1–3）**严禁引用尚未生成的 `.dds` 路径**，必须全部使用以下已在本机核验存在的贴图：

| 用途 | 本机已核验安全路径（代码波次直接使用） | 后续可选专属美术升级（独立美术波次） |
|---|---|---|
| CMF 组织分组背景图 | `gfx/interface/illustrations/journal/ffsc_je_group_illu_reconstruction_compact.dds` | 独立制作冷蓝海岛档案室横幅 `ffcp_je_group_illu_continuity_protocol.dds` |
| 组织/日志主徽标 | `gfx/interface/icons/invention_icons/pan_nationalism.dds` 或 `gfx/interface/icons/ffsc_icons/ffsc_icon_compact_seal.dds` | 定制冷灰银蓝六边形经纬火种徽章 `ffcp_icon_protocol_seal.dds` |
| 路线①集团 Identity 图标 / 背景 | `gfx/interface/icons/central_identity_pillars_icons/military_treaty_organization.dds` / `gfx/interface/power_blocs/backgrounds/pb_background_generic.dds` | 定制协约同盟图标 |
| 路线②集团 Identity 图标 / 背景 | `gfx/interface/icons/central_identity_pillars_icons/ideological_union.dds` / `gfx/interface/power_blocs/backgrounds/pb_background_generic.dds` | 定制协约经济共同体图标 |
| 专属原则组 1 / 2 图标 | `gfx/interface/icons/principles_icons/ffpa_cp_principle_reclamation.dds`、`gfx/interface/icons/principles_icons/ffpa_cp_principle_convergence.dds` | 2026-12-26 已接入远征指挥和跨洋协作专图，每组三级共用 |
| 静态修正图标 | 复用本仓 `gfx/interface/icons/ffsc_icons/ffsc_icon_*.dds` 与原版 `gfx/interface/icons/timed_modifier_icons/modifier_*_{positive,negative}.dds` | 按需增补专属状态图标 |
| 2 个超事件场景图（`.100` / `.200`） | `gfx/event_pictures/ffsc/ffsc_scene_compact_founding_milestone.dds`、`gfx/event_pictures/ffsc/ffsc_scene_crisis_hegemony_milestone.dds` | 在 `../ffpa-art-src/` 按 `ffpa_png_to_dds.py` 流程生成 2 张冷峻海洋指挥中枢油画场景图 |
| 标准抉择事件图（`.101`–`.114`） | 复用本机已核验路径 `gfx/interface/icons/event_icons/event_military.dds`、`event_map.dds`、`event_industry.dds`、`event_scales.dds` 与 `gfx/event_pictures/ffsc/ffsc_scene_*_event.dds` | — |

---

## 5. 双仓全量离线验证门禁清单（Stage 3B 全部须 100% 绿灯）

### 5.1 `2050-firefall-core-balance` 门禁
```sh
cd "../2050-firefall-core-balance"
python3 scripts/generate_opening_rebalance.py --game-root "$GAME" --firefall-root "$FIREFALL" --compat-root "$COMPAT" --techres-root "$TECHRES" --check
python3 scripts/check_opening_rebalance.py --game-root "$GAME" --firefall-root "$FIREFALL" --compat-root "$COMPAT" --techres-root "$TECHRES" --load-order "$CONTENT_LOAD"
python3 scripts/check_ai_development.py --game-root "$GAME" --firefall-root "$FIREFALL" --compat-root "$COMPAT" --techres-root "$TECHRES"
git diff --check
```

### 5.2 `ffpa-techres-firefall-setting-adapter` 门禁
```sh
roots=(--game-root "$GAME" --cmf-root "$CMF" --techres-root "$TECHRES" --firefall-root "$FIREFALL" --compat-root "$COMPAT")
python3 scripts/check_compact.py "${roots[@]}"
python3 scripts/check_compact_v2_interface.py "${roots[@]}"
python3 scripts/check_cmf.py --cmf-root "$CMF"
python3 scripts/compact_v2_loc_manifest.py
python3 scripts/check_compact_v2_model.py
python3 scripts/check_compact_v2_charters_notify.py
python3 scripts/check_compact_v2_chair.py
python3 scripts/check_compact_v2_bid.py
python3 scripts/check_compact_v2_crises.py "${roots[@]}"
python3 scripts/check_continuity_protocol_model.py
python3 scripts/check_history.py "${roots[@]}"
python3 scripts/ffpa_png_to_dds.py --verify
python3 scripts/check_compact_v2_guardrails.py
git diff --check
```

### 5.3 交付后玩家实机验收备忘（施工期间严禁在本机启动游戏）
1. **新局核验**：确认 13 个幸存飞地（含西澳 `WWA`）开局全部在位；5 国自然人口数、12 沿海飞地满编舰队与 `building_naval_administration` 充足无缺人、开局财政黑字健康；`WTS` 持有南澳与维多利亚立足点且殖民速度不受域外减速影响，向其他域外废土殖民则精确触发 `-85%` 减速；
2. **界面与交互**：CMF 侧栏正常并列展示「幸存者协定」与「霍巴特协约」，双标签公共页只读无报错，本国日志 `ffpa_cp_national` 按钮可用，同版读档后双仪表、冷却、开局州列表与成员态 100% 持久不重置；
3. **三条终局路线**：分别用观察局与控制台/实玩核验路线①协约同盟与扩张负担、路线②协约经济共同体与联合自由邦 `CTY` 的组建（含全主流文化继承及人类非领袖防强吞）、路线③对等外交接入幸存者协定（及 8 国新成立门槛）。
