# 类脑导航复现：位置细胞 + 后继表征 + 多巴胺式 RPE 门控

> 最终加分项（选 1）：一个类脑导航算法的复现。在课程平台（云端 GPUFree 主机，`/root/hello-robot/brain_nav/`）上运行通过。代码只有一个文件 `cognitive_map_nav.py`（numpy + PIL，无深度学习依赖），四张图都是这次实跑生成的。

## 这个算法"类脑"在哪

不是蹭概念，是对着脑科学文献做的三样机制：

1. **位置细胞（place cells）做状态特征**。每个自由格点一个高斯感受野，智能体在某个位置时，附近的位置细胞按距离激活，组成一个软编码的群体向量 φ(s)。这就是海马位置细胞"我在这里"的表示方式——不是存坐标，而是一群细胞的调谐曲线。
2. **后继表征（Successor Representation, SR）学"未来会到哪儿"**。价值写成 V(s)=w·φ(s)，w 用 TD 更新：RPE（奖励预测误差）δ = R + γV(s′) − V(s)，配资格迹（eligibility trace）做信用分配。这正是 Stachenfeld、Botvinick、Gershman 2017 年《The hippocampus as a predictive map》的核心观点——位置细胞编码的不是"我在哪"，而是"从这里出发未来会到哪"。
3. **多巴胺式 RPE 门控探索**。ε-贪心里的 ε 不固定，由最近 50 步 |δ| 的均值调制："惊喜"大就多探索、学得快就稳一点。这是多巴胺作为神经调质的直觉用法——调质不直接给动作，而是改变学习和探索的"增益"。

环境是 20×20 迷宫（三堵带缺口的墙），起点 (1,1)、终点 (18,18)，只有到终点给 +1、每步 −0.005。先用 220 个回合探索学习，再贪心走一遍验收。

## 实跑结果

在课程云端主机 `python3 cognitive_map_nav.py` 运行通过：**220 回合后贪心轨迹 35 步从起点走到终点，success=True**，末期 |RPE| 均值降到 0.044。

![迷宫](figures/maze.png)

*图 1：迷宫。黑色是墙，绿色起点，红色终点。*

![价值热图](figures/value_heatmap.png)

*图 2：学到的 SR 价值热图。价值从终点（红）沿可达路径往回扩散（蓝），墙体处价值天然断开——这正是"预测地图"的样子：离终点"未来上近"的地方亮，被墙隔开的"未来上远"的地方暗，和物理距离并不等同。*

![策略与轨迹](figures/policy_traj.png)

*图 3：蓝色箭头是每个格子的贪心方向，红线是学习完成后从起点到终点的 35 步轨迹——从缺口绕过去，没有一步穿墙。*

![奖励曲线](figures/reward_curve.png)

*图 4：回合回报（10 回合平滑）。前期乱走回报低，随着 SR 价值铺开，回报抬升并稳定，多巴胺式探索率也随之收敛。*

## 跑法

```bash
# 本地或课程云端主机均可，仅依赖 numpy + PIL
python3 cognitive_map_nav.py
# 输出 figures/ 下四张图
```

在课程平台的运行记录：脚本拷到 `/root/hello-robot/brain_nav/`，云端 `python3` 直接跑通（输出：`episodes=220, 贪心轨迹 35 步, success=True, |RPE|=0.0440`）。

## 和教程、和 JEPA 的关系

第 10 章 Nav2 是在已建好的占据栅格上用 A* 搜路，地图是先验给的；这个类脑算法里"地图"是自己走出来的——SR 价值场就是一张学出来的认知地图。两者的差别正是"给图导航"和"建图导航"的差别。而 JEPA 那条线（见《JEPA类脑实现调研》）里，Content-Geometry Tradeoff（arXiv:2611.35007）证明只用第一人称视频做下一潜状态预测，潜空间就能还原地图布局——和我们这个小实验是同一个思想：预测式的表征，天然会长出地图的样子。区别只是尺度：我们是 20×20 格子里几百个"位置细胞"，JEPA 是 ViT 嵌入和百万小时视频。

## 局限（写清楚免得误导）

- 这里的状态完全可观测、格子离散，没有解决部分可观测（POMDP）和感知噪声，真实机器人上位置细胞要换成可学习的编码器；
- 网格细胞的路径积分在这个版本里只用在了"资格迹"的信用分配直觉上，没有显式实现六边形相位编码——那是下一步想加的；
- 多巴胺门控探索是个简化：真实神经调质同时调制可塑性、注意和唤醒，这里只调了 ε。

## 参考

- Stachenfeld, Botvinick & Gershman, The hippocampus as a predictive map, Nature Neuroscience, 2017
- Battaglia 等关于海马预测性表征的综述（Learning Structures: Predictive Representations, Replay, and Generalization）
- Cueva & Wei, NeurIPS 2018（RNN 做 SLAM 涌现网格样表征）
- hello-robot 第十章：移动底盘规划基础与 Nav2 框架
