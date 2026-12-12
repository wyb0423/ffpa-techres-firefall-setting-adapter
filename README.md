# FFPA — Tech & Res Firefall Setting Adapter

为 `[1.15] Tech & Res` 与 `2050: The Fire Falls` 提供世界观适配。本版适配十四项社会科技，将联合国机制改造为“幸存者协定”，并屏蔽会在 2050 年后重新上演的历史剧情。适配目标为 Victoria 3 `1.15.*`，核对版本为 `1.15.3`。

当前机制为幸存者协定 2.0。开发机已通过静态门禁和离线仿真，游戏内验收由玩家在 Victoria 3 1.15 完成。沿用原 Mod ID。玩法与脚本接口见[设计](docs/superpowers/specs/2026-12-08-survivor-compact-rework-v2-design.md)和[冻结契约](docs/superpowers/plans/2026-12-08-survivor-compact-rework-v2-contracts.md)。

人口恢复批次增加六项科技效果：五项出生率各 +5%，劳动力比例合计净增 10 个百分点，死亡率额外降低 4%。其他科技收益保留；具体改前／改后数值见[人口恢复设计](docs/superpowers/specs/2026-09-09-population-recovery-design.md)。游戏内人口和就业表现由另一台机器验收。

## 必要前置与加载顺序

- `[1.15] Community Mod Framework`，Workshop ID `3385002128`（本次核对 `1.68.1`）
- `[1.15] Tech & Res`，Workshop ID `3472248460`
- `2050: The Fire Falls`，Workshop ID `3768192009`
- `2050 Firefall — Victoria 3 1.15 Compatibility`，Mod ID `com.wyb.2050-firefall-v115-compat`

推荐顺序：

```text
[1.15] Community Mod Framework
→ [1.15] Tech & Res
→ 2050: The Fire Falls
→ 2050 Firefall — Victoria 3 1.15 Compatibility
→ FFPA Firefall Flavor Pack（如启用）
→ FFPA — Tech & Res Firefall Setting Adapter
```

同时使用 Core Balance 或可选的 1.15 版 FFPA Firefall Flavor Pack 时，将它们放在本适配包之前。适配包最后加载，覆盖同路径的原版历史事件和风味包中少数仅修改利益集团的历史事件。

从 CMF 国际组织侧栏进入协定公共页，切换理事会、宪章、机构三个标签。本国日志提供联署、投票、竞标和机构服务入口。两个国际局势各自显示进度和选边操作。

如同时启用文化定居等会覆盖共享法律的可选 Mod，本适配包仍放在它们之后，并核对最终法律定义；不新增硬依赖，不复制其定居逻辑。

## 2050 年后的历史剧情

- 德国、意大利、阿拉伯、印度尼西亚、印度、哈萨克斯坦、阿富汗、埃塞俄比亚成立时，按原版通用方式通知有关国家、给予威望并结算故土。州份整合仍走 Firefall 的成立回调。巴西、美国和南非沿用原有的重聚分支，南非换用重建时代的文字。
- 屏蔽美国昭昭天命的决议、宣称、墨西哥和边疆战争日志。全球「刺刀之林」及其后续人民之春停用。政治运动、革命和废土美国的联邦接续继续使用各自的触发条件。
- 其余屏蔽涉及明治维新、法国王位与巴黎公社、德雷福斯案、沙皇与俄国内战、奥斯曼解体、东印度公司、鸦片战争、美国南北战争、瓜分非洲、具名远征与灾害，以及真实人物再次登场。海运、随机地震、流感、罢工、警务、将领招募和科技系统保留。原版作家审判与心理学事件使用当代生成的人物，客轮可在首航中成功或遇险。
- 可选 Flavor Pack 的希腊民族纲领、拜占庭光复、土耳其治理和美国重建仍由该包提供。未启用该包时，原版希腊民族主义日志停用。「幸存者协定」继续使用原有入口。
- 虚无主义运动以本局人物和匿名小说推进。共产主义运动按社会主义科技、国内法律和工会地位出现。其他国家仍可收到本局工人革命的消息。
- 日本改法后不会再安排十年后的解禁肉食事件。维新后的历法改革和宗教政策事件停用，日本地区的灾害、防火等年度事件仍在原事件池内。英、法、日、西、葡五组具名继承人停用，普通王位继承沿用游戏规则。
- 存档中仍活动的目标日志在引擎下次评估结局时静默失效。屏蔽事件沿用原 ID，已经排队的事件失去历史效果。已经划转的领土、发出的宣称、人物和既成政治结果保留。Tech & Res 历史内容规则仅调整新局默认选项，重点事件的屏蔽也适用于选过旧规则的存档。

完整的日志和决议 ID 分别列在 [日志清单](common/journal_entries/zzzzzz_ffpa_retired_history.txt) 与 [决议清单](common/decisions/zzzzzz_ffpa_retired_history.txt)。事件按上游同路径和原 ID 存放，混合文件保留其他事件。基础组合的校验命令见下文。复核可选组合时，向同一历史检查依次追加已启用包的 `--core-root` 与 `--flavor-root` 参数。

## 首版改动

- `transnational_activism` → “跨境互助网络”：弱化知识分子单一加成，加入工会互助与较温和的外交约束。
- `global_stock_market` → “跨区结算网络”：改为铸币、政府分红与贸易容量加成。
- `globalization` → “战后再联通”：保留公司数量，并改为贸易容量和市场接入加成。
- `social_media` → “网状公共空间”：降低影响力加成，同时削弱政府权威。
- `app_economy` → “分布式服务平台”：保留最大公司数量 `+1`，并增加电商物流与办公楼吞吐量。

没有使用 `replace_path`。既有存档继续沿用原科技 ID；载入后应按当前最终定义重新计算科技修正。

## 兼容与验收

Tech & Res 或 Firefall 更新后，需要重新比较十四个完整科技对象并吸收上游新增字段。建议在新游戏与已研究相关科技的旧存档中检查科技名称、说明、tooltip 与实际修正，并在用户日志目录的 `error.log`、`game.log`、`debug.log` 中搜索本适配包相关解析错误。

设计与验证边界见 [`docs/superpowers/specs/2026-09-04-techres-firefall-setting-adapter-design.md`](docs/superpowers/specs/2026-09-04-techres-firefall-setting-adapter-design.md)。

## 0.2.0：国家重建与国际体系

| 科技 | 上游被动数值 | 适配后被动数值 |
|---|---|---|
| 国际组织 → 幸存者协定体系 | 一般恶名 +10%；对未受认可国家恶名 +10% | 一般恶名 +5%；对未受认可国家恶名 +10%；影响力 +5% |
| 非殖民化 → 继承政权承认 | 威望 +25%；对未受认可国家恶名 +20% | 威望 +10%；对未受认可国家恶名 +10% |
| 新帝国主义 → 重建霸权 | 影响力 +10%；警察机构成本 -10% | 影响力 +10%；警察机构成本 -10%；一般恶名 +5% |

三项原有布尔 modifier 均保留；0.3.0 另通过机制脚本接管联合国及其非殖民化附加规则。研究科技不代表组织已经成立。一般恶名加成不会判断战争正当性。

中等科技档案开局包含第一项。先进档案保留国际组织和非殖民化，移除新帝国主义的开局授予，合计影响 7 国，已存档的研究结果继续有效。更新上游时以 Firefall 的 `tff_tech_advanced` 为准同步其余授予。0.3.0 移除了上游因国际组织科技或会员身份而额外压低领土、殖民扩张 AI 权重的规则。

本轮设计、数值汇总与验收记录见 [B1 设计与实施记录](docs/superpowers/specs/2026-09-07-b1-state-reconstruction-design.md)。

## 幸存者协定 2.0

国际组织前移到第四时代，以多边联盟、组织运动为前置。协定成立前，合格强国对该科技的 AI 权重从 1 提高到 4。新帝国主义前移到第五时代，以大众监控、国际组织为前置。和平统一的科技解锁随国际组织前移，外交条件沿用上游。离线校验会检查合并后的科技树有无缺失前置、循环依赖及新增的时代倒挂。

| 环节 | 规则 |
|---|---|
| 成立 | 至少 12 个合格独立国家已研究国际组织，其中至少 3 个为主要列强或列强。满足条件的强国可发起，连续达标 6 个月后由最高威望的合格 AI 发起。成立决议显示国家计数、本国资格和冷却。至少两名正式会员时常规时钟开始运转。 |
| 议会 | 每届 42 个月，前 36 个月联署、后 6 个月表决。紧急制裁另投 3 个月。普通议案需赞成权重高于反对，且至少占有效总权重的 35%。理事会最多 5 席，附庸部分威望与 GDP 计入宗主国。 |
| 条约买票 | 票约随本轨表决结算失效。同轨对立买家同时有效时，卖方强制中立，其权重仍计入分母。总部票同时承诺给两名有效候选人也按中立计。 |
| 宪章与公信力 | 市场、福利、迁徙、安全四轴影响会员。公信力 ≥70 时全额生效，35 至不足 70 时按七折，低于 35 暂停宪章与制裁。正在审议能解除一项现存冲突的法律时，暂停该轴摩擦并给予立法顺风。连续 60 个月低于 15 时裁决挽救或解体，解体后 120 个月才能重建。 |
| 总部与服务 | 四种总部各有三套生产方式，每国最多一座。常规任期 96 个月，硬失格时拆除原州建筑。重建银行以金融、投资池和贸易为主。低息贷按签约时 GDP 分六档，一次拨付、60 个月偿付，签约主办国按在贷笔数收取定额利息。 |
| 国际局势 | 霸权危机最早在建会 120 个月后发生。迁徙局势最早在第 72 个月、至少 10 位会员时进入触发池，三个压力条件满足一项即可。两局势有独立进度，最长 36 个月，结局可留下十年遗产。 |

旧档首次迁移清理旧制会员修正、议程与五类援助池，保留旧会员的邀请标记。核条约继续经 `ztr_is_un_member` 识别会员。普通开议和落槌使用常规事件窗口。四个超事件用于成立、两场局势爆发和瓦解决断。

## 协定界面与旧档排查

| 看到的现象 | 先检查什么 | 复测方法 |
|---|---|---|
| 每月提示已经有 `ffpa_sc_national` | 活动实例与未激活实例都代表已经登记。公信力条只在活动实例上同步。 | 加入、退出、重新加入并读档。每国至多一个实例，连续两次月度刷新不会再添加。 |
| 紧急动议或制裁目标提示缺少 `ffpa_sc_sanction_months` | 从未制裁的国家可能没有计时器。无计时器时不应成为解除制裁的目标。 | 依次查看未受制裁、剩 1 月和刚到期的国家。到期只结算一次，后续月份不应反复清理。 |
| 公共页能看到但本国操作不可用 | 公共页只负责展示和导航。本国操作还要求对应成员身份、议程和目标。 | 对照本国日志、非成员和旧档分别验证，记录具体按钮和国家。 |

历史剧情兼容还需在启用与停用风味包时分别检查。混合事件文件中仍在运行的意识形态效果必须保留。复测步骤见[协定验收记录](docs/2026-12-09-survivor-compact-v2-validation.md)。

## 离线验证

在仓库根目录以 Bash 或 zsh 运行。路径示例使用 macOS 的默认 Steam 库。多处安装或独立工具链可替换相应根目录。Python 3.9 及以上可执行下列检查。

```sh
STEAM_APPS="$HOME/Library/Application Support/Steam/steamapps"
GAME="$STEAM_APPS/common/Victoria 3/game"
WORKSHOP="$STEAM_APPS/workshop/content/529340"
CMF="$WORKSHOP/3385002128"
TECHRES="$WORKSHOP/3472248460"
FIREFALL="$WORKSHOP/3768192009"
COMPAT="../2050-firefall-v115-compat"
roots=(--game-root "$GAME" --cmf-root "$CMF" --techres-root "$TECHRES" --firefall-root "$FIREFALL" --compat-root "$COMPAT")

python3 scripts/check_compact.py "${roots[@]}"
python3 scripts/check_compact_v2_interface.py "${roots[@]}"
python3 scripts/check_cmf.py --cmf-root "$CMF"
python3 scripts/compact_v2_loc_manifest.py
python3 scripts/check_compact_v2_model.py
python3 scripts/check_history.py "${roots[@]}"
python3 scripts/ffpa_png_to_dds.py --verify
git diff --check
```

本次检查结果、仿真输入和待实机复核的操作见[2.0 验收清单](docs/2026-12-09-survivor-compact-v2-validation.md)。本地化清单支持追加 JSON 输出路径以定位具体缺键。旧五池的验证记录保存在项目历史中。

事件场景图由 `scripts/ffpa_png_to_dds.py` 从仓库外的 `../ffpa-art-src/ffpa-techres-firefall-setting-adapter/scenes/` 母图生成，窗口尺寸、裁切框与母图主体水平中心（`subject_center_x`）写在 `scripts/ffpa_art_crops.json`，裁切按主体中心居中取景（偏离成品中线不超过 5%），规格见[美术规格](docs/superpowers/specs/2026-12-06-setting-adapter-art-spec.md)第 4 节。`--dry-run` 只报告裁切几何，不带参数时重建全部 DDS，`--verify` 只检查现有 DDS，`--verify --preview DIR` 另输出带标线的预览图（黄色虚线为安全框，品红为文字面板边，青色为主体中心线）。
