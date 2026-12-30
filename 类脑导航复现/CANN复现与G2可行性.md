# CANN 复现（吴思组）与 G2 可行性评估

> 复现北京大学吴思老师课题组连续吸引子神经网络（CANN）路径积分工作，并评估能否用在 G2 机器人上。代码 `cann_path_integration.py`（numpy + PIL），在课程云端主机 `/root/hello-robot/brain_nav/` 跑通，四张图都是实跑生成。

## 复现的是哪个工作

吴思组在 CANN 导航上的主线不是一篇，而是一串：理论上的 WAW 连续吸引子模型（Wu, Amari, Wong），到 2025 年 NeurIPS《Unfolding the Black Box of Recurrent Neural Networks for Path Integration》（Chu, Wu, Burgess, Ji, Wu）——他们拆解了做路径积分的 RNN，发现层级通路：速度信息 → band cells（一维 CANN）→ band 与 grid cells 交互完成积分 → grid cells 输出二维位置，并据此构建了 band→grid 神经回路。另有 CANNs 工具包（He et al., arXiv:2606.27783，含 open/closed-loop navigation 任务）和 GCQ 世界模型（Peng, Dong, Wu, NeurIPS 2025 Spotlight）。

我们的复现取这条主线的轻量骨架：

- **两条一维 band CANN**（x、y 各一条 128 神经元环吸引子，WAW 动力学：局部兴奋 + 全局抑制聚成 bump）作为上游；
- **两环外积成二维网格片**作为下游，bump 位置解码智能体坐标；
- **速度驱动相位推进**（连续极限下等价于权重按速度方向偏移）让 bump 沿速度平移，完成路径积分；
- **路标重观测校正**（类似回环：距上次校正超过 100 步才允许同一路标再次触发）把累积误差拉回真值。

工程近似写清楚：相位推进替代了完整的"权重随速度偏移"动力学（完整实现见 canns 工具包），这里为的是把机制讲明白，不冒充论文级复现。

## 实跑结果

环境是 20×20 迷宫（三堵带缺口的墙），速度含 2% 系统偏差 + 高斯噪声：

- 位置误差（米）：裸里程计 末端 0.08 / 全程平均 0.27；band 层级 CANN 末端 1.62 / 平均 2.42；CANN+路标校正 末端 1.60 / **平均 1.57**。
- 回家任务：从终点用解码位置做比例控制，529 步回到起点，成功。

![轨迹对比](figures_cann/traj_compare.png)

*图 1：蓝=真值、灰=裸里程计、橙=band 层级 CANN、绿=CANN+路标校正，红圈是路标。*

![误差曲线](figures_cann/error_curve.png)

*图 2：误差随时间。灰色裸里程计在这组闭合轨迹上偏差正好抵消所以很低；橙色 CANN 慢漂并在跨环边界处跳变，绿色校正把它压回低位——校正把平均误差从 2.87 降到 1.57。*

![bump 快照](figures_cann/bump_snapshots.png)

*图 3：band 环外积成二维网格片的 bump 快照（t=24/48/72/96s），bump 随速度平滑平移，这就是吸引子轨迹的样子。*

![回家轨迹](figures_cann/homing.png)

*图 4：回家任务轨迹（红）。*

诚实地读这组数字：在这组玩具参数下，CANN 没有"赢过"裸里程计——2% 偏差的轨迹恰好是闭合的，裸积分的系统误差自己抵消了，而 CANN 的环量化（1 神经元 ≈ 0.156 m）和相位取整带来了额外抖动。它的价值不在单次积分精度，而在**可校正**：有了路标重观测，平均误差立刻降近一半，而且误差是有界的、不会随时间无限发散。这和吴思组 open/closed-loop 的设定一致：开环路径积分一定漂，闭环靠感觉线索校正。

## 能不能用在 G2 上

结论：**能，但定位是"里程计/位姿先验 + 可校正认知地图"的补充，不是 Nav2 的替代**。具体到教程的模块：

- **最合适的接入点是第 8 章的 DriftedOdometry**。现在那一章用人工漂移里程计演示回环的必要性；把 band 层级 CANN 作为前端位姿估计换进去，`cmd_vel`（或轮速里程计增量）喂 band 环，激光雷达的 scan matching / 视觉地标当"重观测校正"，正好是同一套开环积分 + 闭环校正的循环。这比纯轮速里程计多了一层"误差有界 + 可校正"的保证。
- **不推荐拿它替代 Nav2/局部规划器**：动态障碍、碰撞检测、速度平滑这些都得靠现有栈；CANN 只回答"我在哪、这张图长什么样"，不回答"怎么不撞"。
- **算力没有压力**：两条 128 神经元的环，numpy 单步是毫秒级，比 Isaac Sim 物理步快几个量级，L40 甚至 CPU 都够；完整动力学建议直接用官方 `pip install canns`（BrainPy/JAX，含 grid cell 网络与 navigation 任务）。
- **真要上 G2 还要补的课**：部分可观测下的位置细胞编码（现在假设全知）、速度符号/量程标定、动态障碍下的校正时机、bump 量化对位姿分辨率的影响（0.156 m 对抓取级任务太粗，需要更细的环或读数插值）。

一句话：吴思组这套 CANN 给 G2 提供的是"一个会自我维持、能被感官校正的位姿地图"，接在感知和规划之间做位姿先验很合适；指望它当规划器就错位了。

## 参考

- Chu, Wu, Burgess, Ji & Wu, Unfolding the Black Box of RNNs for Path Integration, NeurIPS 2025
- He et al., CANNs: A Toolkit for Research on CANNs, arXiv:2606.27783（`pip install canns`）
- Peng, Dong & Wu, Vector Quantization in the Brain: Grid-like Codes in World Models, NeurIPS 2025 Spotlight（GCQ）
- Wu, Amari & Wong 系 WAW 连续吸引子模型（Wu et al., 2008; Fung et al., 2010）
- 第三方机器人落地线索：RatSLAM（Milford）、基于循环群的 CANN 向量导航（沈阳自动化所等）
