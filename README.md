# Cyber Presence Engine (v2.1)

基于实证研究与协议分离架构的**个人赛博在场（Cyber Presence）多会话蒸馏引擎**。将长周期、高噪声的一对一私密即时通讯记录，编译为低幻觉、抗漂移、带动态记忆锚点、无需微调的可移植 Agent Skill 包（`SKILL.md` + `references/episodes.jsonl` + `scripts/recall_episodes.py` + 4 行全局路由片段）。

## 三大交叉核心模块

1. **工作流程控制（`AGENTS.md` + `protocols/`）**
   - **协议与流程目录彻底分离**：主仓库零个人隐私，所有运行实例严格落在 `.gitignore` 忽略的结构化目录 `processing/<run_id>/`（含 `00_raw/`、`01_deterministic/`、`01_sealed_eval/`、`02_analysis/`、`03_compiled/`、`04_eval/`）。
   - **物理盲测防火墙**：`01_sealed_eval/sealed_eval_set.jsonl` 独立成目录封存，Stage 2/3 严禁触碰。
2. **科学性研究（`research/`，构建期上下文去腐化）**
   - 构建期 Agent 会话**仅加载 `protocols/prompts/<stage>.md` + `research/INDEX.md`**，禁止全量载入 `research/tracks/*.md`。
   - `research/tracks/01..05.md`（正文）与 `research/REFERENCES.md`（全轨道去重 URL 总表）作为人类审计与协议修订档案保留。
3. **机器化确定性代码（`engine/`，纯 Python 3 标准库零依赖，单文件 <300 行）**
   - `normalize.py`：兼容 `time`/`ts`/`timestamp`、保留并对 `quote` 引用做硬 PII 脱敏、支持 `partner_sender` 双人白名单过滤、保护纯省略号与微信内嵌表情（如 `[愉快]`）。
   - `stylometry.py`：F1–F12 确定性语用指纹（含 `recent_180d` / `recent` 365d / `early` 三切片、放宽 3× 相对比率的 `k_signatures`、紧凑 ~400–600 token `render_stylometry_brief` 摘要）。
   - `segment.py`：F9 摩擦打捞与 180 天半衰期衰减（封顶 `stance_hits<=8` 与 `friction_score<=20.0` 防超长会话霸榜）、分层导出 `pass1_sample.txt`（≤40 会话）与按时间顺序切分的 `pass2_chunks/chunk_NN.txt`（每片 ≤20,000 字符）+ `manifest.json`。
   - `recall.py`：fail-closed 隔离 `quarantine_negative` 与缺失 `pool` 条目、纯中文 bigram + 英文词检索、按完整对话条目边界截断的 ~110-token 短锚点。
   - `validate.py`：面向 Pass 2、Pass 2.5 访谈草稿、Stage 3 Skill 成品与 Stage 4 无裁判文体偏差的 4 项确定性 CLI 门禁。

## 流程反哺协议（v2.1 实践升级记录）

在 5.6 万条真实双人微信导出语料上的实测反哺了三项协议与引擎升级：
1. **字段与语用形态**：真实导出含 `time` 时间字段、结构化/字符串 `quote` 引用字段以及 `[愉快]` 等微信内嵌表情，已纳入标准化与引用脱敏，并在紧凑采样中以 `[回: ...]` 保留指代上下文。
2. **长语料确定性预切分**：5.6 万条级语料严禁整包灌入上下文，改由 Stage 1 确定性生成 `stylometry_brief.md`、`pass1_sample.txt` 与 `pass2_chunks/chunk_NN.txt`（+ `manifest.json`）供 Pass 1 与 Pass 2 Map-Reduce 直接消费。
3. **构建期上下文减负**：抽离 103k 字符冗余参考文献至 `research/REFERENCES.md`，并把 `tracks/` 降级为人类审计档案，避免文献噪声反噬构建期推理精度。

## 快速开始

```bash
# 1. 运行确定性单元测试
python3 -m unittest discover -s tests -v

# 2. 初始化独立运行目录（被 .gitignore 忽略）
mkdir -p processing/run-01/00_raw
cp workspaces/_template/run.yaml processing/run-01/run.yaml
# 编辑 processing/run-01/run.yaml 填入聊天导出路径、target_sender 与 partner_sender

# 3. 执行 Stage 0 + Stage 1 确定性统计、预切分与物理防火墙封存
python3 -m engine.cli run --workspace processing/run-01

# 4. 各阶段完成后的确定性门禁校验示例
python3 -m engine.validate pass2 --workspace processing/run-01
python3 -m engine.validate interview-draft --text "待发访谈问题？"
python3 -m engine.validate skill --workspace processing/run-01 --slug <slug>
```

随后按 `protocols/pipeline.yaml` 顺序，为 `stage2_pass1` → `stage2_pass2` → `stage2_pass2_5` → `stage3_compile` → `stage4_adversarial_eval` 各自启动独立 Agent 会话，仅加载对应 `protocols/prompts/<stage>.md` 与 `research/INDEX.md`。
