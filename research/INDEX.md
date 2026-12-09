# Research Index（构建期唯一实证摘要入口）

> **构建期 Agent 阅读铁律（v2.1）**：构建期 Agent 会话**仅允许加载对应阶段的 `protocols/prompts/<stage>.md` + 本文件（`research/INDEX.md`）**，**禁止全量加载 `research/tracks/*.md`**。`research/tracks/01..05.md`（正文）与 `research/REFERENCES.md`（全轨道去重文献 URL 总表）仅作为**人类审计与协议修订档案**保留。

| 人类审计轨道档案 | 核心实证硬结论（2 句话摘要） | 对应消费阶段 |
| :--- | :--- | :--- |
| `tracks/01-stylometry-pragmatics.md` | 短 IM 场景中表层清洗等于语用摧毁：须先按 90–120s 聚合话轮，并在未分词原稿上提取标点/边界字符 n-gram、长度条件句号率、单字与叠词微回应（`嗯` vs `嗯嗯`）、10× 沉默违背与定向协调度。单配对语料须以双人边界声明剥离对方牵引力，并保留共同基础昵称、内嵌表情与黑话。 | `engine/`、Pass 1 |
| `tracks/02-llm-persona-failures.md` | 更大模型与 LoRA/SFT 不消除人格坍缩（甚至推高脸谱化至 d=13.7）；仅混入 1 条话题无关属性即令过载飙升 +22.4 pp（见 A2）；静态人设 8 轮内衰减且会话压缩无法重置（见 A3），须靠 PRISM What/How 物理隔断（B1）、约 110-token 短锚点重注、高熵遗忘（B2, H>1.4）与确定性 C1–C4 危机门控（B3）破局。 | Pass 1、Pass 3 |
| `tracks/03-cognitive-longitudinal.md` | 拒绝静态量表，改用摩擦触发器（延迟突增 z>1.5、形式让步+转折、无标记极简抗拒建议）打捞关键事件包，在 Du Bois 立场三角与 Argyris 使用理论下提取判断尺子与默认动作。2.5 年语料以 30 天月窗 + 180 天半衰期（有效样本 N_eff≈5,362）与双时态版本控制防“历史缝合怪”。 | `engine/segment.py`、Pass 2 |
| `tracks/04-dual-lens-interview.md` | 轻量 CCRT 中内在愿望 W 信度跌至 κ=0.33、LLM 自动识别防御机制最佳 F1 仅约 30%，故前置卷宗只存跨 ≥3 个自然月的客观 RO/RS 事实与 2–3 个竞争 W 假设。访谈执行 3–5 轮双镜编排（A 镜 CCRT + B 镜 IPA/微观现象学“去为何化”）+ 回合级双通道 Critic Gate（拦截 28.7% 复合多问与 88% 社交阿谀）+ 三态留白直通。 | Pass 2.5 |
| `tracks/05-adversarial-eval.md` | MT-Bench 85% 人机一致率中近九成来自长度与 Markdown 排版表层继承，剥离后角色扮演残差一致率跌至 34.2%–40.7%（低于抛硬币）。验收须采用四类多轮轨迹探针（Slow Relax / Pushback Fold / Register Flip / 危机 10 轮拒绝）+ 无裁判语体指纹 + ≥15 分钟双盲三方人工图灵验收。 | Stage 4 |
