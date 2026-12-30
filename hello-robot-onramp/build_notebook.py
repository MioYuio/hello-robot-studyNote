#!/usr/bin/env python3
"""生成同目录 hello-robot-onramp.ipynb。使用标准库，可从任意工作目录运行。"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUESTIONS = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
cells = []


def md(source):
    cells.append({"cell_type": "markdown", "id": f"lesson-{len(cells):02d}", "metadata": {},
                  "source": source.splitlines(keepends=True)})


def code(source):
    cells.append({"cell_type": "code", "id": f"lesson-{len(cells):02d}", "metadata": {},
                  "execution_count": None, "outputs": [], "source": source.splitlines(keepends=True)})


def question(key):
    title, options, *_ = QUESTIONS[key]
    choices = "\n".join("- " + line for line in options.splitlines())
    md(f'#### {title}\n\n{choices}\n\n单选填 `ANSWER = "A"`，多选填 `ANSWER = ["A", "C"]`。这里的字母只示范格式。')
    code(f"ANSWER = None\ncourse.quiz({key!r}, ANSWER, review=REVIEW)")

md("""# Hello-Robot Onramp · 从感觉到动作

用一条任务把机器人学通：G2 看见桌上的物块，知道自己在哪，走到桌前，抓起来放进盒子。你将先跟踪信号如何穿过机器人，再动手检验哪一种预测或反馈真正改变了动作。

![课程沿感觉、状态估计、技能选择和身体执行组织](../类脑导航复现/figures_g2/control-loop.svg)

| 关卡 | 位置与产出 | 运行环境 |
|---|---|---|
| 0 配置 | 辨认本地内核与云端实例，完成 H0 环境预检 | 本地测验，H0 走 GPUFree |
| 1 身体 | 关节、末端位姿与 FK / IK | 本地 |
| 2 感知 | 从传感器观测到几何和语义 | 本地 |
| 3 规划 | 区分规划、跟踪和执行反馈 | 本地 |
| 4 语义导航 | 读观察板，验收 H1 的决策与到达 | 本地测验，H1 走 GPUFree |
| 5 抓放 | 跟踪动作块，验收 H2 的物块入盒 | 本地测验，H2 走 GPUFree |
| 6 连续吸引子 | 撤刺激、跟踪反转、遮挡抓取和路标校正 | 本地 CPU |
| 7 类脑操作 | 用 H4 对照主动观察、抓取适应、技能门控和后果预测 | 本地 CPU |

### 第一次开课

在学习仓库根目录运行 `./letsgolearn.sh`。首次会配置本地 Python 环境，浏览器会打开本 Notebook，并使用 **Python (Hello G2)** 内核。只准备环境时运行 `./setup.sh`。详见[课程配置与使用指南](../课程使用指南.md)。

运行最上面的初始化格，检查 Python 路径和进度目录。第 6、7 关本地运行，类脑图表和练习脚本来自仓库的同级目录。

### 打怪与断点续学

- 从任一关读起。在答题格填 `ANSWER` 并执行。每个实操格标明解锁条件。GPUFree 实操为独立路线。
- 重启内核后，执行一次下方初始化，再打开断点处的答题格或实操格。初始化打印各关已完成题数。无需执行前面的题目。
- 实操默认 `ACTION = "view"`，只看已验收结果。`run` 启动或接续同设置；云端 `fetch` 只取回同一次任务；`retry` 新开一轮，原证据保留。
- 通过记录和日志落在 Notebook 目录的 `.onramp/`。旧版 `progress.json` 的测验记录可继续使用。测验复习设 `REVIEW = True`。
- 云端运行需要显式选 `run` 或 `retry`。第一次可直接从第 6 关开始本地练习。

[配套图解教程](../类脑导航复现/G2类脑控制教程.md)
""")

code("""# 初始化（打开 Notebook 或重启内核后运行）
import os
import sys
from pathlib import Path

root = Path.cwd().resolve()
onramp_dir = next((p for p in (root, root / "hello-robot-onramp") if (p / "onramp.py").is_file()), None)
if onramp_dir is None:
    raise FileNotFoundError("请从学习仓库根目录或 hello-robot-onramp/ 启动 Jupyter。")
if str(onramp_dir) not in sys.path:
    sys.path.insert(0, str(onramp_dir))
lab_dir = onramp_dir.parent / "类脑导航复现"
if str(lab_dir) not in sys.path:
    sys.path.insert(0, str(lab_dir))
from onramp import Cloud, Course, cloud_lab, local_lab, read_json, show

CLOUD = Cloud(
    host=os.getenv("HELLO_ROBOT_SSH_HOST", ""),   # 课程 SSH 主机/别名由本地环境提供
    port=os.getenv("HELLO_ROBOT_SSH_PORT", ""),   # 课程 SSH 端口由本地环境提供
    user=os.getenv("HELLO_ROBOT_SSH_USER", "root"),
    project=os.getenv("HELLO_ROBOT_PROJECT", "/root/hello-robot"),
    data=os.getenv("HELLO_ROBOT_DATA", "/root/gpufree-data/hello-robot"),
    isaac_python=os.getenv("HELLO_ROBOT_ISAAC_PYTHON", "/root/isaacsim/python.sh"),
)
REVIEW = False
course = Course(onramp_dir, read_json(onramp_dir / "questions.json"))
print("Python", sys.executable)
print("进度目录", course.state)
LEVELS = [
    (0, '配置与预检', ('q0_env', 'q0_plat'), 'H0_connect'),
    (1, '机器人身体', ('q1_dof', 'q1_fkik'), None),
    (2, '传感与建图', ('q2_sensor', 'q2_map'), None),
    (3, '规划与控制', ('q3_layers', 'q3_rrt'), None),
    (4, '语义导航', ('q4_autoreg', 'q4_prompt', 'q4_token'), 'H1_vlm_nav'),
    (5, 'π0.5 抓放', ('q5_vla', 'q5_pi0', 'q5_loop'), 'H2_vla_pi05'),
    (6, '连续吸引子', ('q6_ring_readout', 'q6_cue_control', 'q6_recurrence', 'q6_axis'), 'H3_cann_nav'),
    (7, '类脑操作闭环', ('q7_control', 'q7_error'), 'H4_brain_control'),
]
course.progress(LEVELS)
""")

md("""## 第 0 关 · 配置本地与云端

**全局位置**　工具链把你的交互内核与远端 G2 仿真进程连起来。H0 验收连接和依赖路径。

**先备知识**　SSH 是本机发出的远程命令。`env.sh` 设置项目所需的仿真资产和环境变量。

**核心思想**　本机负责阅读、测验和证据留档；课程云主机负责运行 Isaac Sim 与模型。

**环境与开跑检查**　先执行上方初始化。云端路线再启动课程镜像，并用课程控制台给出的主机、SSH 端口和密钥从终端登录一次。核对主机指纹。

课程镜像预装 Isaac Sim、ROS 2 和模型资源，部署命令随版本而异。每个远端仿真终端先进入项目目录，再 `source env.sh`。初始化默认路径按 GPUFree 镜像填写，`project`、`data`、`isaac_python` 对应项目、模型数据、Isaac 的 Python 启动器。

### H0 · 环境预检

在启动 Jupyter 前，从本机终端导出 `HELLO_ROBOT_SSH_HOST`、`HELLO_ROBOT_SSH_PORT`，再运行初始化。下方把 `ACTION` 改成 `run`。预期看到 SSH、GPU、`env.sh` 和 Isaac Python 都通过。换实例后执行 `retry`。分享课件时使用干净工作副本生成的课程版本，个人连接配置和运行记录保存在本地。""")

code("""ACTION = "view"
show(cloud_lab(course, CLOUD, "H0_connect", ACTION))""")

question('q0_env')

question('q0_plat')

md("""## 第 1 关（复习）：G2 的身体——底盘、机械臂、夹爪

**全局位置**　身体层。状态估计和策略最终都要通过底盘、关节和夹爪改变环境。

**先备知识**　向量可表示位置，关节角可当作本体感觉的读数。位姿同时包含位置与朝向。

**核心思想**　正运动学回答手现在在哪，逆运动学给出到达目标位姿的候选关节角。

**环境与开跑检查**　本地阅读与测验。先运行初始化，并能看到下方课程实录的轨迹和机械臂图。

先把"硬件"认一遍，后面 VLA 控制的就是这具身体。

**底盘（"脚"）**：四轮独立转向（Swerve Drive），前后左右斜向都能走，还能原地转。第 4 章的 waypoint demo 让它按航点走出大约 1 m × 1 m 的方形轨迹——先能稳定"走到地方"，后面抓取、建图、导航才有立足点。

![waypoint](media/recap1-waypoint.jpg)

**机械臂（"手臂"）**：双臂，每条 7 个旋转关节（7 DoF）。控制器只认"7 个关节角"，我们关心的是夹爪在空间里的位姿，两边靠运动学转换：

- **正运动学 FK**：已知各关节角 + 连杆几何参数 → 算末端执行器相对基座的位姿；
- **逆运动学 IK**：已知末端目标位姿 → 反算各关节角。

![arm](media/recap1-arm.jpg)

**夹爪（"手"）**：二指夹爪，动作上主要就是张开/闭合，比七个关节好控制得多。第 6 章把底盘移动和机械臂串起来，完成了"移动到桌前、抓起红块、放进蓝框"的完整任务。

![pickplace](media/recap1-pickplace.jpg)
""")

question('q1_dof')

question('q1_fkik')

md("""## 第 2 关（复习）：感知——相机管"是什么"，雷达管"有多远"

**全局位置**　感觉层。相机、激光雷达把环境变成后面的定位和抓取可用的证据。

**先备知识**　分清像素、米与坐标系。深度和相机内参可把像素投回 3D 点。

**核心思想**　语义识别与距离测量各有噪声，融合前先对齐观测时间和坐标系。

**环境与开跑检查**　本地阅读与测验。初始化后先对照 YOLO 检测和点云/栅格配图。

两类传感器互补：**相机**被动看颜色和纹理，擅长语义（这是什么、在画面哪里），但单张图没有距离，像素到米要靠相机模型和深度；**激光雷达**主动打激光测飞行时间，给三维点云（XYZI），擅长几何（墙在哪、离多远），但分不清物体类别。G2 选 3D LiDAR，是因为高精度三维建图、远距离精确避障、全天候稳定这些需求下，它的空间分辨率和测距精度是毫米波和超声波比不了的。

传统 OpenCV 流水线（灰度→高斯滤波→Otsu 二值化→Canny 边缘→HSV 掩码→轮廓）规则清楚、可解释，但吃纹理和颜色；白墙房间里 Canny 和 HSV 几乎全空，这就是我们实跑看到的结果：

![opencv](media/recap2-opencv.jpg)

**YOLO** 是单阶段检测器：整张图一次前向直接回归框和类别。我们实跑的检测结果里，仓库纸箱被通用预训练权重误分成了 `suitcase`/`book`——框对了、类别错了，这就是"数据和场景不匹配"，也是后面为什么要自己采数据训检测器的原因。

![yolo](media/recap2-yolo.jpg)

**建图**：点云不能直接堆，因为里程计会漂移，绕一圈轨迹合不上、墙变两层。修法是回环检测（扫描描述子找老地方）→ ICP 配准 → 位姿图优化 → 重建地图。2D 占据栅格用 Bresenham 射线：激光沿途记自由、终点记占据，log-odds 累加，导出 PGM+YAML 给 Nav2。我们实跑 1560 帧、约 25 分钟，71 个关键帧、10 次回环：

![map2d](media/recap2-map2d.png)

![rviz](media/recap2-rviz.png)
""")

question('q2_sensor')

question('q2_map')

md("""## 第 3 关（复习）：规划——找路、磨平、加时间、闭环跟着走

**全局位置**　从目标状态到运动。规划器为底盘与手臂找可执行的候选路径。

**先备知识**　位姿、障碍和关节限位。机械臂规划可在关节构型空间找通路。

**核心思想**　先找路，再给轨迹加时间，最后用反馈持续修正误差。

**环境与开跑检查**　本地阅读与测验。先看 RViz 中路径和规划场景的配图。

**底盘规划**：全局 A* 在占据栅格上搜长期路线（加 octile 启发比 Dijkstra 快）；A* 的栅格折线不能直接跟踪，要经过视线捷径化 → Chaikin 平滑 → 等距重采样 → 航向生成；局部规划只管眼前 3 m 窗口，每 0.4 s 重算，动态障碍来了就局部绕行，绕完回全局线；跟踪控制器看前视点输出速度。全局慢、局部中、跟踪快，分层频率。我们实跑 83 s 到达，中途日志"检测到障碍，正在稳定绕行"：

![nav](media/recap3-nav-rviz.png)

**机械臂规划**：7 个关节按 0.1 rad 切格子是 2.4×10¹¹ 个格，栅格搜索直接维数灾难，所以换 RRT-Connect：随机撒点、碰撞检查合法的点和边就连进树，双树对长。找到的随机路径点距不均、直接发会忽快忽慢超限制，所以要捷径化、重采样、五次多项式时间参数化，优化完再整体复查碰撞；执行端逐关节闭环，误差 0.10 rad 内推进、0.10~0.38 等一帧、超 0.38 中止。我们实跑红色物块被夹起、黄色阻挡物未发生碰撞，最大跟踪误差 0.010 rad：

![arm](media/recap3-arm-rviz.png)

两边骨架是同一副：找路 → 优化 → 加时间 → 闭环跟踪 → 出错恢复，只是底盘在二维格子上搜、机械臂在七维空间里采样。
""")

question('q3_layers')

question('q3_rrt')

md("""## 第 4 关（重点）：VLM 接入与 Prompt 工程（第 13 章）

**全局位置**　任务决策层。第 13 章连通相机检测、VLM 目标选择和 Nav2 到达。

**先备知识**　区分视觉证据、目标身份、地图坐标和实际到达。了解 JSON 字段和值。

**核心思想**　VLM 从候选目标中选择，程序用感知和规划结果约束它的建议。

**环境与开跑检查**　本地先读观察板。H1 需 H0 通过、GPUFree 课程模型路径可用，并在云端另一终端启动本章 Nav2。

从这章开始给机器人"灵魂"——让它能用语言理解任务、用眼睛确认世界。

### 4.1 大语言模型到底在学什么

自回归大模型是个"超大规模接龙选手"：给前半句，预测下一个 token 的概率分布，整句概率按链式法则拆成逐个条件概率的乘积，训练就是最小化交叉熵（让正确下一个 token 的概率尽可能高）。数据够广、模型够大时，"顺便"学会语法、常识和任务格式。但注意：模型生成的是"概率高的回答"，不是经过传感器验证的事实，所以**大模型适合做语义理解和任务分解，不该凭一句自然语言输出就拿到无限制执行权限**。

训练流水线大致三段：**预训练**（海量文本学通用表示）→ **指令微调 SFT**（学"听懂指令、按格式回答"）→ **对齐**（让回答更有用、更安全）。部署时还会遇到"幻觉"：模型会自信地说错，所以关键决策要有外部事实校验（第 13 章用检测摘要给模型"喂事实"，再用程序校验输出）。

### 4.2 图像怎么和文字进同一个模型

语言模型只读 token。看图的办法：把图像切成 patch，每块经视觉编码器（如 ViT）变成视觉 token，再投影到语言模型的隐藏维度，最后模型看到的是"系统指令 token + 图像 token + 用户文本 token"的混合序列，文本和图像 token 可以互相"注意"。第 13 章还做了个工程优化：不送整张大图，而是把每个候选目标裁出来、缩放、贴上 `candidate: red` 标签拼成"观察板"，既保留细节又压缩了视觉 token 数量（文档估算：3 块 240×240 观察板约几百个视觉 token，直接拼三张大图要多 4 倍以上）。

![board](media/ch13-board.jpg)

*我们实跑时拼的观察板：红、蓝、黄三个候选目标，VLM 要从里面选一个。*

### 4.3 Prompt 工程：不是一句"请听话"

好 Prompt 在四件事上做足：**系统提示词**（规定角色、输出格式、禁止事项）、**用户提示词**（当前任务）、**外部事实**（候选目标的位置、置信度等检测摘要）、**解析与校验**（程序把模型输出当"不可信输入"来验证：JSON 能不能解析、字段全不全、值在不在允许集合里）。第 13 章还用"最小权限"设计：VLM 只在红/蓝/黄/none 里选一个，不直接下发运动指令；导航失败能单独定位到感知、决策、规划或执行层。

### 4.4 我们实跑的语义导航

链路：用户指令 → YOLO-World 检测 → HSV 校验颜色 + 深度反投影出世界坐标 → 拼观察板 + detections.json → Qwen3-VL 选目标 → 程序校验 → 生成保留安全距离的目标位姿 → Nav2 导航。VLM 整个任务只决策一次，不进高频控制环。我们的运行：指令"请导航到蓝色物体"，感知把三个目标都找到了（blue conf=0.31），VLM 返回 `{"target":"blue","reason":"检测到蓝色物体，符合用户指令"}`，Nav2 把 G2 开到蓝色目标附近安全距离，success=True，最终位姿 (-0.50, -3.52, -0.15)。

![nav](media/ch13-rviz.png)
""")

question('q4_autoreg')

question('q4_prompt')

question('q4_token')

md("""### H1 · 跑一次语义导航

解锁条件为 H0 和第 4 关三题。根据 [GPUFree 使用指南第 13 章](https://github.com/datawhalechina/hello-robot/blob/main/使用指南.md) 在课程实例启动 Nav2。`bash code/code_chapter13/run_nav2.sh` 需要保持运行。镜像路径与默认配置不同时，先对照指南。

选择 `TARGET`，让 `INSTRUCTION` 与颜色一致。验证同时要求模型选对颜色、Nav2 日志记录到达、观察板可读取。Notebook 取回本轮相机观察板和决策文件，断网也可用 `view` 看。实时画面在 GPUFree 网页桌面，按指南从桌面终端以图形模式运行。运行途中关了内核，回到同一实例和同一设置用 `fetch`。""")

code("""ACTION = "view"
TARGET = "blue"
INSTRUCTION = "请导航到蓝色物体"
if ACTION == "view" or course.gate("H0_connect", "q4_autoreg", "q4_prompt", "q4_token"):
    show(cloud_lab(course, CLOUD, "H1_vlm_nav", ACTION, target=TARGET, instruction=INSTRUCTION))""")

md("""## 第 5 关（重点）：VLA 模型部署（第 14 章）

**全局位置**　移动操作执行层。第 14 章将观察和任务指令变成双臂与夹爪的动作块。

**先备知识**　关节角单位、动作的绝对目标与增量、夹爪符号、反馈回路。区分仿真中的入盒判定和推理进程正常退出。

**核心思想**　执行一段候选动作后重新采图并读状态，任务完成由物块实际位置判定。

**环境与开跑检查**　本地先读图与答题。H2 需 H0 通过和远端 π0.5 checkpoint、配套归一化、OpenPI 解释器及云端数据盘。

VLM 是"看图说话"，VLA 是"看图动手"：输入同样是图像 + 语言（再加机器人自身状态），输出从一串文字变成一段**关节动作**。这一章也是我觉得最有用的一章——它把前面所有模块串成了一个会自己干活的机器人。

### 5.1 VLA 比 VLM 难在哪

动作是**连续且精确**的，"向左一点"在文字里可以模糊，关节目标必须有数值和单位；**错误会改变下一帧输入**——一次抓偏，物体位置、相机画面、关节状态全变，之后的预测不能假设之前成功了；**数据绑定机器人实体**——同一句"张开夹爪"，不同机械臂的关节数量、量程、控制频率都不同。所以 VLA 不是把语言模型最后一层改成关节数就完事。

训练范式主要是**行为克隆**：给模型看专家示教 (观察, 动作) 对，学"相似观察下专家怎么做"。坑有两个：一是**多解**——左抓右抓都对，直接回归平均会变成"对着中间撞上去"，所以 π0 用 flow matching 生成条件动作分布，落到其中一种抓法而不是平均；二是**分布偏移**——模型一旦偏出示教轨迹，就进到没见过的状态，缓解靠多采变化数据、每执行一小段重新观察规划、加独立安全约束。

### 5.2 π0 的结构：VLM 主干 + 动作专家 + flow matching

π0 没有让 VLM"说出"动作（RT-2/OpenVLA 那种把动作分箱成 token 的做法，50 步 × 14 维就是 700 个高度相关的 token，又慢又累积误差），而是：预训练 VLM（PaliGemma，约 30 亿参数）处理图像和语言前缀；另加一个从头初始化的**动作专家**（约 3 亿参数），把机器人状态 q_t 和"带噪动作"作为后缀，用 **flow matching** 一次生成整段连续**动作块**（horizon H=50），推理时做 10 步积分。两个专家层数相同、各自独立权重，在每一层注意力里前缀后缀拼着算，所以动作 token 能"读到"图像和语言。

π0.5 面向开放世界泛化；本章部署的是 LoRA 微调的 π0.5（注意力与前馈层挂 LoRA，主干秩 16、动作专家秩 32）。

### 5.3 动作表示、维度适配与归一化

G2 实际受控是 16 维（双臂 14 + 双夹爪 2），模型内部统一动作维度 32，输入补零到 32、输出裁回 16。动作是**绝对关节目标**（JOINT_ABS），关节顺序固定。归一化统计必须和 checkpoint 配套，用错归一化，动作数值看着正常也是错——这是 VLA 部署最常踩的坑之一。

### 5.4 闭环执行不是播放动作

模型返回的是一段**候选动作块**，客户端先查形状和 NaN，再做关节限位裁剪；夹爪在模型空间开合约 -0.785、闭合约 0，到物理关节还要取反。每执行一小段（或整块 50 步）就重新采图、读状态、判断物块是否入盒，没完成就重新推理——这就是闭环重规划，而不是"一条轨迹播到底"。

### 5.5 数据与微调

示教由脚本专家生成：回 home → 数值 IK 依次到预抓取/抓取/抬起/盒上方/放置位 → 夹爪真实闭合靠摩擦夹住 → 10 Hz 记录三路图像、16 维状态、实际下发的 16 维绝对目标，并按物块是否入盒记 success。**下发动作之前读图像和状态**，保证"这一帧看到的画面"和"这一帧做出的动作"因果对齐。每个回合只教一种颜色（"Pick up the red block..."），部署时再把三色长任务拆成三次单物块任务。微调用 LoRA，不动全参数。

### 5.6 我们实跑的 π0.5

服务：`serve_model.py --model finetuned --checkpoint .../color_blocks_lora_v1/9999 --port 8000`（LoRA 结构，归一化统计跟着 checkpoint 走）；推理：`run_inference.py --host 127.0.0.1 --port 8000`，默认依次抓红、绿、蓝入盒。服务信息：state_dim=16、action_dim=16、action_horizon=50、JOINT_ABS。

![arm](media/ch14-arm.png)

*我们运行时的画面：G2 右臂抬起正在执行抓放，桌上是红/绿/蓝物块和空盒。*

动作过程做成了动图（就是我们这次运行录的屏）：

![gif](media/ch14-pi05.gif)
""")

question('q5_vla')

question('q5_pi0')

question('q5_loop')

md("""### H2 · π0.5 单物块入盒

解锁条件为 H0 和第 5 关三题。对照 [GPUFree 使用指南第 14 章](https://github.com/datawhalechina/hello-robot/blob/main/使用指南.md) 核对 `openpi/.venv/bin/python`、`deployment/openpi_env.sh`、checkpoint 的 `9999` 目录与数据盘。用独立课程实例运行，并确认 8000 端口空闲。进程会记录本轮服务与推理日志。

第 4 次打卡记录了红块达到重规划上限、绿块入盒。下面默认先学绿块，可改 `TARGET = "red"` 做颜色对照。只有日志明确记录指定颜色入盒，才点亮实操。Notebook 展示课内实录动图。本轮默认后台运行，取回推理与服务日志。看实时动作时，在 GPUFree 网页桌面按同章指南以图形模式启动仿真。首次编译较慢，中断后用 `fetch` 取回同一轮。""")

code("""ACTION = "view"
TARGET = "green"
if ACTION == "view" or course.gate("H0_connect", "q5_vla", "q5_pi0", "q5_loop"):
    show(cloud_lab(course, CLOUD, "H2_vla_pi05", ACTION, target=TARGET))""")

md(r"""## 第 6 关 · 目标被挡住了，G2 还记得它朝哪边吗？

**全局位置**　相机 → 点云主轴 → **短时记忆** → 重观测 → 候选抓姿。第 9 章的物体主轴和第 10 章的底盘朝向都能用环表示，但周期不同。

**先备知识**　把 512 个单元按偏好的角度排成一圈。相邻单元偏好相近。一个方向能激活其中一群，活动最强处叫作峰（bump）。读峰位能估计方向，读峰高能判断还有多少活动。

**核心思想**　如果每一帧都给模型目标角度，就看不出记忆存在哪。让线索消失，从同一份活动出发，一组保留单元之间的反馈，一组切断。再去看两组的差别。

**环境与开跑检查**　在本机选 **Python (Hello G2)**，重启后只需执行课首初始化。下方三组演示可直接按 Shift + Enter。它们使用 NumPy、Matplotlib 和合成信号。H3 为撤刺激和定位两组对照存档。

**原课怎么跟**　吴思教授及课题组参与授课。打开首届公开课件，搜索 `CANN1D`、`Persistent_Activity` 和 `smooth_tracking`，再对读第二届的 `CANN_Adaptation`。这里将模型写成 NumPy，增加了同一时刻切断反馈、目标反向和遮挡抓取三个对照。[首届课程介绍](https://github.com/brainpy/1st-neural-modeling-and-programming-course) · [首届原始 Notebook](https://github.com/brainpy/1st-neural-modeling-and-programming-course/blob/a2386a90a50cbe1fa8c6327232cd4c1a2456b583/class%20PPT/Day%205-2%20Continuous_Attractor_Neural_Network.ipynb) · [第二届适应课件](https://github.com/brainpy/2nd-neural-modeling-and-programming-course/blob/d6979c4b9187462a55568a17dfa0b18fbef77d8d/课件/W3_4%20CANN_Adaptation.ipynb) · [逐式推导与参数对照](../类脑导航复现/CANN复现与G2可行性.md)

### 6.1 · 把一圈细胞连起来

想象一个灯点出现在 45°。外部输入 $I_i$ 先让附近的单元兴奋。单元之间的连接 $J_{ij}$ 随环上距离衰减，邻居又把兴奋送回来。群体共同参与的分母控制整体增益。

$$r_i=\frac{u_i^2}{1+k\sum_j u_j^2}, \qquad
\tau\dot u_i=-u_i+\sum_j J_{ij}r_j+I_i.$$

$u_i$ 是单元的突触输入，$r_i$ 是发放率。读右边三项时依次说出**泄漏、邻居反馈、眼前线索**。下面用一次显式欧拉更新检查这三个量，时间以 $\tau$ 为单位。

**先猜一猜**　灯点在 179°，偏好 −179° 和 0° 的单元中，谁收到的输入更强？
""")

code("""import numpy as np
import cann_lab as cann

u = np.zeros(cann.N)
J = cann.recurrent_weights(strength=1.0)
I = cann.drive(np.deg2rad(179))
for _ in range(20):  # DT = 0.05，共推进一个时间常数
    r = u**2 / (1 + 0.1 * np.sum(u**2))
    u = u + cann.DT * (-u + J @ r + I)

for preferred in (-179, 0):
    i = np.argmin(abs(np.rad2deg(cann.THETA) - preferred))
    print(f"偏好 {preferred:4d}°   线索输入 {I[i]:.3f}   突触输入 {u[i]:.3f}")""")

md("""### 6.2 · 灯灭以后，谁在维持活动？

在 2τ 打开线索，12τ 撤掉线索。运行后，图 A、B 两幅热图共用色标，白线之间是线索期。图 C 的曲线保留绝对峰高，避免把衰减到极小的信号重新放大成活动峰。

先用 45°，再把 `ANGLE_DEG` 改成 179°。此时上下边缘的亮带在环上相连。把 `DELAY` 从 10 改到 20，注意两组峰高在延迟后半段的走向。

<details><summary>展开默认条件的参考图</summary>

![图 A–C · 保留与切断递归反馈](../类脑导航复现/figures_g2/memory/figure.png)

</details>
""")

code("""import cann_lab as cann

ANGLE_DEG = 45
DELAY = 10
memory = cann.memory(angle_deg=ANGLE_DEG, delay=DELAY)
print(f"延迟末仍有初始峰高的 {memory['peak_retained']:.2%}，切断反馈后只剩 {memory['peak_retained_cut']:.4%}")""")

md(r"""**为什么还要看峰高？** 切断后，所有单元按相同比例衰减。即使信号快消失，圆均值仍可能指着原来的方向。默认条件下完整网络保留约 36% 峰高，切断组只保留约 0.0035%。这组对照说明递归反馈对持续活动的贡献。

**“连续”怎么检验？** 在同一组连接下把已经稳定的峰压低一半，或者把它沿环平移 64 个单元（45°）。哪一种扰动会被恢复，哪一种会被记住？下面从延迟末的同一状态分叉，再等待 10τ。""")

code("""import numpy as np
import cann_lab as cann

_, intact, _ = cann.memory_trial()
reference = intact[-1]
weights = cann.recurrent_weights(1.0)
for label, state in [("峰高减半", 0.5 * reference), ("峰位移动", np.roll(reference, 64))]:
    v = np.zeros_like(state)
    for _ in range(round(10 / cann.DT)):
        state, v = cann.step(state, v, 0, weights, 0.1, 0)
    shift = np.rad2deg(cann.wrap(cann.decode(state) - cann.decode(reference)))
    print(f"{label}后   峰高恢复到 {state.max() / reference.max():.1%}   相对原峰位偏转 {shift:.1f}°")""")

md(r"""峰高恢复，偏转保留。直觉上，沿着环移动可以落到另一个稳定的峰，偏离合适的峰形会产生恢复力。有限个单元只给出连续吸引子的数值近似。[Fung、Wong 与 Wu，2010](https://pubmed.ncbi.nlm.nih.gov/19922292/)

### 6.3 · 追上移动目标之后，它突然反向了

刚才活动强的单元会逐渐积累适应电流 $v$。在原式右侧减去 $v_i$，再用 $10\tau\dot v_i=m u_i-v_i$ 慢慢更新它。这叫放电频率适应（SFA）。移动峰的后沿受抑制较强，有机会缩短跟踪滞后。

**先预测**　60τ 时目标突然反向。原来帮助追踪的抑制分布会立刻掉头吗？绿色区取匀速段，橙色区取反向后的前 5τ。修改 `M` 为 0、0.16、0.45，比较两个时间窗。

<details><summary>展开默认条件的参考图</summary>

![匀速与反向时的跟踪误差](../类脑导航复现/figures_g2/tracking/figure.png)

</details>""")

code("""import cann_lab as cann

M = 0.16
tracking = cann.tracking(adaptation=M)
for window, name in [("steady", "匀速"), ("reversal", "反向初期")]:
    base = tracking[window + "_mae_deg"]
    adapted = tracking[window + "_sfa_mae_deg"]
    print(f"{name}的平均绝对误差   无适应 {base:.2f}°   有适应 {adapted:.2f}°")""")

md("""图中下半幅画的是带符号的角度差。向正方向运动时，负值表示落后。反向后，要结合运动方向判断超前和滞后。默认适应减少了匀速段误差，但让反向初期误差更大。这个例子的运动轨迹、参数和两段计分窗为本课设计。[Mi 等，2014](https://papers.neurips.cc/paper_files/paper/2014/hash/57c76ace5d28ad312d72e9d5923fb097-Abstract.html)

### 6.4 · 用到 G2 上，遮挡时该不该继续抓？

第 9 章用点云的主轴提出候选抓取方向。无标记长条的 35° 和 215° 对应同一条轴，所以先把角度乘 2 存入环，读出时再除 2。这里用平面合成点云复现主轴这一步。

机器人手臂从相机前经过，物块暂时被挡住。在遮挡期间给物块一个隐藏转角。先试 0°，再试 30°。看着中间的虚线，想想有没有输入能告诉系统物体变了。

<details><summary>展开默认条件的参考图</summary>

![遮挡前后主轴与环网络的读出](../类脑导航复现/figures_g2/grasp/figure.png)

</details>""")

code("""import cann_lab as cann

HIDDEN_TURN_DEG = 30
axis = cann.grasp(hidden_turn_deg=HIDDEN_TURN_DEG)
print(f"重新看到物块前   网络误差 {axis['before_reobservation_deg']:.2f}°   保留最后一次测量 {axis['last_sample_error_deg']:.2f}°")
print(f"再次观察 10τ 后   网络误差 {axis['final_error_deg']:.3f}°")""")

md("""**决策**　遮挡时两种记忆都可能可靠地保留过期信息。恢复观测后，这个无噪声例子里，直接采用新观测比环更新得更快。G2 可用记忆给下一视角或候选抓姿排序，实际抓取要重新确认物体、点云和可达性。原工程的 `yaw_observable` 标记指示主轴可辨性。[点云主轴](https://github.com/datawhalechina/hello-robot/blob/119f6537e9ecdeff549729d6b43f39d15a9a9e1b/code/code_chapter9/pointcloud.py#L103-L130) · [几何抓姿采样](https://github.com/datawhalechina/hello-robot/blob/119f6537e9ecdeff549729d6b43f39d15a9a9e1b/code/code_chapter9/grasp_planner.py#L73-L100)

### 6.5 · 回到底盘，定位为什么改善？

下面是另一类问题。在直通道里先积速度，再用路标校正。这里每步根据估计坐标生成单峰，专门用来比较标量和群体两种读出。

![同一批路标对标量和群体估计的影响](../类脑导航复现/figures_g2/localization/figure.png)

先读 B 的绝对误差，再看 C 的亮带。两种编码拿到相同的路标，校正后曲线重合。这个例子中减少漂移的是新增观测。要检验活动自维持，用 6.2 的撤刺激对照。""")

question('q6_ring_readout')
question('q6_cue_control')
question('q6_recurrence')
question('q6_axis')

md("""### H3 · 把记忆和定位两组对照存档

答完本关四题，改 `ACTION = "run"`。第一个检验在 10τ 延迟末比较两组峰高。教学通关线为完整组保留超过 20%、切断组低于 0.1%、完整组方向偏差小于 1°。第二个检验给群体和标量估计相同路标，比较平均绝对误差。可把 `CUE_GAIN` 调到 0，看看哪一项会失败。

`TEST_ANGLE` 取角度值。重启后只需执行课首初始化和本格，`view` 按相同参数找已验收的两张图。""")

code("""ACTION = "view"
TEST_ANGLE = 45
CUE_GAIN = 0.65
if ACTION == "view" or course.gate("q6_ring_readout", "q6_cue_control", "q6_recurrence", "q6_axis"):
    show(local_lab(course, "H3_cann_nav", ACTION, angle_deg=TEST_ANGLE, cue_gain=CUE_GAIN))""")

md("""## 第 7 关 · 主动观察、抓取适应与动作后果

**全局位置**　到桌前以后的感觉—动作闭环。把同一个抓取目标沿观察、控制、选择和经验预测逐层处理。

**先备知识**　用后验概率表示目标假设，用观测减预测得到有符号误差。关键量按试次记录，测量结果在发出动作之后出现。

**核心思想**　遮挡时主动补观测；重复偏差用小幅前馈修正；让独立规则按证据选择观察、规划、执行或停止；用未见回合检验后果预测。

**环境与开跑检查**　本地 CPU，和第 6 关使用同一 Jupyter 内核。观察、抓取和接触都是合成数据，各图有可复跑的基线。

| 关卡内的问题 | 神经科学的启发 | 对 G2 的含义 |
|---|---|---|
| 这一帧看不清怎么办 | 感觉取样随任务改变 | 请求另一合法视角，带时间戳校验检测，再给抓取姿态生成器 |
| 手老是向同一方向偏怎么办 | 小脑相关感觉预测误差与到达适应 | 把小幅前馈修正加入末端参考，交给 IK/MoveIt 重新检查 |
| 抓取请求现在能执行吗 | 基底节动作选择问题 | 在任务层决定补观察、重规划、执行或停止 |
| 两个候选动作的后果一样吗 | 动作条件预测 | 预测候选短动作的位移，用反馈校验 |

![多视角增量证据](../类脑导航复现/figures_g2/observe/figure.png)

**图 7A · 先看横轴的取样顺序。** 同一帧重复出现，后验保持不变。第二视角若支持相同目标，后验约 0.90；若反对，约 0.36。数值来自指定的教学可靠率。

![抓取误差与动作补偿的试次关系](../类脑导航复现/figures_g2/reach/figure.png)

**图 7B · 对照第 25 试次。** 棕色区有负偏置，冻结组持续欠伸。学习组根据感觉预测误差逐次补偿，撤掉偏置的第一试仍伸得稍远。这提供了保留前馈调整的行为证据。实际 G2 的负载、夹持和相机标定均需分别验证。

技能选择和留出预测的图会随 H4 出现。建议把它们和[配套教程第 4–6 章](../类脑导航复现/G2类脑控制教程.md#ch4)一起读。""")

question('q7_control')

question('q7_error')

md("""### H4 · 做四个操作闭环对照

解锁条件为第 7 关两题。先用默认值检查四种现象：重复帧不加证据、末端误差下降且有后效应、受阻时不派发执行请求、独立回合的预测超过运动学基线。再把学习率设为 0 或把确认阈值调到 0.95，看看哪一项首先失去通过条件。""")

code("""ACTION = "view"
CONFIRM_THRESHOLD = 0.85
LEARNING_RATE = 0.28
if ACTION == "view" or course.gate("q7_control", "q7_error"):
    show(local_lab(course, "H4_brain_control", ACTION, threshold=CONFIRM_THRESHOLD, learning_rate=LEARNING_RATE))""")

md("""## 毕业验收

- [ ] 给定一张遮挡的观察板，我能指出 G2 应重观测的位置、所用坐标系与允许运动的模块。
- [ ] 我能在轨迹图上区分先发指令、再发生的感觉变化、后续更新的补偿。
- [ ] 我能为一个类脑组件指定同输入基线、独立留出单位和明确的失败标准。
- [ ] 若选择云端路线，我能打开 H1/H2 本次记录，找到决策、实际到达或入盒的验收证据。

重新运行下格检查进度。查 G2 接口、图注、对照边界及复习题，见[配套教程](../类脑导航复现/G2类脑控制教程.md)。""")

code("""course.progress(LEVELS)""")


def main():
    notebook = {
        "cells": cells,
        "metadata": {"kernelspec": {"display_name": "Python (Hello G2)", "language": "python", "name": "hello-g2"},
                     "language_info": {"name": "python"}},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    destination = HERE / "hello-robot-onramp.ipynb"
    destination.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"生成 {destination.name}（{len(cells)} 格）")


if __name__ == "__main__":
    main()
