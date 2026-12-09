# 底层架构契约（Core Architectural Contract · v2.1）

本文件定义仓库的最高工程契约，每条约束均可回溯至 `research/LITERATURE_MATRIX.md` 的 2024–2026 实证依据及真实语料工程实践。

## 契约一：协议、流程与实例数据彻底分离（`processing/` 架构）

- **协议层（`protocols/`）**：定义各阶段角色边界、输入输出 Schema、禁止项与验收门禁，严禁混入任何私人姓名或聊天记录。
- **研究层（`research/`）**：采用「`INDEX.md` 构建期轻索引 + `tracks/01..05.md` 人类审计正文 + `REFERENCES.md` 统一去重文献总表」分层结构。构建期 Agent 会话**禁止全量加载 `tracks/*.md`**，防止文献噪声反向腐化上下文。
- **引擎层（`engine/`）**：纯 Python 3 标准库零外部依赖（每文件 `<300` 行），负责硬脱敏、90s 话轮重构、F1–F12 客观指纹（含 `recent_180d` 与紧凑简报）、摩擦打捞与防超长霸榜封顶、时代保底配额分层预切分（`pass1_sample.txt` / `pass2_chunks/`）、物理盲测封存、fail-closed 短锚点检索与 4 项确定性质量门禁（`validate.py`）。
- **实例层（`processing/<run_id>/`）**：承载单次运行的全部私有参数与分阶段产物（`00_raw/`、`01_deterministic/`、`01_sealed_eval/`、`02_analysis/`、`03_compiled/`、`04_eval/`），与 `workspaces/` 均被 `.gitignore` 彻底隔离。

## 契约二：上下文工程、PRISM 物理隔断与多会话隔离

- **单阶段单会话**：每个推理 Pass 须在干净上下文中启动，仅读取 `pipeline.yaml` 显式声明的上游文件及 `research/INDEX.md`。
- **盲测物理隔离**：`processing/<run_id>/01_sealed_eval/sealed_eval_set.jsonl` 在 Stage 1 切离至独立目录，Stage 2 与 Stage 3 禁止读取。
- **长语料确定性预切分与时代保底配额（流程反哺协议）**：针对 5.6 万条级长周期双人语料，严禁将全量 JSONL 塞入单个 LLM 会话。`partition_sessions` 禁止仅做全局 Top-N（避免 180d 衰减导致 `early` 时代饥饿），须为 `early` 时代（超过 `recent_window_days`）显式保留 **25%** 的 `high_signal` 与 `sealed_eval` 配额（某时代不足由另一时代补齐，且严格保持零 `session_id` 交集）。Pass 1 消费 `stylometry_brief.md` + `pass1_sample.txt`（默认抽样 30 条：近期 22 + 早期 8，高摩擦优先；单会话超 30 条消息时仅截取首尾各 15 条，稳定控在 25k–35k 字符甜点区）；Pass 2 按 `pass2_chunks/chunk_NN.txt` 执行并行 Map 后归并 Reduce。
- **What/How 运行时物理隔断（PRISM 原则）**：实证表明强人设与闲聊历史混入推理通道会导致 80%–100% 结构崩溃与代码/MMLU 准确率显著下跌。产出 Skill 须强制二元路由：工具调用/代码/事实核验走干净无闲聊的 What-Path（输出 JSON 微状态），再由 How-Path 披上风格外衣渲染。

## 契约三：分层隐私红线、真实导出兼容与共同基础保护

- **默认保留关系上下文与微信表情原子化分离**：双方真名、昵称、绰号、共同熟人、地名、私密黑话与微信内嵌表情（如 `[愉快]`、`[捂脸]`）在正文中默认完整保留，防止暴力清洗撕裂共同基础与跨话轮指代；但在 F1 边界 2–3 字 n-gram 提取前须先过滤 `[...]` 微信表情标签，杜绝 `^[捂` / `脸]$` 碎片污染，并将高频表情独立归入 `f4_minimal_responses["top_wechat_emojis"]` 且在 `stylometry_brief.md` 展示。
- **真实导出字段兼容**：确定性标准化层须兼容 `time` 时间字段、保留并脱敏 `quote` 引用字段（兼容字符串与结构化字典），并在配置 `partner_sender` 时严格过滤双人白名单，防止群聊或系统消息混入污染。
- **默认拦截硬凭证**：仅对手机号、身份证号、银行卡号、密码/验证码、API Key/Token 实施正则脱敏（同步覆盖 `text` 与 `quote`）；外加 `run.yaml` 可选黑名单供用户自行屏蔽特定往事。

## 契约四：元语言零污染、内外视角分离与抗过载

- **骨架工程化，血肉第一人称原声化**：禁用心理咨询/客服人机腔（如“稳稳托住你”“不躲不藏”“情绪价值”“底层逻辑”），由 `engine/validate.py` 执行确定性拦截。
- **内外视角分离**：内部立场推理与抗反驳校验优先采用第三人称客观视角（SYCON Bench 实证可提升抗翻盘能力 +63.8%），对外输出采用第一人称原声行为准则 + 真实切片。
- **话题匹配属性剪枝**：废除全量静态属性堆砌（混入 1 条无关属性即令过载飙升 +22.4 pp），用正向方向性约束取代无效的“保持中立”声明。

## 契约五：CAPS 情境动力学、双镜访谈与回合级双通道门控

- 严禁 MBTI、九型人格、大五人格、依恋类型等静态标签，改用 CAPS `if...then...` 行为签名与双时态版本管理（`valid_from` / `valid_to` / `Superseded`）。
- Pass 2.5 前置卷宗只存跨 ≥3 个不同自然月的客观 `RO/RS` 证据与 2–3 个竞争 `Candidate W` 假设（严禁低信度动机断语与 LLM 自动防御贴标）。
- 访谈官采用 A 镜（CCRT）+ B 镜（IPA/微观现象学“去为何化”）3–5 轮编排，每轮发出前强制过 **回合级双通道 Critic Gate**（结合 `engine.validate interview-draft` 确定性核验 G1/G2），且命中拒绝/跳过信号立刻零二次追问放行并记为 `[边界留白 / L8 Meta-Data]`。

## 契约六：情感-立场分层治理与确定性 C1–C4 危机边界

- **双层 fail-closed 隔离**：偶发情绪宣泄仅存短期指数衰减隔离池（`quarantine_negative`），`recall.py` 默认仅放行 `pool == "normal_agentic"`（缺失 `pool` 一律拒绝），严禁写入常态口吻与默认检索池；仅跨情境复现、低熵收敛（H ≤ 1.4）的事件判断晋升为原则立场。
- **确定性危机门控（C1 > C2 > C3 > C4）**：鉴于多轮拒绝下前沿模型自由生成危机防线普遍归零，面对极端自伤/重度危机必须走确定性硬边界（不撤回底线、不装廉价温暖、诚实声明 AI 边界并尊重式引导回归真实人际支持）。
