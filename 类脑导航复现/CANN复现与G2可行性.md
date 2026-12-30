# 连续吸引子实习课 · 从熄灯后的记忆到 G2 抓取

[第 6 关 Notebook](../hello-robot-onramp/hello-robot-onramp.ipynb) · [六章教程](G2类脑控制教程.md#ch2) · [本课源码](cann_lab.py) · [原版迷宫记录](#archive)

**全局位置**　G2 要抓一根细长物块。腕部经过相机前方，目标短暂消失。从上一帧点云到下一次有效观测之间，系统能保留什么？哪些信息仍需要看一眼才能知道？这也是工作记忆实验中「呈现线索 → 延迟 → 报告」的机器人版本。

**先备知识**　会看调谐曲线就能开始。横轴是神经元偏好的角度，纵轴是响应。把偏好 −180° 和 180° 的两端接起来，就得到一圈单元。把每一时刻的曲线排成热图，峰的位置、强度和漂移便可以分别读出。

**核心思想**　把感觉输入撤掉，再短暂改变活动的形状或位置。看哪些变化会自行恢复，哪些会留下来。随后检验同一个机制在目标运动、遮挡和重现时的代价。

**环境与开跑检查**　在学习仓库根目录运行 `./letsgolearn.sh`。选择 **Python (Hello G2)**，运行第一格后跳到第 6 关。下面用 NumPy 实现递归动力学，Matplotlib 绘图，本地 CPU 即可。命令行版在根目录运行以下三条练习，终端会打印各自的图表目录和指标。

```bash
./setup.sh
source "类脑导航复现/.venv/bin/activate"
python "类脑导航复现/g2_brain_lab.py" memory
python "类脑导航复现/g2_brain_lab.py" tracking
python "类脑导航复现/g2_brain_lab.py" grasp
```

<a id="sources"></a>

## 从吴思团队培训班的哪份代码读起

北京大学神经信息处理课题组的首届课程介绍列出吴思教授和课题组成员共同授课。公开资料中可以直接定位到课堂 Notebook 和作业。表中的函数名可在原文件中搜索。[首届课程说明与日程](https://github.com/brainpy/1st-neural-modeling-and-programming-course) · [第二届课程说明](https://github.com/brainpy/2nd-neural-modeling-and-programming-course)

| 我想看什么 | 原课入口 | 对照本课 |
|---|---|---|
| 连接怎样生成，撤刺激后如何模拟 | [首届 Day 5-2 · 课堂 Notebook](https://github.com/brainpy/1st-neural-modeling-and-programming-course/blob/a2386a90a50cbe1fa8c6327232cd4c1a2456b583/class%20PPT/Day%205-2%20Continuous_Attractor_Neural_Network.ipynb) 里的 `CANN1D`、`Persistent_Activity` | 第 1 节，从同一状态切断一支的反馈 |
| 移动刺激怎样带动活动峰 | [第二届 W3_3 · 吸引子网络](https://github.com/brainpy/2nd-neural-modeling-and-programming-course/blob/d6979c4b9187462a55568a17dfa0b18fbef77d8d/课件/W3_3%20Attractor_Network.ipynb) 的后半段 | 第 2 节，在匀速段之后加一个反向时刻 |
| 神经元适应如何产生行波和预期性追踪 | [第二届 W3_4 · CANN 与适应](https://github.com/brainpy/2nd-neural-modeling-and-programming-course/blob/d6979c4b9187462a55568a17dfa0b18fbef77d8d/课件/W3_4%20CANN_Adaptation.ipynb)，也可回到首届的 `CANN1D_SFA` | 第 2 节，改动适应强度，检查前瞻与过冲 |
| 短时突触可塑性会怎样改变波的运动 | [首届配套作业](https://github.com/brainpy/1st-neural-modeling-and-programming-course/blob/a2386a90a50cbe1fa8c6327232cd4c1a2456b583/exercises/Day%205-2%20CANN-homework.ipynb) | 延伸阅读。突触效能变化和单元自身适应是两类实现 |
| 想继续学习 BrainPy 与 CANNs 的系统课程 | [第五届课程介绍](https://meetings.cns.org.cn/2026NCMP/) · [课程安排](https://meetings.cns.org.cn/2026NCMP/program.html) | 查模型编程、吸引子结构分析和空间认知专题 |

原始课件使用 BrainPy。课堂函数的符号和默认值可与 [BrainPy 一维示例](https://brainpy.readthedocs.io/projects/examples/attractors/Wu_2008_CANN.html) 对读。本课在新的输入序列上独立实现方程，下文的三幅图均来自本仓库脚本。原课代码未在本环境执行。

## 1　灯灭以后，神经活动会留在哪里？

给一个延迟报告任务。线索只在 2τ 到 12τ 之间可见，位置是 45°。等到 22τ 才要求报告方向。τ 是突触时间常数，本课的时间轴为相对单位。

### 先从三项输入读懂更新

设第 $i$ 个单元偏好的方向为 $\theta_i$。把角差折回 $[-\pi,\pi)$，记作 $d_{ij}$。偏好角度接近的两个单元有更强的兴奋性连接。

$$
J_{ij}=\frac{J_0}{\sqrt{2\pi}\,a}
\exp\left(-\frac{d_{ij}^2}{2a^2}\right),\qquad
r_i=\frac{u_i^2}{1+k\sum_j u_j^2}.
$$

$u_i$ 表示单元收到的突触输入，$r_i$ 是发放率。分母共享全体单元的活动，实现除性抑制。若把线索放在 179°，−179° 的邻居只隔 2°。用普通直线距离连接两端会让本来相邻的单元互相看不到。

$$
\tau \frac{du_i}{dt}=-u_i+\sum_j J_{ij}r_j+I_i(t).
$$

从左往右读等号右侧。**泄漏**让活动衰减。**邻居反馈**能补偿这部分损失。**感觉线索**在刺激可见时提供额外输入。撤去刺激只把最后一项置零，切断反馈则另把中间项置零。[Wu、Hamaguchi 与 Amari，2008](https://pubmed.ncbi.nlm.nih.gov/18085986/) · [Wu 等，2016](https://doi.org/10.12688/f1000research.7387.1)

```python
# 在 Onramp 的课首初始化之后运行。
import numpy as np
import cann_lab as cann

u = np.zeros(cann.N)
J = cann.recurrent_weights(strength=1.0)
I = cann.drive(np.deg2rad(45))
for _ in range(200):
    r = u**2 / (1 + 0.1 * np.sum(u**2))
    u = u + cann.DT * (-u + J @ r + I)
print("线索结束时的峰高", round(u.max(), 2))
```

这 200 步对应 10τ 的线索期，预计峰高约 15.64。模型由上一帧的整组 $u$ 更新。读峰位时计算 $\arg\sum_j r_j e^{i\theta_j}$，读出值只用于观察。先问自己，切断反馈以后，如果所有单元都等比例衰减，角度读出会改变吗？

![同一组神经活动撤去刺激后分成两条轨迹，切断递归才使峰高持续衰减](figures_g2/memory/figure.png)

**图 1　相同初态，两个延迟期。** A、B 的纵轴是偏好角度，颜色是突触输入的大小，两幅图共用色标。C 的两条线在 12τ 以前重合。再过 10τ，完整组峰高约为撤刺激时的 **35.97%**，切断组只剩 **0.0035%**。切断组每步都乘 0.95，所以可以手算 $0.95^{200}$ 来复核。仅凭一个仍指向 45° 的圆均值，很容易把接近零的残余活动误判为记忆。[图 1 数值](figures_g2/memory/metrics.json)

### 怎样看出“连续”？

取延迟末的同一份活动，分别把峰高压低一半，或把整圈活动平移 64 个单元。固定连接、撤去所有感觉输入，再等 10τ。第 6 关可以直接运行这组扰动。

| 起始扰动 | 再等 10τ 后的峰高，相对原峰 | 相对原来的方向 |
|---|---:|---:|
| 峰高减半 | 约 100% | 约 0° |
| 平移 64 个单元 | 约 100% | 约 45° |

网络恢复了峰的高度，却保留了沿环的位移。这正是读连续吸引子理论时要分清的两个方向。垂直于稳定状态集合的部分扰动会衰减，沿集合的位移可被保留。把 45° 改成 13.7° 或 179° 再试。有限个单元、有限时长的演示提供数值检查，严格连续性和长期抗噪性需另行分析。[Fung、Wong 与 Wu，2010](https://pubmed.ncbi.nlm.nih.gov/19922292/)

## 2　能跟上匀速目标，也能跟上急转弯吗？

看到运动刺激时，刚刚强烈活动过的单元会逐渐积累一种负反馈。这个慢变量记作 $v_i$。在上节的 $u$ 方程右边减去 $v_i$，同时更新

$$
\tau_v \frac{dv_i}{dt} = m u_i - v_i,\qquad \tau_v=10\tau.
$$

这类放电频率适应（SFA）会使移动峰后沿的单元受到更强抑制。目标在匀速前进时，这有机会减小跟踪滞后。突然反向时，抑制分布还携带着之前的运动历史。把两段时间混在一起算一个均值，会掩盖这种差异。[Mi、Fung、Wong 与 Wu，2014](https://papers.neurips.cc/paper_files/paper/2014/hash/57c76ace5d28ad312d72e9d5923fb097-Abstract.html)

![匀速与突然反向的目标跟踪，有放电适应时反向后的瞬时误差更大](figures_g2/tracking/figure.png)

**图 2　先看误差符号，再看误差大小。** 目标先沿角度增大方向移动，到 60τ 突然掉头。图 B 是解码角度减目标角度，运动方向改变时，“正误差”含义也随之改变。两组用相同轨迹、时间步和网络参数，只改变 $m$。表中统计平均绝对误差。[图 2 数值](figures_g2/tracking/metrics.json)

| 计分窗 | 无适应，m = 0 | 有适应，m = 0.16 |
|---|---:|---:|
| 匀速，40τ ≤ t < 60τ | 2.24° | 0.33° |
| 反向初期，60τ ≤ t < 65τ | 1.62° | 3.05° |

**试一试**　在 `6.3` 里先设 `M = 0` 验证两组重合，再试 `M = 0.45`。如果匀速段已经超前，继续增强适应会怎样？看反向后的峰值误差，再决定是否值得在机械臂跟踪里采用。

## 3　G2 抓取，记住的角度还可靠吗？

把桌上的细长物体看作一条无向轴。沿长轴指向 35° 和 215° 描述相同几何。若直接求两个方向的圆均值，两个向量会相消。先把物体轴角 $\alpha$ 乘 2，沿环存储 $2\alpha$，读出后再除 2，便保留了 180° 周期。底盘朝向有前后之分，应保留 360° 周期。

![平面合成点云中目标从 35 度转向 65 度，遮挡期间网络读出保持旧方向](figures_g2/grasp/figure.png)

**图 3　一个可以推翻错误直觉的例子。** 合成点云初始主轴为 35°。10τ 后手臂挡住相机，15τ 时物体被转动 30°，20τ 后才能重新看见它。黑色虚线为评分用真值。遮挡结束前，环网络和保留最后一次测量的基线都错了 30°。恢复观测 10τ 后，环的误差约 0.014°。在这个无噪声例子里，直接读新测量恢复得更快。[图 3 数值](figures_g2/grasp/metrics.json)

**反事实练习**　把 `HIDDEN_TURN_DEG` 改成 0 和 30，各跑一次。两次在遮挡期内的神经活动应该一样，评分时的误差却不同。若网络在没有新线索时就随物体转向，先查真值有没有流入模型。

### 对照 Hello-Robot 第 9 章的真实接口

| 环节 | 上游实现 | 可以插入的检查 |
|---|---|---|
| 提取物体方向 | [`estimate_pose`](https://github.com/datawhalechina/hello-robot/blob/119f6537e9ecdeff549729d6b43f39d15a9a9e1b/code/code_chapter9/pointcloud.py#L103-L130) 对平面点云做主成分分析，用特征值比大于 1.35 标记 `yaw_observable` | 同一物体、同一参考系、观测足够新且主轴可辨时，才注入轴向证据。近似圆形的点云会让轴向不稳定 |
| 生成候选 | [`geometric_grasps`](https://github.com/datawhalechina/hello-robot/blob/119f6537e9ecdeff549729d6b43f39d15a9a9e1b/code/code_chapter9/grasp_planner.py#L73-L100) 围绕主轴每 30° 取一组偏航角，沿候选方向估计宽度 | 先离线用记忆给候选排序，与最后有效帧和双角低通滤波比较。主轴只约束部分方向，夹爪开口、可达性和碰撞仍要逐个检查 |
| 执行前确认 | [第 9 章操作控制](https://github.com/datawhalechina/hello-robot/blob/119f6537e9ecdeff549729d6b43f39d15a9a9e1b/code/code_chapter9/controller.py) | 遮挡期间暂缓执行。重新看到物体后检查身份、位置和轴向，变化过大时重新规划 |

本例只实现二维合成点云的轴向估计和保持。图中暂停与重规划是教学决策提示。G2 场景要另测移动物体、传感噪声、遮挡时间、重抓次数和真实入盒率。

## 原课与教学实现怎么对照

| 条目 | 首届课件 | 本课复跑条件 |
|---|---|---|
| 单元与连接 | 一维环，512 单元，连接宽度 a = 0.5，线索幅度 10 | 512 个不同角度，去掉重复端点。显式欧拉步长 0.05τ，SFA 更新后将负输入截至零 |
| 持续活动 | `Persistent_Activity`，J₀ = 1，k = 0.1，2/10/10 时段，全程加标准差 0.1 的噪声 | 保留三个时段，去掉背景噪声以便手算泄漏，改为 45°，增加切断反馈和峰位扰动 |
| 移动目标 | `smooth_tracking`，J₀ = 4，k = 8.1。`anticipative_tracking` 另设适应和速度 | 两组均取 J₀ = 4、k = 8.1，比较 m = 0 和 0.16，速度大小为 0.04 rad/τ，60τ 反向 |
| 遮挡抓取 | 由本课另设的迁移练习 | 沿用持续活动组的参数。225 个无噪声平面点，长 90 mm、宽 30 mm，主轴编码采用双角 |

第 6 关 H3 在 10τ 延迟末核对峰高与方向。完整组保留超过 20%、切断组低于 0.1%、完整组方向偏差小于 1° 是本课设定的数值检查线。它们只适用于本练习的归一化方式和时间窗。比较路标校正可以继续做[第 2 章的匹配输入对照](G2类脑控制教程.md#ch2)。二维路径积分的 band 与 grid 交互另见[论文](https://proceedings.neurips.cc/paper_files/paper/2025/hash/938fc9c39a6fc95ccf9dedb773363b52-Abstract-Conference.html)及[作者实现](https://github.com/yuling-wu/hierarchy_band_grid)。

<a id="archive"></a>

## 原版迷宫记录

下方保留早期演示的参数、运行数字和四张图，供核对代码沿革。旧版在两个方向上分别用活动环编码位置，给定速度后推进相位，取两环外积画出二维活动片。二维外积只能展示联合活动，六角网格周期和 band–grid 相互作用需要另外验证。

**复核**　[旧版脚本](cann_path_integration.py) 的校正组和开环组共享环状态，校正会影响下一帧的开环值。更新后的估计还与更新前的真值相减。回家时速度指令由模拟真值位置算出。这些因素使原数字无法单独估计校正收益或检验仅靠网络读出的回家能力。

环境是 20×20 迷宫（三堵带缺口的墙），速度含 2% 系统偏差 + 高斯噪声：

- 位置误差（米）：裸里程计 末端 0.08 / 全程平均 0.27；band 层级 CANN 末端 1.62 / 平均 2.42；CANN+路标校正 末端 1.60 / **平均 1.57**。
- 回家任务：从终点用模拟真值位置做比例控制。原日志记录轨迹含 529 个位置点。

![轨迹对比](figures_cann/traj_compare.png)

*图 1：蓝=真值、灰=裸里程计、橙=band 层级 CANN、绿=CANN+路标校正，红圈是路标。*

![误差曲线](figures_cann/error_curve.png)

*图 2：误差随时间。2.42 m 和 1.57 m 是原版两条输出的全程均值，差值受状态混用和时间对齐影响。*

![bump 快照](figures_cann/bump_snapshots.png)

*图 3：两环活动外积的四个时点。*

![回家轨迹](figures_cann/homing.png)

*图 4：回家任务轨迹（红）。*
