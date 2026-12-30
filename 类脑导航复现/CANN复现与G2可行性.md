# CANN 复现（吴思组）与 G2 可行性评估

> 复现北京大学吴思老师课题组连续吸引子神经网络（CANN）路径积分工作，并评估能否用在 G2 机器人上。代码 `cann_path_integration.py`（numpy + PIL），在课程云端主机 `/root/hello-robot/brain_nav/` 跑通，四张图都是实跑生成。

**教学复核**　原版两组 CANN 估计共用活动状态，校正后的状态会流入下一帧的所谓开环分支。误差把更新后的估计与更新前的真值相比，回家控制则用模拟真值位置计算速度。下面的图和数字用于追溯原演示。涉及校正效应或 G2 接入时，使用[新版同帧配对练习](G2类脑控制教程.md#ch2)。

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
- 回家任务：从终点用模拟真值位置做比例控制。原日志记录轨迹含 529 个位置点。

![轨迹对比](figures_cann/traj_compare.png)

*图 1：蓝=真值、灰=裸里程计、橙=band 层级 CANN、绿=CANN+路标校正，红圈是路标。*

![误差曲线](figures_cann/error_curve.png)

*图 2：误差随时间。灰色裸里程计在这组闭合轨迹上偏差正好抵消所以很低；橙色 CANN 慢漂并在跨环边界处跳变，绿色校正把它压回低位——表中 2.42 和 1.57 来自原版两条输出，组间比较受状态混用和时间对齐影响。*

![bump 快照](figures_cann/bump_snapshots.png)

*图 3：band 环外积成二维网格片的 bump 快照（t=24/48/72/96s），bump 随速度平滑平移，这就是吸引子轨迹的样子。*

![回家轨迹](figures_cann/homing.png)

*图 4：回家任务轨迹（红）。*

## G2 接入评估

第 8 章的里程计与路标校正适合作为对照入口。以轮速或里程计增量做预测，雷达配准或已标定视觉路标做观测更新。同一时间对齐后单独报告开环与两种校正基线。二维位姿还需要航向标定、周期处理、置信度、观测过期处理及定位输出一致性检查。导航规划由既有 Nav2 处理。

原版只有合成迷宫的运行记录。G2 接入需要在课程 Isaac 场景对不同轨迹和传感缺失条件做验证。新版练习可在本地比较环形编码与普通里程计共享相同线索时的误差。 [G2 类脑控制教程第 2 章](G2类脑控制教程.md#ch2)

## 参考

- Chu, Wu, Burgess, Ji & Wu, Unfolding the Black Box of RNNs for Path Integration, NeurIPS 2025
- He et al., CANNs: A Toolkit for Research on CANNs, arXiv:2606.27783（`pip install canns`）
- Peng, Dong & Wu, Vector Quantization in the Brain: Grid-like Codes in World Models, NeurIPS 2025 Spotlight（GCQ）
- Wu, Amari & Wong 系 WAW 连续吸引子模型（Wu et al., 2008; Fung et al., 2010）
- 第三方机器人落地线索：RatSLAM（Milford）、基于循环群的 CANN 向量导航（沈阳自动化所等）
