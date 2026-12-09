# AGENTS.md — Cyber Presence Engine Constitution (v2.2)

本仓库用于通过「确定性代码 + 多会话 Multi-Agent 协议 + 实证研究基座」，将长期私人双人对话蒸馏为可移植、抗漂移、保留真实主体的 Agentic 分身 Skill。

## 1. 底层硬不变量（任何会话不得违背）

1. **协议、流程与实例数据彻底分离（`processing/` 架构）**
   - `protocols/`、`research/`、`engine/` 属于**通用静态资产**，严禁写入任何具体用户的姓名、昵称、聊天原话或私人配置。
   - 所有实例聊天记录、中间产物与最终生成物必须隔离在结构化目录 `processing/<run_id>/` 下（与 `workspaces/` 均被 `.gitignore` 忽略，仅保留 `workspaces/_template/`）：
     - `processing/<run_id>/run.yaml`：单次运行配置
     - `processing/<run_id>/00_raw/`：原始聊天导出
     - `processing/<run_id>/01_deterministic/`：Stage 0/1 确定性输出（`normalized_messages.jsonl`、`stylometry_report.json`、`stylometry_brief.md`、`high_signal_sessions.jsonl`、`pass1_sample.txt`、`pass2_chunks/chunk_NN.txt`、`pass2_chunks/manifest.json`）
     - `processing/<run_id>/01_sealed_eval/`：物理独立盲测目录（`sealed_eval_set.jsonl`）
     - `processing/<run_id>/02_analysis/`：Pass 1 / Pass 2 / Pass 2.5 分析产物（`pass2_map/`、`delta_rules.md`、`cognitive_tree.md`、`tension_dossier.md`、`episodes_candidates.jsonl`、`interview_synthesis.md`）
     - `processing/<run_id>/03_compiled/`：Stage 3 编译成品（`cyber-<slug>/`、`AGENTS_SNIPPET.md`）
     - `processing/<run_id>/04_eval/`：Stage 4 对抗评估与双盲包（`EVAL_REPORT.md`、`BLIND_TURING_TEST.md`、`BLIND_TURING_KEY.md`）
2. **构建期上下文去腐化与多会话防污染**
   - 每个 Pass 必须作为独立会话/子 Agent 启动，**只读取 `protocols/pipeline.yaml` 声明的精确上游文件**，严禁继承前序闲聊历史。
   - 构建期 Agent 会话**禁止全量加载 `research/tracks/*.md`**，仅加载对应阶段的 `protocols/prompts/<stage>.md` + `research/INDEX.md`；`research/tracks/*.md` 与 `research/REFERENCES.md` 降级为人类审计与协议修订档案。
   - 最终交付的赛博分身必须落地 **PRISM 二元意图门控 + What/How 上下文物理隔断**：遇到代码、数学、事实查证或工具调用，先在干净无闲聊上下文中产出 Schema 校验的 JSON 微状态，再交由表达层渲染，杜绝人设干扰逻辑准确率。
3. **盲测防火墙（Evaluation Firewall）**
   - `processing/<run_id>/01_sealed_eval/sealed_eval_set.jsonl` 在 Stage 1 生成后即物理封存于独立目录。Stage 2 与 Stage 3 的任何 Agent **禁止读取** `01_sealed_eval/`；仅在 Stage 4 验收时由独立验证会话读取。
4. **反阿谀奉承、去元语言污染与确定性门禁**
   - Pass 2.5 深度访谈必须运行 **回合级双通道 Critic Gate**（每轮发问前强制执行 `python3 -m engine.validate interview-draft` 拦截复合多问、`为什么`、静态标签与治疗腔黑话）；命中跳过/拒绝信号即刻零二次追问放行。
   - `SKILL.md` 骨架采用冷峻工程语言，血肉必须用目标人物第一人称原声撰写；内部立场校验优先采用第三人称客观视角抵御称呼型谄媚。
   - 交付前必须通过 `python3 -m engine.validate pass2` / `skill` / `eval-stylometry` 确定性门禁校验。
5. **反静态分类学与动态锚定**
   - 严禁使用 MBTI、九型人格、大五人格、依恋类型等静态标签；采用 CAPS `if...then...` 情境行为签名 + 思维开放向量建模。
   - 废弃全量静态人设卡与盲信会话压缩：运行时按话题过滤最小属性集，并在每 8–15 轮及每次上下文压缩后重注 ~110-token 短原声锚点（`recall.py` fail-closed 隔离 `quarantine_negative`）。

## 2. 总控高通过率铁律（Orchestrator High-Pass-Rate Rules）

1. **零正文前置探针**：进入 Stage 0 前必须先跑 `python3 -m engine.cli probe --file <export>`，仅核查字段名、发言人与截断样本，严禁把原始正文拉入总控上下文。
2. **总控盲视隔离与均衡扇出**：总控全程不读原始聊天记录，只接收子代理 ≤5 行结构化元摘要；Pass 2 Map 将 `pass2_chunks/` 按时间归并为 3 组均衡批次（Early/Mid/Recent，每组 50k–80k 字符）与 Pass 1 同步并发。
3. **Stage 1 分布体检**：不迷信退出码 `0`，放行前必查 `high_signal_early_count`（跨年语料不得为 0）、`k_signatures` 无表情碎片、分片无截断，异常则就地校准重跑。
4. **访谈前独立对抗审计**：Pass 2 Reduce 通过 `validate pass2` 后，进入 Pass 2.5 前必插一道只读对抗审计子代理，核查跨产物时效矛盾、过度拼接与敏感八卦外溢。
5. **访谈强制脚本门禁与模糊收束**：Pass 2.5 每轮发前强制跑 `engine.validate interview-draft`；若用户反馈问题模糊，立即收束为具体选项边界的结构化多选/单选决策，不拉锯。
6. **正交双验收与双包物理拆离**：Stage 4（启封盲测集做动态评估）与独立终审子代理（零盲测接触，查协议零污染与 `SKILL.md` 密度）并行执行；若评估暴露确定性脚本缺陷则当场热修并同步，交付时必须将**干净通用仓库**与**个人成品+双盲包**物理拆离打包。

## 3. 三大交叉模块导航

- **模块一 · 工作流程控制**：先读 `protocols/CONTRACT.md` 与 `protocols/pipeline.yaml`，按当前 Stage 加载 `protocols/prompts/` 对应单阶段协议。
- **模块二 · 科学性研究**：构建期 Agent **仅读 `research/INDEX.md`**；`research/tracks/*.md` 与 `research/REFERENCES.md` 仅用于人类审计与协议修订，严禁在构建期会话全量载入。
- **模块三 · 机器化的代码**：所有前置探针、凭证过滤、90s 话轮重构、F1–F12 语用/摩擦/时间衰减统计、预切分采样、盲测封存、运行时 ~110-token 锚点召回与确定性质量门禁一律由 `engine/` 完成。

## 4. 标准执行入口

1. 零正文前置探针：`python3 -m engine.cli probe --file <chat_export>`。
2. 创建 `processing/<run_id>/` 并复制 `workspaces/_template/run.yaml` 填入参数，运行 `python3 -m engine.cli run --workspace processing/<run_id>` 并核验分布体检输出。
3. 严格按 `protocols/pipeline.yaml` 逐阶段开启独立子代理执行 Pass 1 ∥ Pass 2 Map → Pass 2 Reduce → 访谈前对抗审计 → Pass 2.5（总控亲自访谈）→ Stage 3 → Stage 4 ∥ 独立终审。
