# FFPA — Tech & Res Firefall Setting Adapter 全面大翻修计划

- 日期：2026-12-06
- 适用仓库：`ffpa-techres-firefall-setting-adapter`（`com.wyb.ffpa-techres-firefall-setting-adapter`）
- 对标范式：`2050-firefall-myflavor` 的统一风格总纲（`docs/agent-style-guide.md`）、自制美术规范（`2026-12-03` + `12-04` 返工增补）与日志表现层/零裸变量/事件窗口收口规约（`2026-12-05`）
- 配套美术规格书：[docs/superpowers/specs/2026-12-06-setting-adapter-art-spec.md](../specs/2026-12-06-setting-adapter-art-spec.md)
- 数值与存档约束：**不修改任何机制数值、费用公式、投票时钟、冷却时长、AI 权重或存档变量键名**；不新增对 `2050-firefall-myflavor` 的反向依赖。

---

## 1. 现状诊断与核心偏差

本仓库共 339 个自有双语本地化键（3 组文件），另含 3 条日志（`ffpa_sc_overview`、`ffpa_sc_task_journal`、`ffpa_sc_cmf_organization`）、1 个自定义日志分组（`je_group_ffpa_sc_cmf`）、6 个幸存者协定事件（`ffpa_sc.1`–`.6`）与 1 个通用统一回调事件（`ffpa_reconstruction.1`），是目前与新范式差距最大的仓库：

1. **文风偏差（三大板块）**：
   - **幸存者协定（286 键，`ffpa_survivor_compact_l_*.yml`）**：
     - 6 个事件（`ffpa_sc.1`–`.6`）的 `.d` 与 `.f` 全部写成“功能说明书 / 规则备忘录”（如 `ffpa_sc.1.d` 直接罗列 `+5%/+10%/+15%` 成长表，`ffpa_sc.2.d` 写“打开幸存者协定总览查看实时议题”），选项是平淡的行政确认（“加入协定 / 暂不参加 / 知悉 / 维持本轮投入”），缺少核战后多边外交交锋的时代肌理。
     - `ffpa_sc_overview_reason` 仅用一句干巴巴的过渡语后直接堆砌动态状态清单；5 个建会/入会/退会/协调决议与多个修正 `_desc` 为纯数值复述，缺少制度职能与政策意图说明。
   - **时代科技适配（28 键，`ffpa_techres_firefall_setting_l_*.yml`）**：
     - `transnational_activism_desc` 明确触犯黑名单（“**大火**抹去了许多国界”）；`genetic_disease_screening_desc` 使用了“废土上”这类废土朋克化词汇。
     - 其余 12 项科技说明整体偏百科词条，需要按冷峻政治史与制度演进笔法统一打磨，强化“旧世界技术遗产在核战断代后如何被重塑与争夺”的质感。
   - **原版历史事件架空替换（25 键，`replace/ffpa_reconstruction_l_*.yml`）**：
     - `nihilism.13.f` 直接出现黑名单禁用套路（“**办事员拿着两份清册站在门前**”）；
     - 多数 `.f`（如 `formation.6.f3`、`titanic.1–3.f`、`nihilism.2–10.f`、`factory_councils.2.f`、`psychology_events.5.f`）仅有 1–2 句白描，缺少多体裁张力（港务电讯、议事记录、报刊评注、人物切片）。
2. **表现层与可见条件偏差（对照 12-05 规约）**：
   - **玩家可见条件裸露内部变量**：
     - `common/scripted_buttons/ffpa_survivor_compact.txt`：`ffpa_sc_start_works`、`ffpa_sc_join_education`、`ffpa_sc_join_trade`、`ffpa_sc_reform`、`ffpa_sc_propose_*` 等按钮的 `possible` 直接或间接暴露 `has_variable` / `has_global_variable` / `var:`；
     - `common/scripted_buttons/ffpa_compact_aid.txt`：`ffpa_sc_aid_reduce_current` 的 `possible` 直接暴露 5 组 `var:ffpa_sc_aid_kind` 与 `global_var:ffpa_sc_aid_*_months <= 24` 原始比较；5 个 `ffpa_sc_aid_*_register` 的 `possible` 调用含裸变量的 trigger；
     - `events/ffpa_survivor_compact.txt`：`ffpa_sc.3` 的 5 个 `show_as_unavailable` 选项暴露 `has_global_variable` / `global_var:ffpa_sc_last_vote`；
     - `common/journal_entries/ffpa_survivor_compact.txt`：`ffpa_sc_task_journal` 的 `possible` 暴露 `has_variable = ffpa_sc_task`。
   - **富文本格式规范**：
     - 保持独立零依赖原则，全仓统一使用 Victoria 3 原版深色语义标签：`#header`、`#V`、`#O`、`#yellow`、`#P`、`#N`、`#lore`、`#b`（严禁引入 `myflavor` 独有的 `#ffpa_*` 或已停用的 `#ffpa_ink_*`）。
     - 同步更新 `scripts/check_journal_presentation.py` 白名单以兼容 `#O`（暖金高光，用于历史纲领与协定议题专名）。
3. **美术资产缺口**：
   - `je_group_ffpa_sc_cmf`（“重建合作”）无定制横幅（当前无 `illustration` 字段）；
   - 3 条日志与 6 个事件全部借用原版/Tech&Res 图标（`united_nations.dds`、`academia.dds`）及原版视频（`unspecific_signed_contract`）；
   - 幸存者协定专属修正（会员、协调国、教育、贸易、公共工程、五类援助）全部借用原版修正图标。

---

## 2. 分层改造方案

### 2.1 语言重写（Gemini 执行，中英同步）

| 文件 | 改造策略 | 风格尺度与边界 |
|---|---|---|
| `localization/*/ffpa_techres_firefall_setting_l_*.yml`（28 键） | 彻底清除“大火”“废土”，用冷峻政治史与制度史笔法重写 14 项科技 `_desc`（保留既有机制事实与科技名核心语义） | 纯叙事高标准：交代战前技术断代、当代媒介与社会权力张力 |
| `localization/*/replace/ffpa_reconstruction_l_*.yml`（25 键） | 清除 `nihilism.13.f` 办事员清册套路；将所有架空事件 `.d` / `.f` 扩写打磨为有纵深的多体裁片段（港务无线电记录、审讯实录、病历摘抄、地下印社传单、工会通电等），保持原版事件上下文与动态 token 100% 兼容 | 纯叙事高标准：不超前承诺脚本未实现的效果 |
| `localization/*/ffpa_survivor_compact_l_*.yml`（286 键） | **分层重写**：<br>1. **叙事与政治决断槽位**（`ffpa_sc.1`–`.6` 的 `.t/.d/.f`、事件选项、日志开篇叙事段）：贴合现场的庄重历史政治笔法，赋予幸存者协定“核战后多边重塑主权与技术互通”的外交厚重感；事件 `.d` 聚焦眼下外交议题与各方权衡，`.f` 写成代表团备忘、会场辩驳、专员电文或档案节选；选项改为克制果断的外交表态（禁用破折号口号与生硬成语，保留清晰意图）；<br>2. **制度说明与动态数据区**（5 项决议、修正 `_desc`、议会状态、投票规则、资金池供给缩放、准备条件、每周收支与 CMF 明细）：决议与修正 `_desc` 用 `#lore` 庄重凝练地平铺直叙制度职能与政策利害（禁用广告式拔高词）；数据区保持克制清晰、一眼可读的规则精度，统一术语与原版深色高亮标签（`#header`/`#V`/`#O`/`#P`/`#N`/`#lore`），按钮 `_desc` 精简为“1–2 句 `#lore` 政策意图 + 仅在原生效果区看不到的关键规则尾注”（不删掉玩家决策必需的冷却/费用/缩放信息）。 | 叙事槽位保留厚重质感；制度与规则区平铺直叙、视觉降噪，禁止隐瞒规则 |

### 2.2 日志表现层与零裸变量改造（脚本与验证同步）

1. **零裸变量收口（只改可见包装，不改任何判断语义）**：
   - 新增专用于玩家可见条件的自然语言提示键（双语同步），把所有 `possible` / `show_as_unavailable` 中的内部变量门控收入 `hidden_trigger`，对外以 `custom_tooltip` 展示可读短句（例如：“本国当前未占用协定活动任务名额”“工程与援助的五年启动间隔已结束”“本轮援助已进入第二年且尚未进行年度复核”）。
   - 保持 `ffpa_compact_cmf.gui` 与 `ffpa_compact_cmf_details.gui` 现有的 CMF 只读容器挂载（注意：它们采用 `widget = { ... }` 挂载而非覆写 CMF 全局类型，与 `myflavor` 12-05 规约兼容；仅微调文字层次与图标引用，不破坏 CMF 布局）。
   - 新增静态检查项（并入或配套 `scripts/check_journal_presentation.py`），确保所有玩家可见 `possible` / `show_as_unavailable` 零裸变量，同时验证 `#header`/`#b`/`#V`/`#O`/`#P`/`#N`/`#lore`/`#yellow` 闭合与中英动态 token 100% 一致。
2. **事件窗口收口**：
   - `ffpa_sc.1`（幸存者协定成立邀请）与 `ffpa_sc.2`（协定议会开议）使用 `gui_window = event_window_superevent_modern`（原定的 `event_window_widescreen_classic` 已弃用），接入 2 张 1280×800（8:5）C 类场景图（`ffsc_scene_compact_founding_milestone.dds`、`ffsc_scene_compact_assembly_milestone.dds`）及定制 B 类事件图标；
   - `ffpa_sc.3`（表决结算）、`ffpa_sc.4`（履约准备期满）、`ffpa_sc.5`（旧档适配）、`ffpa_sc.6`（援助年度预算复核）保持 Victoria 3 原版默认事件窗，全部接入专属 B 类事件图标（`.3` 使用按默认事件窗裁切的 1700×1200（17:12）静态图 `ffsc_scene_compact_assembly_event.dds`，其余用默认视频）。

### 2.3 美术资产接入映射（共 10 件，详见配套 Art Spec）

- 源文件落盘目录：`Victoria 3/mod/ffpa-art-src/ffpa-techres-firefall-setting-adapter/{banners,icons,scenes}/`
- 成品 `.dds` 目录：本仓库 `gfx/` 下独立命名空间（前缀 `ffsc_`），与 `myflavor` 零冲突：

| 资产 ID | 类别 | 游戏内 `.dds` 路径 | 接入目标 |
|---|---|---|---|
| `ffsc_banner_reconstruction_compact` | A 横幅 | `gfx/interface/illustrations/journal/ffsc_je_group_illu_reconstruction_compact.dds` | `common/journal_entry_groups/ffpa_compact_cmf.txt`（`illustration = ...` + `themed = yes`） |
| `ffsc_icon_compact_seal` | B 图标 | `gfx/interface/icons/ffsc_icons/ffsc_icon_compact_seal.dds` | `ffpa_sc_overview`、`ffpa_sc_cmf_organization`、`ffpa_sc.1`、`.5`、会员三阶段修正 |
| `ffsc_icon_compact_assembly` | B 图标 | `gfx/interface/icons/ffsc_icons/ffsc_icon_compact_assembly.dds` | `ffpa_sc.2`、`.3`、`ffpa_sc_coordinator_modifier` |
| `ffsc_icon_active_task` | B 图标 | `gfx/interface/icons/ffsc_icons/ffsc_icon_active_task.dds` | `ffpa_sc_task_journal`、`ffpa_sc.4`、`.6` |
| `ffsc_icon_education_exchange` | B 图标 | `gfx/interface/icons/ffsc_icons/ffsc_icon_education_exchange.dds` | `ffpa_sc_education_modifier`、教育普及援助系列修正 |
| `ffsc_icon_trade_corridor_compact` | B 图标 | `gfx/interface/icons/ffsc_icons/ffsc_icon_trade_corridor_compact.dds` | `ffpa_sc_trade_modifier` |
| `ffsc_icon_public_works_compact` | B 图标 | `gfx/interface/icons/ffsc_icons/ffsc_icon_public_works_compact.dds` | `ffpa_sc_works_modifier` |
| `ffsc_icon_technical_aid` | B 图标 | `gfx/interface/icons/ffsc_icons/ffsc_icon_technical_aid.dds` | 人才培养与生产/社会/军事科研援助及服务费/资金池修正 |
| `ffsc_scene_compact_founding` | C 场景 | `gfx/event_pictures/ffsc/ffsc_scene_compact_founding_milestone.dds` | `ffpa_sc.1`（`event_window_superevent_modern`，1280×800） |
| `ffsc_scene_compact_assembly` | C 场景 | `gfx/event_pictures/ffsc/ffsc_scene_compact_assembly_milestone.dds`、`gfx/event_pictures/ffsc/ffsc_scene_compact_assembly_event.dds` | `ffpa_sc.2`（`event_window_superevent_modern`，1280×800，`_milestone`）及 `ffpa_sc.3`（默认 `event_window`，1700×1200，`_event`） |

一张场景母图可裁出多份成品：窗口尺寸与裁切框以 `scripts/ffpa_art_crops.json` 为准，由 `scripts/ffpa_png_to_dds.py` 生成并校验（命令见 README）。

---

## 3. 执行步骤与验证清单

1. **阶段 A（与 GPT Image 生图并行）**：
   - 重写 3 组双语本地化文件（UTF-8 BOM、单行 `\n\n`、键值与动态 token 100% 对齐）；
   - 清理所有玩家可见条件中的裸变量并补齐 `custom_tooltip`；
   - 更新 `scripts/check_journal_presentation.py` 并全量跑通仓库既有全部 8 个校验脚本（`check_compact.py`、`check_compact_agenda.py`、`check_compact_votes.py`、`check_aid_pool_model.py`、`check_aid_pool_scripts.py`、`check_cmf.py`、`check_journal_presentation.py`、`check_history.py`）+ `git diff --check`。
2. **阶段 B（GPT Image 交付 PNG 后）**：
   - 对 `ffpa-art-src/ffpa-techres-firefall-setting-adapter/` 下全部 10 张 PNG 执行分辨率、alpha 覆盖率（25%–40%）、色温、无文字/无真实徽记复核；
   - 批量转换为 `.dds` 写入本仓库 `gfx/` 并完成脚本图标/横幅/场景图接入；
   - 复跑全套静态回归与路径存在性校验；列出待游戏内实机视觉验收项（横幅压圆框遮挡、宽屏面板裁切、24px 图标辨识度、CMF 公共页排版）。
