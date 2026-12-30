# 附录：JEPA 相关的类脑实现调研

> 学习总结（选 3）：网上搜了一圈 JEPA 这条线的工作，写成一篇笔记。所有 arXiv 编号都核对过出处；2026 年的论文多数是预印本，企业自报的数字单独标注，别当定论。

## 一、JEPA 是什么：在表征空间预测，不在像素空间预测

JEPA（Joint-Embedding Predictive Architecture，联合嵌入预测架构）来自 Yann LeCun 2022 年的立场论文《A Path Towards Autonomous Machine Intelligence》（OpenReview，BZ5a1r-kVsf）。核心主张一句话：同一观测可能对应很多未来，逐像素预测会让模型被树叶晃动、光照这类"不可预测的细节"拖垮，所以把上下文和目标都编码成嵌入，在**表征空间**里预测目标的嵌入，损失也算在嵌入空间。

它有几点和"脑"的说法能对上：

- LeCun 自己提 **H-JEPA（分层 JEPA）**：不同层级在不同时间尺度上预测，高层的表示更慢、更抽象，有点像皮层的时间尺度层级；
- 用**内在代价（intrinsic cost）**代替外部奖励驱动行为，"reward is not enough"——世界模型主要靠观察式自监督学，不是靠稀疏奖励试错；
- 有明确的防坍缩设计：早期靠 EMA 目标编码器 + stop-gradient，后来有 VICReg/SIGReg 这类方差正则（见下）。

和两条近邻路线的关系也顺一下：**生成式世界模型**（Genie、Sora 类）把未来渲染出来，好看但规划时每一步都要解码，贵；**Dreamer/RSSM** 也在隐空间做动力学，但训练目标里带重建项，隐空间是"通往重建与奖励的瓶颈"，JEPA 则把隐空间预测本身当目标，不重建观测。2018 年的 World Models（Ha & Schmidhuber, arXiv:1803.10122）算是"压缩表征 + 潜动态 + 模型内训练"这条叙事的前史。

## 二、主线工作（按时间）

- **I-JEPA**（arXiv:2301.08243，CVPR 2023）：图像版首个实现。从一张图的上下文块预测同图多个目标块的表征，掩码要大（目标块 15–20%）、上下文要有信息量（85–100%）。ViT-H/14 用 16×A100 不到 72 小时，低样本分类表现很强，不依赖手工数据增强。
- **V-JEPA**（arXiv:2404.08471）：视频版。关键改动是时空管状掩码——同一位置从第一帧遮到最后一帧，防止"下一帧抄答案"，平均遮蔽约 90%。冻结主干在 Something-Something v2 上 72.2%，比当时最好的图像模型高二十多个点。论文很克制：只证明"特征预测能学到好表征"，不宣称通用世界模型。
- **V-JEPA 2**（arXiv:2506.09985，2025）：两阶段。第一阶段用 100 万小时互联网视频做动作无关的掩码去噪特征预测，SSv2 77.3 top-1；第二阶段 **V-JEPA 2-AC** 冻结编码器，只用不到 62 小时无标注 Droid 机器人轨迹训一个约 3 亿参数的动作条件预测器，在 latent 空间用 CEM/MPC 朝目标图像规划，**零样本**在两个实验室的 Franka 上完成抓放——没采过这两个环境的数据、没有任务专门训练、没有奖励。
- **V-JEPA 2.1**（arXiv:2603.14482，2026）：密集预测损失（可见 token 也参与损失）+ 多模态 tokenizer；真机抓取成功率比 V-JEPA 2-AC 高约 20 个百分点，Tartan Drive 导航 ATE 5.687。
- **LeJEPA**（arXiv:2511.08544）：证明各向同性高斯是 JEPA 嵌入的最优分布，提出 **SIGReg**，不再需要 stop-gradient/EMA/teacher-student，单超参、约 50 行代码。这是目前最干净的防坍缩方案。
- **LeWorldModel**（arXiv:2603.19312）：首个从原始像素端到端稳定训练的动作条件 JEPA，只有两个损失（下一嵌入预测 MSE + SIGReg），约 1500 万参数、单卡几小时；规划比基础模型式世界模型快最多 48 倍，CEM 规划不到 1 秒。

## 三、机器人与导航方向

- **JEPA-WMs**（arXiv:2512.24497，2025）：系统比较动作条件 JEPA 世界模型的架构、目标、规划算法，在导航和操作任务上超过 DINO-WM 与 V-JEPA-2-AC，代码和预训练模型都开源。
- **H-JEPA（2026 版，arXiv:2610.06805）**：分层动作条件 JEPA，高层预测成为低层的子目标，自顶向下规划。Visual AntMaze 上三层结构把成功率从 18% 拉到 73%，而且规划算力更少；作者观察到高层自动保留慢变的位置、舍弃快变的肢体摆动，类比皮层时间尺度层级。
- **RoboJEPA**（arXiv:2610.10515）：12 种机器人本体、23 个操作数据集、约 1.5 万小时机器人视频，预测器扩到 8B（目前最大的 JEPA 预测器）；潜空间"想象误差"随算力呈二阶幂律，可以外推预测质量。真机 Franka 单目标图零样本：Grasp 67%、Lift 50%、Pick-n-Place 27%。
- **TD-JEPA**（arXiv:2607.25337）：指出 JEPA 潜空间的欧氏距离和"离目标还差几步"相关性不强，从无奖励轨迹里学有向时间代价，Two-Room 成功率 100%。
- **The Content-Geometry Tradeoff**（arXiv:2611.35007）：这篇对我触动最大。它提出 SVReg 正则，让 JEPA 潜空间的距离平滑对应"离目标的进度"；**只用第一人称迷宫和城市行走数据训练后，JEPA 潜空间的主成分迹线直接还原了地图布局**——这几乎就是"JEPA 学到了一张认知地图"的直接证据。但它也点出代价：几何好了，慢变的内容（比如被抓物体的姿态）可能被丢掉，所以又加了 Slow SVReg 找平衡。
- **Tunnel Room**（arXiv:2612.42557）：控制实验显示 LeWM 能线性恢复隧道位置（R²=0.934），但恢复不了"由颜色/形状决定的去向"（R²=0.224）——JEPA 可能丢掉"视觉上小但对决策关键"的线索。这条是反方证据，值得记着。

## 四、和"类脑"的关系：哪些是真的，哪些是包装

思想源头得从 2017 年说起。2017 年 Stachenfeld、Botvinick、Gershman 的《The hippocampus as a predictive map》（Nature Neuroscience）提出位置细胞本质是**预测表征**（后继表征）：每个位置细胞的放电编码的是"从这里出发未来会到哪儿"，而不是"我在哪儿"。这和 JEPA"预测表征而非精确重建"的哲学是同一根线——只是 JEPA 用的是 ViT 嵌入和掩码去噪，海马用的是位置细胞场和突触可塑性。Cueva & Wei（NeurIPS 2018）更早用 RNN 做 SLAM 并涌现出类似位置细胞的调谐曲线，算是这条线的前史。

严格说，"用 JEPA 训出位置细胞/网格细胞"的同行评议论文目前极少；比较实的证据是上面 Content-Geometry 那篇的"潜空间还原地图布局"。企业侧有一个 **Cog-WM 1.0**（2026，自称全球首个类脑认知世界模型，Cog-WM Nav arXiv:2609.14561 / Manip arXiv:2608.30378），明确打"类脑 JEPA 隐空间预测"牌，但数字是企业自报、论文未经同行评议，看看就好，别引用当结论。另外 HippoMapping（arXiv:2612.41645）是免训练的网格细胞+位置细胞拓扑认知地图，和 JEPA 无关，可作类脑导航的对照组。

## 五、对到我们这两章

第 15、16 章给的正好是 JEPA 图景的两半：第 15 章用 Value/Advantage 给每一帧补"好坏信号"（结果驱动的经验学习，类似 RL 这一路），第 16 章的 Motus 用视频+动作联合流匹配学"行动的后果"（生成式世界模型这一路）。JEPA 是第三条路：不渲染视频，在表征空间预测，直接拿潜空间做规划。V-JEPA 2-AC 证明了"百万小时视频自监督 + 少量机器人轨迹"也能零样本抓放；JEPA-WMs、RoboJEPA 把这条路系统化和尺度化。三句话总结我的理解：

1. **生成式世界模型**（Motus 这一侧）赢在可解释、能看视频排错，代价是规划贵；
2. **JEPA 式潜在世界模型**赢在规划便宜、能消化海量无标注视频，代价是看不见"想象画面"，排错要靠潜空间诊断（Tunnel Room 的教训）；
3. 两条路线正在合流：VLA-JEPA（arXiv:2602.10098）拿 V-JEPA2 编码器给 VLA 做潜世界模型预训练，V-JEPA Policy（arXiv:2609.37250）在 JEPA 编码器上接流匹配动作专家——这就是我们教程里"VLA 主干 + 动作专家"的 JEPA 版本。

## 六、参考

- LeCun, A Path Towards Autonomous Machine Intelligence, OpenReview 2022（BZ5a1r-kVsf）
- Assran et al., I-JEPA, arXiv:2301.08243
- Bardes et al., V-JEPA, arXiv:2404.08471
- Assran et al., V-JEPA 2, arXiv:2506.09985
- Mur-Labadia et al., V-JEPA 2.1, arXiv:2603.14482
- Balestriero & LeCun, LeJEPA, arXiv:2511.08544
- Maes et al., LeWorldModel, arXiv:2603.19312
- Terver et al., JEPA-WMs, arXiv:2512.24497
- Zhang et al., H-JEPA, arXiv:2610.06805
- Zholus et al., RoboJEPA, arXiv:2610.10515
- Ren et al., The Content-Geometry Tradeoff in World Models, arXiv:2611.35007
- Stachenfeld, Botvinick & Gershman, The hippocampus as a predictive map, Nature Neuroscience, 2017
- Cueva & Wei, Emergence of grid-like representations by training recurrent neural networks to perform spatial localization, NeurIPS 2018
