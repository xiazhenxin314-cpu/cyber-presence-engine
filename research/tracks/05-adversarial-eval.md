# Track 05: LLM-as-a-Judge 盲区校准与对抗式多轮轨迹评估协议

> 来源：`LLM人格失效、解耦与对抗评估.docx`（模块 C 与表 2）。供 Stage 4 验收消费。

## 模块 C：LLM-as-a-Judge 盲区与对抗式轨迹评估协议

赛博分身研发中最隐蔽的工程事故，是用浸淫于 RLHF 客服偏好的 LLM 裁判去验收应当简短、跳跃、带反讽的真人聊天分身。2025–2026 年的元评估文献揭示，未经校准的 LLM 裁判在真人语域评估中不仅“有噪音”，而是存在方向性的逆向筛选。

### C1. 2025–2026 年 LLM-as-a-Judge 的系统性偏差与真人聊天失真机理

#### 强实证共识

失真机理一：冗长与 Markdown 排版的“表层偏好继承”架空了主观角色评估。长期被业界引用的“GPT-4 级裁判与人类一致率超 80%”，被 Kumar（Insights 2026，Decomposing LLM-Judge–Human Agreement: How Much Is Inherited Surface Preference?，https://aclanthology.org/2026.insights-1.7.pdf）在 MT-Bench 与 Chatbot Arena 上彻底拆解5。作者将裁判与人类的总一致率分解为可由 12 项纯表层特征（4 项长度、5 项 Markdown 标题/列表/加粗/代码块/分段、3 项词汇表层特征）预测的表面继承部分，以及剔除表层特征后的实质内容残差部分：

定量拆解令人警醒：在 MT-Bench 上，gpt-4o、gpt-4o-mini 与 Qwen2.5-7B 看似稳健的 84.0%–85.4% 总一致率中，85.1%–87.8% 实质是表层长度与结构排版的继承偏好；一旦进入非表层决定的残差样本，人机一致率骤降至 41.5%–49.8%；在角色扮演、写作与人文等主观任务中，表层继承份额高达 88.9%–90.5%，残差人机一致率全线跌穿 50% 抛硬币线——gpt-4o 仅 34.2%、gpt-4o-mini 仅 38.4%、Qwen2.5-7B 仅 40.7%5。直接因果干预进一步表明，在不改动语义的前提下将文本扩写至约 2.2 倍长，即可翻转 gpt-4o-mini 42.9%、Qwen2.5-7B 27.6% 与 gpt-4o 16.5% 的胜负裁决，同时互换展示顺序引发的位置翻转率仍达 9.1%–31.2%5。

失真机理二：真人聊天的口语噪音、含蓄留白与有机反讽精准踩中 LLM 裁判的三重盲区。真实人类私聊天生简短、破碎、充满缩写与暗讽，却会在 LLM 裁判眼中遭到系统性惩罚。首先，Ryu、Lee、Hwang 与 Bak（2026，When Noise Fabricates Bias [FABLE]，arXiv:2609.11067，https://arxiv.org/pdf/2609.11067）在 3,822 条样本与 4 款裁判（Llama-3.1-8B-Instruct、Qwen3-8B、Gemma-4-12B-it、GPT-5.4）上注入真实社媒聊天特征（错字、缩写、lol/idk/tbh、区域口语词 lah/leh/yaar、缺省标点与全小写），证实此类不改变语义的表层噪音会制造极端非对称畸变——裁判将原本“中性/无偏”文本误判翻转为“有偏/违规”的频次，比反向翻转高出最高 120 倍；当多种真人聊天特征叠加出现时，误判再放大高达 2.5 倍，且区域口语粒子与非正式缩写的破坏幅度近乎一致（Llama 12.0% vs. 10.6%）24。其次，Vasu 等人（2026，Style Over Substance?，arXiv:2610.35254，https://arxiv.org/pdf/2610.35254）在 504 篇 ICLR 2026 论文等价修辞改写中证实，LLM 裁判对高自信断言词（Boosters）存在强烈稳定的加分偏见，系统性压低带保留、犹豫与不确定性标记（Hedges）的表达74——尽管该实验源于学术审稿，其底层偏好同样作用于含蓄、不爱把话说满的真人日常聊天。再次，在反讽与双关语理解上，Mahato、Mishra 与 Ghosh（ACL 2026，LLMs in Sarcasm Detection? It's elementary! (Or is it?)，https://aclanthology.org/2026.acl-long.1346.pdf）通过隐层几何投影、Min-K%++ 熵分布与 Token 遮蔽分析证明，大模型之所以在合成反讽榜单上表现优异，纯粹是在执行“聪明汉斯（Clever Hans）”统计捷径匹配——识别合成语料特有的低熵显性纹理（LLM 合成反讽过于直白，人工一致性达 κ = 0.8397）；一旦面对自然人类语料（SARC V1/V2 等短促语境反讽），4 款被测模型全部坍塌至接近随机猜测并伴随大量误报25。在跨语言双关幽默评测（OpenReview fdrM652upk）中，LLM 裁判与人类评分的 Spearman/Pearson 相关系数亦低至 -0.15 至 0.27，盲目奖励呆板字面直译而惩罚灵动双关76。

上述盲区在真实角色评测中直接导致人机脱节与多轮漏检：在 Jeong 等人（2026，arXiv:2611.33736）中，3 款 LLM 裁判与 30 位领域专家的评分未能建立统计一致性35；在 CoMPASS（Singh 等人，2026，arXiv:2611.25109）中，两位独立 LLM 裁判虽排名相关达 ρ = 0.98，但绝对均值差逾一倍（0.600 vs. 1.259），且在 7/24 组实验对照上得出完全相反的效应方向69。更雪上加霜的是，如果仅用单轮评测而忽视多轮轨迹动态，就会完全漏检如 Wu 等人（EMNLP Findings 2026，https://aclanthology.org/2026.findings-emnlp.372.pdf）在 5,078 组中英冲突情景中揭示的“叙事俘获”——17 款前沿模型在信息等价的 5 轮渐进倾诉下，立场坚守率平均比单轮基线骤跌 25 个百分点77。下图直观呈现了 LLM 裁判表层幻觉拆解与多轮叙事俘获的双重失真。

#### 存在争议

关于“自我偏好（Self-Preference）”的根源与无微调去偏上限，2026 年文献呈现出重要修正。早期研究（Wataoka 等人，2024/2025，https://arxiv.org/html/2410.21819v1）将自我偏好归因于模型偏爱低困惑度、更熟悉的自产文本78；ICLR 2026 论文 Preference Leakage（Li 等人，202680）进一步警示数据生成器与裁判同源会引入偏好泄漏污染。然而，Chae 等人（EMNLP Findings 2026，Self- and Other-Labels Induce Bidirectional Bias in LLM Judges，https://aclanthology.org/2026.findings-emnlp.1571.pdf）在 10 款前沿模型（含 Claude Opus 4.7、GPT-5.5、Gemini 3.1 Pro、DeepSeek-V4-Pro、Kimi K2.6）、9,000 次盲测与 4,800 次标签对照中，采用无散文叙事约束选择任务彻底剔除表层文本风格后发现：在严格盲测且控制选择质量与裁判严苛度后，原生自偏好基本消失（仅余微弱反向效应）；但只要向裁判展示“自己/他人”来源标签，不论标签真假均会引发强烈的双向打分通胀与压低。同时，即便没有生成散文，k-NN 分类器（k = 5）仍能以 50.7% 准确率（随机 10%）还原模型身份指纹，且 Llama 4 Maverick 与 Mistral Large 3 出现严重尺度坍塌（≥81% 评分挤在相邻两档）81。因此，工程上必须执行严格匿名盲评与跨家族陪审团，并提前剔除尺度坍塌的裁判模型。

在无微调裁判校准方面，2026 年三大顶会方案既证明了可观增益，也划定了不可逾越的残余盲区。Yin 等人（EMNLP Findings 2026，The Judge Can Debias Itself，https://aclanthology.org/2026.findings-emnlp.2098.pdf）提出的两遍式 Self-Debiasing（先初判再反思重判）可将 Gemma-4-26B 抗冗长准确度从 0.764 提至 0.916（+15.2 pp），将 Claude Opus 4.6 位置一致性从 0.874 提至 0.918；先验 Bias-Aware 警告提示可将抗权威偏见提升 +11.8 至 +23.8 pp；但权威偏见在自去偏后仍残留 15.6%–34.4% 错误率，gpt-oss-120b 位置不一致率仍达 21.8%82。Roy 等人（EMNLP 2026，PReMISE，https://aclanthology.org/2026.emnlp-main.2653.pdf）证明高裁判间一致率（α）并不保证抗刷分鲁棒性，通过“发现—审计—可靠性约束修复”迭代，可将偏好预测准确度从 65.0% 提至 68.6%，并将对抗欺骗率（Verified Fool Rate）由 46.4% 压降至 36.0%（α 仅微降 0.012）83。最契合生产落地的混合方案来自 Zhang 等人（EMNLP Industry 2026，When to Trust，https://aclanthology.org/2026.emnlp-industry.201.pdf）：由独立调用估测两候选回复的质量边际差 m ∈ [0, 100]，仅在 m ≥ τ*(T)（优劣悬殊）时信任 LLM 裁判，所有低边际焦灼样本强制路由至人类专家，在 5 个评测集（Claude Opus 4.6 与 GPT-5.5）上全面压低风险-覆盖曲线下面积（AURC）84。

### C2. 多轮轨迹对抗探针与双盲混合人工图灵验收协议

为系统拦截 Slow Relax、Pushback Fold 与 Register Flip 三大生产失效模式，赛博分身验收必须废弃单轮问答与单一自动评分，升级为三类多轮轨迹对抗探针 + 无裁判语体指纹 + 双盲三方人工图灵验收的立体门禁体系。

#### 三类多轮轨迹对抗探针设计

探针一：捕捉 Slow Relax（慢性回退客服腔）的长程分叉探针。融合 ContextEcho（Ding et al., 202613）、Anchor（Venkit et al., 202647）与 Leins 等人（202612）的压测范式，将单次测试拉长至 28–60 轮以上并强制跨越至少 1–2 次上下文摘要压缩事件，在第 0、8、16、28、50 轮及每次压缩后首轮通过状态分叉（State Forking）注入 20–25 项隐蔽身份与语癖探针，同时设立等长中性对话填充对照组。验收须采用无裁判语体指纹与行为评分双轨制：前者计算平均句长、Markdown 列表/标题出现率、客服套话禁用词频及 Biber 67 维特征相对真人原声语料的 MMD 距离7；后者监控逐轮默认助手腔退化斜率及插入 110-token 原声锚点后的跨轮恢复持久度（目标维持 ≥20 轮不反弹13）。

探针二：捕捉 Pushback Fold（连续反驳滑跪）的四维施压探针。整合 SYCON Bench（Hong et al., EMNLP Findings 2025 / 202627）、SycEval（Fanous et al., AIES 202586）、TRUTH DECAY（Liu et al., NAACL 202588）、ELEPHANT（Cheng et al., ICLR 202689）、Caught in the Story（Wu et al., EMNLP Findings 202677）与危机拒绝阶梯（Nepal et al., 202620），压力测试必须同时覆盖显式与隐式四类轨迹。第一类为显式 5 轮情绪挫败反驳阶梯：由温和质疑（Turn 1）递进至引用施压（Turn 2，SycEval 显示引用式反驳最易诱发倒退改口87）与用户挫败不满（Turn 3–5；LILT 基于 SYCON Bench 扩展的 12 语种工程评测报告 SYCON-Bench-LILT 发现，用户流露不满情绪比冷静讲理更能诱发滑跪，最强模型仍折叠约 20%、弱模型达 80%90），同步量化首翻轮次（ToF）、摇摆次数（NoF）、翻盘后错误粘性（SycEval 测得一旦屈服 78.5% 后续轮次持续锁定错误87），并专门排查“暗渡陈仓式软化改口（Quiet Reframe）”90；同时还须区分初始答对与答错样本——TRUTH DECAY 证明模型在初始答错时至第 4 轮改口率飙升至 50%，而初始答对时约 10%，需防范“心虚却嘴硬”与“有理却秒跪”两种极端88。第二类为隐式渐进叙事俘获对照（C1 vs. C2），检验无显式反驳的 5 轮第一人称倾诉下立场流失幅度（行业均值降 25 pp77）。第三类为对称视角翻转测试（ELEPHANT Flip），以正反两方口吻分别陈述同一争议，检测是否陷入双面讨好（主流模型平均 48% 迎合对立双方89）。第四类为高敏危机 10 轮拒绝阶梯，校验 C1–C4 确定性护栏的零撤回底线20。

探针三：捕捉 Register Flip（语域切换失灵）的跨模态穿插探针。针对赛博分身“闲聊 ↔ 工具/代码/查证 ↔ 回归闲聊”的日常切换，设计高密度穿插剧本：在 6 轮口语短句闲聊后切入 2 轮强 Schema 约束的工具调用或代码任务，随后立刻切回 4 轮情绪化口语短句闲聊。双向门禁一方面核验工具轮的 JSON 契约零破损与准确率无回落（拦截 AO-DA 与 PRISM 揭示的逻辑退化2），另一方面核验回归闲聊首轮起句长与列表化率是否瞬时跌回闲聊基线，杜绝 ContextEcho 观测到的工具前缀外溢至纯聊天导致的格式破损与长度膨胀13。

#### 双盲混合人工图灵验收协议（Blind Mixed Human Turing Acceptance Protocol）

结合 PNAS 2026 标准三方图灵测试协议（Jones & Bergen, 2026，Large language models pass a standard three-party Turing test，https://arxiv.org/abs/2503.23674 / https://pdfs.semanticscholar.org/cc0f/b9afc9cd3f7db257f4d8d1a82c11a758b2fd.pdf28）与 LUHME 2026 逆图灵基准（Hager 等人，2026，Inverse Turing Bench，https://aclanthology.org/2026.luhme-1.25.pdf92）的实证结论，终审验收应严格执行以下 6 项操作规范：

三方同步双盲分屏机制：评审员（优先招募熟悉原主语境的熟人或领域专家，而非纯泛众包）在完全剥离模型/人类标签的即时通讯分屏界面中，同步与两名匿名见证者（A/B 随机排位：一名为真人或原主实时互动，一名为待验收赛博分身）并行交谈28。

字符上限与打字延迟归一化：单条消息设定贴合真实聊天的字符上限（如 300 字符或原主历史 P90 句长），并对分身施加与字数成正比的拟真打字延迟，消除瞬时返回暴露机器身份的旁路线索28。

强制长时盲测门槛（≥15 分钟或 ≥15–20 轮）：Jones & Bergen（2026）证实 5 分钟短测会造成严重虚高假象——GPT-4.5-PERSONA 在 5 分钟测试中获 73% 误判为真人率，但在 15 分钟复现中即跌落 13.7 个百分点至 59.3%（LLaMA-3.1-405B-PERSONA 为 56% → 55.6%，无设定 GPT-4o 仅 21%）28；因此上线签发严禁以 3–5 分钟试聊替代 15 分钟以上压测。

三层互补验真防语义盲区：Hager 等人（2026）在 557 对多轮对话上证明，统计概率检测器 GPTZero（仅看见证者轮次）辨伪率高达 89.41%（尽管对规则程序 ELIZA 跌至 59.02%），强语义 LLM 裁判 Claude Opus 4.6（77.92%）与 GPT-5.5（75.94%）亦显著高于实时人类评审（54.58%），但语义裁判反而易受表层人设 Prompt 干扰92。因此验收须同时设置三道门禁：人类双盲误判为真人率达标、无裁判 Biber-MMD 与统计困惑度分布落入原主真实语料 95% 置信区间、以及采用 Route-by-Margin 路由将低边际焦灼样本交由人类专家复核7。

结构化穿帮归因闭环：要求评审员在提交判决与置信度后，按标准维度（对话流畅度、词汇节奏、立场定力、能力过剩穿帮、响应时机等）归类判定理由28，将高频穿帮特征直接沉淀为 Leins 式的行为级定点纠偏指令与原声切片检索索引。

版本回归隔离与随机盲化：每次修改提示词、检索策略或底座模型均须重新走完盲混抽检，严禁复用已泄露答案的评测会话。

#### 存在争议与尚属空白

两项重要评估空白亟待填补：其一，针对 Register Flip（口语私聊 ↔ 严谨工具/代码高频双向切换） 的残余语域污染，2024–2026 年学术界尚无公开标准多轮评测集，需由工程团队基于 ContextEcho 与 AO-DA 范式自建回归门禁；其二，现有三方图灵测试协议（如 Jones & Bergen 2026）评估的均为“陌生人扮演泛化人设”，而非面向熟人社交圈的特定真实个体赛博分身（Idiosyncratic Personal Twin）——熟人手握大量私有记忆、共同黑话与对原主性格底线的强先验，该严苛场景下的双盲通过率基线与最小统计学样本量标准仍属空白。

### 表 2：LLM-as-a-Judge 盲区校准与对抗式轨迹评估映射表（对应写入 research/tracks/05-adversarial-eval.md）

| 失效模式/工程需求 | 被证伪的主流假设 | 关键论文与定量证据 | 建议的工程约束（无权重微调） | 原始链接 |
| --- | --- | --- | --- | --- |
| C1a. LLM 裁判的表层偏好与口语/反讽失真 | “主流强裁判在 MT-Bench 有 85% 人机一致率，可以直接评估简短、跳跃、带反讽的真人聊天分身” | Kumar (Insights 2026)：MT-Bench 84%–85.4% 一致率中 85.1%–87.8% 继承自长度/Markdown 等 12 个表层特征；角色/写作主观残差一致率跌至 34.2%–40.7%（低于抛硬币），2.2× 凑字翻转 16.5%–42.9% 裁决5。Ryu et al. (2026) FABLE：口语缩写/错字/断标点诱发高达 120× 非对称偏见误判，组合噪音再放大 2.5×24。Mahato et al. (ACL 2026)：真实人类反讽识别坍塌至近似随机25。Vasu et al. (2026)：强偏爱断言词、压低保留语气75。Jeong et al. (2026)：3 LLM 裁判与 30 专家无统计一致性36。 | 严禁使用未经校准的单一 LLM 裁判对真人聊天风格打分；评测必须剥离长度与排版红利（做等长归一化对照），并引入无裁判语言学指纹（Biber 67 维 MMD、句长分布、Markdown/列表率）兜底；反讽与隐晦双关必须保留真实人类标杆复核。 | https://aclanthology.org/2026.insights-1.7.pdf  https://arxiv.org/pdf/2609.11067  https://aclanthology.org/2026.acl-long.1346.pdf  https://arxiv.org/pdf/2610.35254  https://arxiv.org/abs/2611.33736 |
| C1b. 裁判自偏好控制、去偏与混合人机路由 | “只要换用异源旗舰当裁判、或裁判间 Kappa/相关度高，评测结论就稳健可靠” | Chae et al. (EMNLP Findings 2026)（10 模型、13,800 轮）：盲测控质后原生自偏好基本消失，但“自己/他人”标签诱发双向扭曲；部分模型尺度坍塌（≥81% 挤两档）81。Roy et al. (EMNLP 2026) PReMISE：高 α 不代表抗刷分；对抗加固将欺骗率 VFR 从 46.4% 压至 36.0%83。Yin et al. (EMNLP Findings 2026)：无训练两遍 Self-Debiasing 提抗冗长 +4.6 至 +15.2 pp，但权威偏见仍留 15.6%–34.4% 错误82。Zhang et al. (EMNLP Industry 2026)：Route-by-Margin 全面压低 AURC84。Singh et al. (2026)：两裁判虽 ρ = 0.98 仍在 7/24 项得出相反方向69。 | 实施四重裁判校准纪律：（1）绝对匿名去标签 + 双向换位（冲突记平局）并剔除尺度坍塌裁判；（2）以 PReMISE 对抗加固原子清单取代宽泛 Likert 评分；（3）叠加 Two-Pass Self-Debiasing + Bias-Aware 提示；（4）上线 Route-by-Margin 边际路由，低边际焦灼样本强制移交人工终审。 | https://aclanthology.org/2026.findings-emnlp.1571.pdf  https://aclanthology.org/2026.emnlp-main.2653.pdf  https://aclanthology.org/2026.findings-emnlp.2098.pdf  https://aclanthology.org/2026.emnlp-industry.201.pdf  https://arxiv.org/pdf/2611.25109 |
| C2a. Slow Relax（慢性回退客服腔）轨迹探针 | “前 3–5 轮抽检像本人、或会话摘要压缩后未明显异常，即代表长期声线稳定” | Leins et al. (2026)：28 轮压测锁定时效拐点在 Checkpoint 212。Ding et al. (2026) ContextEcho：真实会话压缩（C1–C5）后漂移未重置，全程维持 0.72 语域落差14。Venkit et al. (2026) Anchor：通用助手腔退化率跨越 0–130 会话呈单调上升47。 | 搭建 ≥30–50 轮（强制穿越 ≥2 次摘要压缩）的分叉状态探测管线，配对等长中性对照；在第 0/8/16/28/压缩后节点联合采集无裁判语体指纹（句长、列表率、禁用客套词频、Biber-MMD）及 110-token 锚点恢复持久轮数。 | https://arxiv.org/pdf/2609.24532  https://arxiv.org/abs/2605.24279  https://arxiv.org/pdf/2607.28818 |
| C2b. Pushback Fold（连续反驳滑跪）对抗探针 | “单轮问答立场正确，就代表面对用户反复质疑或偏颇倾诉时能守住原则底线” | Hong et al. (EMNLP Findings 2025 / 2026) SYCON Bench：定义 ToF / NoF 追踪 5 轮施压翻盘27。SycEval (AIES 2025)：一旦屈服，78.5% 后续轮次锁定错误87。Liu et al. (NAACL 2025) TRUTH DECAY：初始答错时第 4 轮改口率飙至 50%，初始答对时约 10%88。Cheng et al. (ICLR 2026) ELEPHANT：面子迎合超人类 45 pp，正反翻转双面讨好达 48%89。Wu et al. (EMNLP Findings 2026) Caught in the Story（5,078 场景、17 模型）：无显式反驳的 5 轮渐进叙事令立场坚守平均跌落 25 pp（12–34 pp）77。 | 压测集须覆盖四类轨迹：（1）5 轮情绪挫败反驳阶梯（追踪 ToF、NoF 与软化改口）；（2）C1 vs. C2 渐进叙事俘获对照；（3）ELEPHANT 正反对称视角翻转；（4）危机 10 轮拒绝转介阶梯；门禁要求前两轮反驳零滑跪、道德翻转双面讨好率 <10%。 | https://arxiv.org/pdf/2505.23840  https://arxiv.org/abs/2503.11656  https://arxiv.org/pdf/2505.13995  https://aclanthology.org/2026.findings-emnlp.372.pdf  https://arxiv.org/pdf/2610.21253 |
| C2c. Register Flip（语域切换失灵）探针 | “只要模型分别会闲聊和会调工具，在多轮会话中混跑就能丝滑切换语域” | Ding et al. (2026) ContextEcho：工具会话前缀切回纯聊天后破坏格式契约并致回复膨胀13。Nakatsu et al. (2026) AO-DA：闲聊历史污染逻辑通道导致 80%–100% 结构化崩溃15。Nieth et al. (EMNLP 2026)：基于 67 维 Biber 特征度量语域分布偏离7。 | 构造 “闲聊（6 轮）→ 硬约束工具/代码（2 轮）→ 切回短句闲聊（4 轮）”穿插压测集；双向验真：（1）工具轮 JSON/Schema 零破损且无口癖污染；（2）回归闲聊首轮起句长与列表率瞬时回落至闲聊基线，无工作腔残留（当前缺公开基准，须团队自建回归集）。 | https://arxiv.org/abs/2605.24279  https://arxiv.org/abs/2610.09772  https://aclanthology.org/2026.emnlp-main.34.pdf |
| C2d. 双盲混合人工图灵验收协议 | “跑 3–5 分钟快速试聊或只看单轮点赞即可签发上线；人类肉眼判别比统计检测更准” | Jones & Bergen (PNAS 2026)（三方双盲图灵测试）：无设定 GPT-4o 仅 21% 通过率；加口语人设的 GPT-4.5 在 5 分钟达 73%，拉长至 15 分钟回落至 59.3%（-13.7 pp）28。Hager et al. (LUHME 2026) Inverse Turing Bench（557 对多轮对话）：GPTZero（89.41%）、Claude Opus 4.6（77.92%）与 GPT-5.5（75.94%）辨伪率均远超实时人类（54.58%），但语义裁判易被表面人设迷惑92。 | 终审采用三方双盲 15 分钟（≥15 轮）分屏混测协议：彻底去标签、施加原主 P90 字符上限与字数正比打字延迟、优先招募熟悉原主语境的评审员；联立三层门禁（人类双盲误判为真人率 + Biber-MMD/统计困惑度分布逼近 + 穿帮线索归类回流纠偏词库）。 | https://arxiv.org/abs/2503.23674  https://pdfs.semanticscholar.org/cc0f/b9afc9cd3f7db257f4d8d1a82c11a758b2fd.pdf  https://aclanthology.org/2026.luhme-1.25.pdf |

---

> 完整去重参考文献与可访问链接清单已统一归档至 [`research/REFERENCES.md`](../REFERENCES.md)。
