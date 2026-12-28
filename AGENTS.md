# AGENTS.md

## 项目边界

本仓库负责 Tech & Res 与 `2050: The Fire Falls` 的科技世界观适配，以及 Tech & Res 引入的联合国机制改造。用户已明确要求两者放在同一项目，不拆分独立机制 Mod。目标版本为 Victoria 3 `1.15.*`，硬依赖 ID 为 `tech.res`、`alter_time_2050_fire_falls` 和 `com.wyb.2050-firefall-v115-compat`。基础兼容包在 Firefall 之后、本适配包之前加载。

CMF 是第四项硬依赖，ID 为 `com.github.Victoria-3-Modding-Co-op.Community-Mod-Framework`。加载顺序为 CMF、Tech & Res、Firefall、基础兼容包、本包。GUI 与 CMF 组件读取机制状态。协定分三个视图。

- 公共议会页的三个标签均为只读，采用深色卡片布局，仅允许本地切换标签和导航。
- 在常驻国家日志 `ffpa_sc_national` 申请四大机构服务、联署议程或援引宪章履约推力。
- 临时表决日志 `ffpa_sc_ballot` 集中处理常规议案、总部竞标、主席选举、紧急动议与罢免投票的全部投票，表决结束后关闭。

两项本国日志 `ffpa_sc_national` / `ffpa_sc_ballot` 以及霍巴特协约本国日志 `ffpa_cp_national` 均用 `should_be_pinned_by_default_uninvolved_or_context = yes` 默认固定。两场独立国际局势在各自页面选边与投入，用 `should_be_pinned_by_default_involved = yes` 为参与国默认固定。V3 1.15 不使用裸键 `should_be_pinned_by_default`。

## 修改规则

- 本 Mod 必须在上述四个依赖之后加载，不使用 `replace_path`。
- 首版只拥有 `transnational_activism`、`global_stock_market`、`globalization`、`social_media`、`app_economy` 五个顶层科技覆盖。
- 已有 0.2.0 按已批准的 B1 方案 1 增加 `international_organizations`、`decolonization`、`neoimperialism` 三项科技覆盖。保留三个布尔 modifier，联合国机制通过独立脚本控制。
- 覆盖保留科技 ID、贴图和类别。除已批准的两项迁移外，保留上游时代、前置与 AI 权重。本轮将 `international_organizations` 移至时代 4，前置为 `multilateral_alliances` 和 `organized_sports`，协定成立前合格强国研究权重为 4。`neoimperialism` 移至时代 5，前置为 `mass_surveillance` 和 `international_organizations`。上游更新后先比较 Firefall 最终定义和依赖链。
- 英文和简体中文本地化键必须成对维护，YAML 文件保留 UTF-8 BOM。
- 参照 `2050-firefall-myflavor/docs/agent-style-guide.md` 第 2 节，只使用原版深色富文本标签。公共页供查阅，本国日志交代可办事项，表决日志简述计票和票约。局势页与开场、结案事件连读，避免重复介绍双方立场。按钮用简短的 `#lore` 说明意图，保留玩家决策所需的条件和代价。
- 现有及新写事件都按实际分支审稿。简报交代起因、谁有权处理和待决事项，人物见闻与对话留在风味段。首个关键机构名用 `#yellow 卫生部门#!`，核心争点用 `#O 疫苗分配#!`。对立双方同色，避开动态对象和整句。双语核对标签闭合。优先让实际效果分条显示，内部状态和界面同步保持隐藏。
- 用自然的现代书面语。重要会议可以有分量，普通通告说清结果即可。文书按签发机关的职责写，场景和对话可以独立成段，不要求署名或格言。可以虚构小人物和生活细节。先查接收国、议案成败、当前会员资格和选项效果，不能预设玩家政体、港口、法律或投票结果。两种语言保留相同事实和动态引用。
- 2026-09-09 已批准增加青霉素、社会民主主义、疫苗接种运动、遗传病筛检、新女权主义、基因工程六项人口适配。五项出生率各 +5%，六项合计净增劳动力比例 10 个百分点、死亡率额外 -4%；保留其他原有效果。数值见 `docs/superpowers/specs/2026-09-09-population-recovery-design.md`。
- 协定 2.0 以 8 个已研究国际组织的独立合格国家且其中至少 3 个主要列强或列强为成立门槛。霍巴特协约现任成员国不得计入或加入。连续达标 6 个月后由最高威望的合格 AI 发起。全局月脉冲独占时钟。常规届期 36+6 月，紧急轨 3 月，各轨独立清理。每国的外交权重包含附庸折算。
- 条约只影响当轮。同轨对立买家使卖方强制中立，权重计入总分母。保留 `ztr_is_un_member` 委托 `ffpa_sc_member` 的契约，以及既有核条约与退出锁定期。
- 市场、福利、迁徙、安全四轴按公信力三档缩放。实际审议解除任一现存冲突的法律即豁免该轴摩擦。解体需连续 60 月低于 15，重建冷却 120 月。
- 「协定宪章履约推力」`ffpa_sc_v2_reform_modifier` 仅绑定正在审议且能解除市场、福利或迁徙宪章冲突的具体法案。制裁期及安全轴禁用。激活时触发保守派反噬并进入 12 个月冷却期。允许手动撤回，换法或任一资格失效时立即自动撤回。
- 主动退会后 60 个月内不得重返，信用损失持续 48 个月。与理事国关系降低 25，与其他主要列强及列强成员关系降低 15。总部东道国在 96 个月保护期内主动退会或卸任，均触发 24 个月的违约惩罚，理事会可在 60 个月内对仍在会内的违约国提请制裁。自主霸权须保留恶名衰减放缓和进出口优势下降的代价。
- 四种总部各三套专属 PM，一国至多一座。硬失格时在记录的原州拆楼。重建银行三种 PM 均无建造效率加成。六档贷款锁定签约时的档位和收款国，按在贷笔数使用静态分红份额。两场国际局势独立结算。
- 拓展机制时先追踪脚本和 UI 调用链。保留上游开局清理与原生国家行为，限定定点覆盖。开局科技只允许替换 `tff_tech_advanced`，并且只删除 `neoimperialism` 的授予，保留其他授予顺序。禁止整份恢复 Firefall 已删除的上游 on_action、复制原版生产方式或其他 FFPA Mod 的定居与统一战争逻辑。历史门禁仅放行已批准的 `common/production_methods/ffpa_sc_v2_headquarters.txt`。
- 界面可见条件通过语义 tooltip 与 `hidden_trigger` 包装。`scripted_progress_bar` 的 `desc` 及其引用必须单行，禁用 `\n`，多行规则用 `#tooltip:` 引用独立键。沿用原生深色卡片（`dark_area`、`entry_bg_simple`、`default_header_bg`、`divider_clean`），避免无背景的纯文本和缺图标的空暗框。
- `ffpa_sc_v2_refresh_cmf` 等 CMF 视觉同步须放入 `hidden_effect`，防止 `JournalEntry` 宏泄入 `country_event` 选项悬浮窗并截断提示。排名和理事会排序时，在 `hidden_effect` 内先用 `has_global_variable` 检查，再读取 `ffpa_sc_rank_cursor` 等游标。
- 协定超事件限 `ffpa_sc.101`、`ffpa_sc.112`、`ffpa_sc.114`、`ffpa_sc.116`。霍巴特协约 16 个抉择事件中，超事件限 `ffpa_cp.100`、`ffpa_cp.200`。协定重构见 [协定重构说明](docs/superpowers/specs/2026-12-16-survivor-compact-v2-rework-brief.md)，接口契约见 [2.0 契约](docs/superpowers/plans/2026-12-08-survivor-compact-rework-v2-contracts.md) 与 [冻结契约](docs/superpowers/plans/2026-12-17-survivor-compact-v2-foundation.md)。

## 霍巴特协约

- 组织称“霍巴特协约”，缔约文件为《霍巴特议定书》。武装干预与筹建联邦分别对应“协约同盟”和“协约经济共同体”。`CTY` 基础国名和五个政体分支均显示“联合自由邦”，保留各分支与本地化键。开局国名不变。
- 遵循[冻结契约与十场景验收](docs/superpowers/plans/2026-12-19-continuity-protocol-codex-execution-plan.md)。仅新局登记 12 个飞地，可选 Core Balance 提供 WWA 时为 13 个。保留开局州列表、退约永久标记与同版存档。全局月脉冲独占时钟，幸存者协定成立回调仅加一次修约压力。
- 两个公共标签与 SGUI 只读，九项操作归本国日志。同步放入 hidden_effect。占据首席或次席的 AI 不得在特别全会退约，其余 AI 至多退出两国。组建联合自由邦时，在筛选和吞并前均须确认目标为 AI，保留人类独立选择。两集团首项原则须匹配身份且无需 DLC。
- 运行 `python3 scripts/check_continuity_protocol_model.py` 与 README 全部门禁。保持双语键、数字、动态引用对称，仅使用 1.15.3 核验的词条和现有贴图。

## 日志实例、制裁与兼容入口

- `ffpa_sc_national` 的可见和激活条件共用 `ffpa_sc_member`。由引擎激活已有实例。`ffpa_sc_v2_refresh_country` 只在成员既无活动实例又无未激活实例时补挂。缓存引用不能当作实例存在性的证据。仅对活动日志写入公信力进度。覆盖退出、再加入、同版读档和连续两次刷新。
- 读取制裁月份复用 [制裁触发器](common/scripted_triggers/ffpa_sc_v2_sanctions.txt)。`ffpa_sc_v2_sanctioned = yes` 表示计时器存在且大于零，`= no` 对应未制裁或非正值。原本要求严格为零的门槛用 `ffpa_sc_v2_sanction_clear = yes`，允许缺失或零，排除负值。不能用界面查询初始化计时器。
- 直接制裁只适用于现会员。对外展示、实施制裁及外交禁运的制裁加权使用 `ffpa_sc_v2_member_sanctioned`。附庸不承受连带制裁。紧急轨结算前重新验证目标，撤销不改变公信力、关系或局势得分。退会和失格统一清理。普通制裁最长 60 个月，连续 6 个月不再满足任何追责条件即可解除。霸权局势的 96 个月严厉制裁独立于合规观察期。同版读档和重复初始化须保留现会员的剩余期限、事由和合规月数。
- 检查触发器、外交行动、AI、宪章、总部及服务的每个读取点。`hidden_trigger` 不会保护未定义变量。按 [状态机回归](scripts/check_compact_v2_model.py) 测缺失、负值、零、1、2 和 96 月，缺失读取应能使测试失败。只在正值时扣减，1 到 0 时清除严重制裁并重算一次。
- 保持 `REPLACE:ztr_is_un_member` 委托本包成员判断。覆盖同一政治运动时保留 CMF 的其余字段，单独核对创建与解散。历史屏蔽以事件 ID 和有效路径为单位，避免整份删掉活跃分支或依赖可选风味包提供必要效果。

## 历史剧情屏蔽

世界观适配还负责原版与 Tech & Res 的史实重演。保留 Firefall 成立表、通用事件和已改写的 Flavor 剧情。更新 1.15 上游时按 README 分别对基础与可选组合运行 `scripts/check_history.py`，对照共享成立回调、混合事件文件、失效内容的静默结算和可选包同路径覆盖。新增可成立国家时同时复核通用成立事件的排除表。

## 最低验证

从仓库根目录运行 README「离线验证」中的全部命令（含 `check_compact_v2_guardrails.py`、`test_icon_pipeline.py` 等）。联合门禁对照五个只读根目录，检查元数据、解析、ID、资产、本地化与界面。状态机检查运行实际脚本分支。修改公信力、时钟、贷款、宪章、条约或局势时，补充对应的边界回归。保留历史与 DDS 检查，通过 `git diff --check` 后提交本次文件。

游戏内验收覆盖新局、同版读档、玩家和 AI、财政周结算、条约生命周期、总部与 PM、局势、双语 GUI 及音频。以[验收清单](docs/2026-12-09-survivor-compact-v2-validation.md)记录存档时间、加载组合、操作及日志。本轮开发机禁止启动游戏。
