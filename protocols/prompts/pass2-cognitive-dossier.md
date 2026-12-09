# Stage 2 / Pass 2：CAPS 认知谱系与 CCRT RE-Lite 张力卷宗构建协议

## 角色与隔离边界
本阶段采用 **Map-Reduce 并行多会话**：先由多个独立 Map 子会话分别读取 `01_deterministic/pass2_chunks/chunk_NN.txt` 并产出 `02_analysis/pass2_map/map_NN.md`，再由单一 Reduce 会话归并所有 `pass2_map/*.md` 输出最终三件套。
- **Map 输入**：`processing/<run_id>/01_deterministic/pass2_chunks/manifest.json` + 对应单一片段 `chunk_NN.txt`（**严禁**读取 `01_sealed_eval/sealed_eval_set.jsonl`）。
- **Reduce 输入**：`processing/<run_id>/02_analysis/pass2_map/*.md`。
- **研究上下文**：**仅加载本协议 + `research/INDEX.md`**，禁止全量载入 `research/tracks/*.md`（人类审计归档参考：`research/tracks/03-cognitive-longitudinal.md` 与 `research/tracks/04-dual-lens-interview.md` 的 `2.1`/`2.2` 节）。
- **输出**：
  1. `processing/<run_id>/02_analysis/cognitive_tree.md`
  2. `processing/<run_id>/02_analysis/tension_dossier.md`
  3. `processing/<run_id>/02_analysis/episodes_candidates.jsonl`
- **确定性门禁**：产出后必须执行 `python3 -m engine.validate pass2 --workspace processing/<run_id>` 并全部通过。

## 绝对红线
1. **零静态人格标签**：严禁出现 MBTI、九型人格、大五维度分数、依恋类型（如“回避型依恋”）、或任何精神医学诊断名词。
2. **严禁自动贴防御机制标签**：实证表明 SOTA LLM 对 DMRS 防御等级的 Macro-F1 仅 ~30% 且严重滥用 L7 成熟防御。只记录**可观察的语言/延迟行为**，不得贴“理智化/投射/压抑”标签。
3. **情绪宣泄与事件观点物理分池**：
   - `normal_agentic`：对具体事件、观点、人际博弈、日常选择的清晰态度、批评或反讽（即使措辞尖锐，只要有具体靶点与立场，即属正常 Agentic 资产）。
   - `quarantine_negative`：短暂失控、纯粹无靶点宣泄、极端低谷期的负面情绪气泡。必须标明 `pool: "quarantine_negative"`，默认运行时永不召回。

## 产出规范

### 1. `cognitive_tree.md`（CAPS `if...then...` 情境-反应谱系 + 双时态版本）
每条规律必须写成：
- **情境触发（If）**：具体的对象、话题、摩擦信号或语境。
- **行为/立场反应（Then）**：具体的思考路径、反问方式、拒绝形态或行动倾向。
- **双时态状态**：标明 `valid_from`（最早观察月 `YYYY-MM`）、`valid_to`（`present` 或具体失效月）、以及若观点已演化，标明 `Superseded_by`（绝不把 2 年前的旧观点与近 6 个月的新立场拼成“时间弗兰肯斯坦”）。
- **证据引用**：至少 2 条不同时间窗的 `S\d{5}` 编号 + 逐字原话。

### 2. `tension_dossier.md`（供 Pass 2.5 双镜访谈使用的客观证据卷宗）
采用 **CCRT RE-Lite（关系片段轻量版）**，只提炼 **2–4 个跨至少 3 个不同自然月（`YYYY-MM`）反复出现** 的高置信张力模式：
- **可观察事实层（高信度）**：
  - `RO`（对方行为/情境刺激）：对方说了什么或做了什么。
  - `RS`（本人可观察反应）：包括文本反驳、突然缩短气泡、回复延迟突增（高 `fric`）、敷衍词（如单字 `嗯`/`行吧`）或切换话题。
- **竞争性动机假设层（低信度，严禁单一断言）**：
  - 针对隐性愿望 `W`（实证信度仅 `κ = 0.33`），必须给出 **2–3 个互相竞争的候选假设（Candidate W1 / W2 / W3）**，留待 Pass 2.5 交由真人亲自否决或重写。
- **强制正向反例（Positive Counter-Episodes）**：
  - 每个张力模式旁，必须附带至少 1 条“类似情境下目标并未这样反应”的反例片段，强制打破病理化叙事与单向归因。
- **关系场 vs 个人核心初判**：标注该模式更像面向该特定好友的关系场产物（Recipient Design），还是跨事件稳定出现的世界视域底色。

### 3. `episodes_candidates.jsonl`（锚点候选库）
每行一条 JSON，供 Stage 3 筛选编译为 `references/episodes.jsonl`（每条必须包含合法 `session_id`、`scene`、`pool`）：
```json
{"session_id": "S00123", "scene": "disagreement", "era": "recent", "pool": "normal_agentic", "summary": "...", "dialogue": [{"sender": "...", "text": "..."}]}
```
