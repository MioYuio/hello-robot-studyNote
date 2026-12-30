#!/usr/bin/env python3
# 生成 hello-robot-onramp.ipynb（MATLAB Onramp 风格：讲解 + 测验门槛 + 远程实操）
import json

cells = []

def md(src):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)})

def code(src):
    cells.append({"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": src.splitlines(keepends=True)})

# ============ 0 开场 ============
md("""# Hello-Robot Onramp：跟着 WorkBuddy 把机器人学懂

> Datawhale 组织的 hello-robot 学习教程的交互式入门课。讲解 + 单选/多选测验 + 云端 GPU 实操，**答不对、跑不通，就不往下走**（参考 MATLAB Onramp 的节奏）。

这不是一份只读笔记。每一关都有两部分：

1. **讲**：把这一章真正要懂的东西讲清楚（有我们自己跑出来的图）；
2. **做**：先在测验里答对基础概念，再在云端 GPUFree 实例上动手跑一个最小实验，验证通过才能进下一关。

**怎么用**：

- 从上到下顺序执行单元格。测验题在代码格里填 `ANSWER` 再运行，答错会告诉你为什么，改到对为止；
- 实操题需要一台开着的 GPUFree 实例（课程云主机），把它的 SSH 地址和端口填到下一节的配置格里；
- 进度存在本目录的 `progress.json`，关掉重开不丢；
- 全程只需要本地浏览器 + 这份 notebook，**本地不用装 Isaac Sim、CUDA、ROS**。

**课程地图**（先给你看长什么样，再逐关解锁）：

| 关卡 | 主题 | 产出 | 预计用时 |
|---|---|---|---|
| 0 | 连接 GPUFree：为什么重活放云端 | 连通测试 + env.sh 铁律 | ~5 分钟 |
| 1 | 复习：G2 的身体（底盘/机械臂/夹爪） | FK/IK 概念自测 | ~10 分钟 |
| 2 | 复习：感知（相机 + 激光雷达） | YOLO 与建图自测 | ~10 分钟 |
| 3 | 复习：规划（底盘 A* / 机械臂采样） | 全局-局部-跟踪自测 | ~10 分钟 |
| 4 | 重点：VLM 接入与 Prompt 工程（第 13 章） | 云端跑一次语义导航 | ~25 分钟（含云端） |
| 5 | 重点：VLA 模型部署（第 14 章） | 云端跑 π0.5 抓红块入盒 | ~30 分钟（含编译） |
| 6 | 扩展·类脑：CANN 认知地图导航（吴思组 band→grid） | 本地跑路径积分 + 路标校正 + 回家任务 | ~15 分钟（纯本地） |

### 断点续学怎么用（重要）

这份 notebook 设计成**可以分好几天学**：

- 所有测验和实操的通过记录都存在本目录 `progress.json`，**关掉重开不丢**；
- 内核重启后，只需要重跑两格：配置格 + 工具函数格，然后直接跳到你没学完的地方；
- 已经通过的题和实操，再运行对应格会自动提示"之前已通过，跳过"，**不会重来一遍**；
- 云端实操（H0/H1/H2）的结果会存到 `outputs_ch13/`、`outputs_ch14/`，下次直接读本地结果，不重复占用云端算力；
- 想强制重跑某个实操：先删除 `progress.json` 里对应键，或直接删掉对应 outputs 目录再跑。

""")

md("""## 第 0 关：先连上 GPUFree

我们的学习姿势是 **Mac 本地操作 + 云端 GPU 干活**：本地不装 Isaac Sim、CUDA、ROS，也不装串流客户端；开一台 GPUFree 实例，镜像里仿真环境、ROS、模型权重都预装好，开机即用，自带网页桌面能看画面。

连上之后有一条铁律（后面每个实验都用得到）：**每个新终端先进入项目目录并 `source env.sh`**，它会准备好环境变量（比如资产与渲染配置 `$HELLO_ROBOT_KIT_ARGS`），不 source 会踩一堆"找不到模块/资产"的坑。另外云平台镜像里的命令和教程里本地部署的命令不完全一样，跟教程时先确认自己用的是哪一套。

先在下面的配置格里填你的云端信息（**不要把这个文件连着真实地址提交到公开仓库**）。""")

code("""# ⚙️ 配置：把云端地址和 SSH 端口填在这里（只存在你本机，别提交）
CLOUD_HOST = "<填你的云端地址>"      # 例如课程控制台给出的主机地址
CLOUD_PORT = "<填你的SSH端口>"
CLOUD_USER = "root"
REMOTE_PROJECT = "/root/hello-robot"

# 测验与实操共用的进度文件
PROGRESS_FILE = "progress.json"
print("配置完成：", CLOUD_USER + "@" + CLOUD_HOST + ":" + CLOUD_PORT)
""")

code("""# —— 工具函数（运行一次即可）——
import json, os, shlex, subprocess, socket, time, sys

def _load_progress():
    if os.path.exists(PROGRESS_FILE):
        return json.load(open(PROGRESS_FILE))
    return {"quiz": {}, "handson": {}}

def _save_progress(p):
    json.dump(p, open(PROGRESS_FILE, "w"), ensure_ascii=False, indent=1)

PROGRESS = _load_progress()

def ssh_cmd(remote_cmd):
    return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
            "-p", CLOUD_PORT, f"{CLOUD_USER}@{CLOUD_HOST}", remote_cmd]

def run_remote(remote_cmd, timeout=600, quiet=False):
    r = subprocess.run(ssh_cmd(remote_cmd), capture_output=True, text=True, timeout=timeout)
    if not quiet:
        print(r.stdout[-2000:])
        if r.stderr.strip():
            print("[stderr]", r.stderr[-800:])
    return r

def pull(remote_path, local_path):
    r = subprocess.run(["scp", "-q", "-P", CLOUD_PORT,
                        f"{CLOUD_USER}@{CLOUD_HOST}:{remote_path}", local_path],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError("scp 失败：" + r.stderr[-300:])
    print("已取回 ->", local_path)

def quiz(qid, answer):
    if PROGRESS["quiz"].get(qid):
        print(f"✅ {qid} 之前已通过（断点续学），跳过本格")
        return
    q = QUIZ[qid]
    ans = answer if isinstance(answer, (list, tuple, set)) else [answer]
    ans = sorted(str(a).strip().upper() for a in ans)
    if ans == sorted(q["correct"]):
        PROGRESS["quiz"][qid] = True
        _save_progress(PROGRESS)
        print("✅ 答对了：" + q.get("why", ""))
    else:
        print("❌ 不对。提示：" + q["hint"])
        raise AssertionError("这题还没过，改一改再运行本格")

def gate(*qids):
    missing = [q for q in qids if not PROGRESS["quiz"].get(q)]
    if missing:
        raise AssertionError(f"还有测验没过：{missing}。回去把题答对再来跑实操。")

def handson_done(hid):
    if PROGRESS["handson"].get(hid):
        print(f"✅ {hid} 之前已通过（断点续学），跳过")
        return True
    PROGRESS["handson"][hid] = True
    _save_progress(PROGRESS)
    print("🎉 本关实操通过，进度已记录。")

def require_config():
    if CLOUD_HOST.startswith("<") or CLOUD_PORT.startswith("<"):
        raise AssertionError("先在上面的配置格填好云端地址和端口")

def skip_if_done(hid, note=""):
    # 断点续学：已完成就返回 True，调用方应直接跳过
    if PROGRESS["handson"].get(hid):
        print(f"✅ {hid} 之前已通过（断点续学），本次跳过。{note}")
        return True
    return False
print("工具函数就绪。当前已通过：", PROGRESS)
""")

md("""### 实操 H0：连通测试（必做）

跑通三件事才算过：能 ssh 上去、能看到 GPU、项目目录在。""")

code("""if not skip_if_done("H0_connect"):
    require_config()
    r = run_remote("hostname; nvidia-smi -L; ls /root/hello-robot/env.sh && echo OK_ENV", timeout=60)
    assert "NVIDIA" in r.stdout, "没看到 GPU？检查实例状态"
    assert "OK_ENV" in r.stdout, "没找到 /root/hello-robot/env.sh，检查项目目录"
    handson_done("H0_connect")
""")

md("""### 测验 Q0：环境与铁律（单选 + 多选，答对才能继续）""")

code("""QUIZ = {}  # 题库（先初始化，后面各关继续往里加）
QUIZ["q0_env"] = {
    "type": "单选",
    "correct": ["B"],
    "hint": "回忆：env.sh 负责什么？HELLLO_ROBOT_KIT_ARGS 是什么？",
    "why": "env.sh 准备仿真运行需要的环境变量，不 source 直接跑会出各种怪问题。",
}
print("Q0-1（单选）在一个新的仿真终端里，第一件事应该是：")
print("A. 直接运行 /root/isaacsim/python.sh 跑示例")
print("B. cd /root/hello-robot && source env.sh")
print("C. 先重启 Isaac Sim")
print("D. 先 pip install ultralytics")
""")

code('ANSWER = "B"\nquiz("q0_env", ANSWER)')

code("""QUIZ["q0_plat"] = {
    "type": "多选",
    "correct": ["A", "C"],
    "hint": "云平台镜像和本地自部署的差别在哪？",
    "why": "云平台命令与本地教程命令不完全一样；GPUFree 镜像预装环境、ROS 和模型权重，开机即用。",
}
print("Q0-2（多选）关于 GPUFree 云平台，正确的说法是：")
print("A. 镜像里已预装 Isaac Sim、ROS、模型权重")
print("B. 命令和本地自部署教程完全一样，可以照抄")
print("C. 自带网页桌面可以看仿真画面")
print("D. 必须先在 Mac 本地装好 CUDA 才能用")
""")

code('ANSWER = ["A", "C"]\nquiz("q0_plat", ANSWER)')

# ============ 1 复习：身体 ============
md("""## 第 1 关（复习）：G2 的身体——底盘、机械臂、夹爪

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

code("""QUIZ["q1_dof"] = {
    "type": "单选",
    "correct": ["C"],
    "hint": "想想第 5 章：控制器的输入是几个数？",
    "why": "每条机械臂 7 个旋转关节，即 7 个自由度。",
}
print("Q1-1（单选）G2 每条机械臂有几个自由度？")
print("A. 4    B. 6    C. 7    D. 14")
""")

code('ANSWER = "C"\nquiz("q1_dof", ANSWER)')

code("""QUIZ["q1_fkik"] = {
    "type": "多选",
    "correct": ["A", "D"],
    "hint": "哪个方向是 FK？哪个方向是 IK？别把两个词记反。",
    "why": "FK 从关节角推末端位姿；IK 从末端目标反推关节角。",
}
print("Q1-2（多选）下列说法正确的是：")
print("A. 正运动学 FK：已知各关节角，求末端执行器位姿")
print("B. 正运动学 FK：已知末端位姿，求各关节角")
print("C. 逆运动学 IK：已知各关节角，求末端位姿")
print("D. 逆运动学 IK：已知末端目标位姿，求各关节角")
""")

code('ANSWER = ["A", "D"]\nquiz("q1_fkik", ANSWER)')

# ============ 2 复习：感知 ============
md("""## 第 2 关（复习）：感知——相机管"是什么"，雷达管"有多远"

两类传感器互补：**相机**被动看颜色和纹理，擅长语义（这是什么、在画面哪里），但单张图没有距离，像素到米要靠相机模型和深度；**激光雷达**主动打激光测飞行时间，给三维点云（XYZI），擅长几何（墙在哪、离多远），但分不清物体类别。G2 选 3D LiDAR，是因为高精度三维建图、远距离精确避障、全天候稳定这些需求下，它的空间分辨率和测距精度是毫米波和超声波比不了的。

传统 OpenCV 流水线（灰度→高斯滤波→Otsu 二值化→Canny 边缘→HSV 掩码→轮廓）规则清楚、可解释，但吃纹理和颜色；白墙房间里 Canny 和 HSV 几乎全空，这就是我们实跑看到的结果：

![opencv](media/recap2-opencv.jpg)

**YOLO** 是单阶段检测器：整张图一次前向直接回归框和类别。我们实跑的检测结果里，仓库纸箱被通用预训练权重误分成了 `suitcase`/`book`——框对了、类别错了，这就是"数据和场景不匹配"，也是后面为什么要自己采数据训检测器的原因。

![yolo](media/recap2-yolo.jpg)

**建图**：点云不能直接堆，因为里程计会漂移，绕一圈轨迹合不上、墙变两层。修法是回环检测（扫描描述子找老地方）→ ICP 配准 → 位姿图优化 → 重建地图。2D 占据栅格用 Bresenham 射线：激光沿途记自由、终点记占据，log-odds 累加，导出 PGM+YAML 给 Nav2。我们实跑 1560 帧、约 25 分钟，71 个关键帧、10 次回环：

![map2d](media/recap2-map2d.png)

![rviz](media/recap2-rviz.png)
""")

code("""QUIZ["q2_sensor"] = {
    "type": "单选",
    "correct": ["B"],
    "hint": "谁给语义，谁给几何？",
    "why": "相机管语义，激光雷达管几何。",
}
print("Q2-1（单选）想知道「这个物体是什么类别」，主要靠：")
print("A. 激光雷达    B. 相机    C. 超声波    D. 里程计")
""")

code('ANSWER = "B"\nquiz("q2_sensor", ANSWER)')

code("""QUIZ["q2_map"] = {
    "type": "多选",
    "correct": ["A", "C"],
    "hint": "射线沿途和终点分别记什么证据？",
    "why": "Bresenham 射线沿途格记自由，终点格记占据，log-odds 累加。",
}
print("Q2-2（多选）关于 2D 占据栅格建图，正确的是：")
print("A. 激光射线沿途经过的栅格更可能是自由空间")
print("B. 激光射线沿途经过的栅格更可能是占据")
print("C. 射线终点所在栅格更可能被占据")
print("D. 每个栅格只记录 0 或 1，不累计证据")
""")

code('ANSWER = ["A", "C"]\nquiz("q2_map", ANSWER)')

# ============ 3 复习：规划 ============
md("""## 第 3 关（复习）：规划——找路、磨平、加时间、闭环跟着走

**底盘规划**：全局 A* 在占据栅格上搜长期路线（加 octile 启发比 Dijkstra 快）；A* 的栅格折线不能直接跟踪，要经过视线捷径化 → Chaikin 平滑 → 等距重采样 → 航向生成；局部规划只管眼前 3 m 窗口，每 0.4 s 重算，动态障碍来了就局部绕行，绕完回全局线；跟踪控制器看前视点输出速度。全局慢、局部中、跟踪快，分层频率。我们实跑 83 s 到达，中途日志"检测到障碍，正在稳定绕行"：

![nav](media/recap3-nav-rviz.png)

**机械臂规划**：7 个关节按 0.1 rad 切格子是 2.4×10¹¹ 个格，栅格搜索直接维数灾难，所以换 RRT-Connect：随机撒点、碰撞检查合法的点和边就连进树，双树对长。找到的随机路径点距不均、直接发会忽快忽慢超限制，所以要捷径化、重采样、五次多项式时间参数化，优化完再整体复查碰撞；执行端逐关节闭环，误差 0.10 rad 内推进、0.10~0.38 等一帧、超 0.38 中止。我们实跑红色物块被夹起、黄色阻挡物未发生碰撞，最大跟踪误差 0.010 rad：

![arm](media/recap3-arm-rviz.png)

两边骨架是同一副：找路 → 优化 → 加时间 → 闭环跟踪 → 出错恢复，只是底盘在二维格子上搜、机械臂在七维空间里采样。
""")

code("""QUIZ["q3_layers"] = {
    "type": "多选",
    "correct": ["A", "B", "D"],
    "hint": "全局管长远方向，局部管眼前绕障，跟踪管速度输出。",
    "why": "三层分工不同、频率不同，合起来才是完整导航。",
}
print("Q3-1（多选）关于底盘导航分层，正确的是：")
print("A. 全局规划器在整张地图上生成长期参考路线")
print("B. 局部规划器只关注机器人附近的滚动窗口，处理动态障碍")
print("C. 局部规划器每次都重新做全图 A* 搜索")
print("D. 跟踪控制器根据误差输出速度指令 (vx, vy, ωz)")
""")

code('ANSWER = ["A", "B", "D"]\nquiz("q3_layers", ANSWER)')

code("""QUIZ["q3_rrt"] = {
    "type": "单选",
    "correct": ["C"],
    "hint": "七个关节切格子会怎样？",
    "why": "高维 C 空间栅格爆炸（维数灾难），采样规划不画完整地图。",
}
print("Q3-2（单选）机械臂规划为什么主要用 RRT-Connect 这类采样方法？")
print("A. 因为 A* 不能处理旋转关节")
print("B. 因为采样方法一定找到最短路径")
print("C. 因为七维关节空间做栅格搜索会维数爆炸")
print("D. 因为 RRT 不需要碰撞检查")
""")

code('ANSWER = "C"\nquiz("q3_rrt", ANSWER)')

# ============ 4 重点：VLM ============
md("""## 第 4 关（重点）：VLM 接入与 Prompt 工程（第 13 章）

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

code("""QUIZ["q4_autoreg"] = {
    "type": "单选",
    "correct": ["A"],
    "hint": "自回归模型按什么顺序生成？",
    "why": "逐步根据前文预测下一个 token。",
}
print("Q4-1（单选）自回归大语言模型的生成方式是：")
print("A. 根据已有 token 逐个预测下一个 token")
print("B. 一次性同时输出整句话")
print("C. 从数据库里检索完整答案")
print("D. 随机采样词语拼接")
""")

code('ANSWER = "A"\nquiz("q4_autoreg", ANSWER)')

code("""QUIZ["q4_prompt"] = {
    "type": "多选",
    "correct": ["A", "B", "D"],
    "hint": "模型输出可以直接当指令执行吗？",
    "why": "好 Prompt 要规定角色格式、喂外部事实，并由程序校验输出。",
}
print("Q4-2（多选）面向机器人的 Prompt 工程，正确的做法是：")
print("A. 系统提示词规定角色、输出格式和禁止事项")
print("B. 把检测摘要等外部事实提供给模型")
print("C. 模型输出直接下发给底盘执行，不需要校验")
print("D. 程序解析并校验模型输出，非法值拒绝执行")
""")

code('ANSWER = ["A", "B", "D"]\nquiz("q4_prompt", ANSWER)')

code("""QUIZ["q4_token"] = {
    "type": "单选",
    "correct": ["C"],
    "hint": "图像怎么变成模型能读的东西？",
    "why": "图像切 patch → 视觉编码器 → 视觉 token → 投影进语言模型。",
}
print("Q4-3（单选）多模态模型里「视觉 token」来自：")
print("A. 把图片文件名分词")
print("B. 把每个像素当做一个文字 token")
print("C. 图像切成 patch，经视觉编码器映射为视觉向量")
print("D. 直接把 JPEG 二进制喂给语言模型")
""")

code('ANSWER = "C"\nquiz("q4_token", ANSWER)')

md("""### 实操 H1：云端跑一次语义导航（第 13 章）

在云端跑一次 `demo_vlm_navigation.py`：机器人扫描找到候选目标，Qwen3-VL 选一个，Nav2 导航过去。默认指令是"请导航到红色物体"，你可以改成自己喜欢的。跑完验证：`vlm_decision.json` 能解析、目标颜色合法。整个过程约 2 分钟（模型加载要一会）。""")

code("""gate("q0_env", "q0_plat", "q4_autoreg", "q4_prompt", "q4_token")
os.makedirs("outputs_ch13", exist_ok=True)

INSTRUCTION = "请导航到红色物体"   # 可以改成 蓝色 / 黄色

if skip_if_done("H1_vlm_nav", "结果已存在 outputs_ch13/，直接看下一格"):
    pass
else:
    require_config()
    cmd = (
        f"cd {REMOTE_PROJECT} && source env.sh && "
        f"/root/isaacsim/python.sh code/code_chapter13/demo_vlm_navigation.py "
        f"--instruction \\"{INSTRUCTION}\\" "
        f"--vlm-model /root/gpufree-data/hello-robot/chapter13/Qwen3-VL-4B-Instruct "
        f"--yolo-model /root/gpufree-data/hello-robot/chapter13/yolov8l-world.pt "
        f"--vlm-python /root/hello-robot/.runtime/qwen3-vl/bin/python"
    )
    r = run_remote(cmd, timeout=600)
    assert "success=True" in r.stdout or "success': True" in r.stdout, "导航未成功？看上面的日志找原因"
    open("outputs_ch13/run.log", "w").write(r.stdout)
""")

code("""# 校验决策文件并取回观察板（断点：本地有结果直接用）
decision_path = "outputs_ch13/vlm_decision.json"
if os.path.exists(decision_path):
    decision = json.load(open(decision_path))
    print("读取本地结果（断点续学）：", decision)
else:
    r = run_remote("cat " + REMOTE_PROJECT + "/code/code_chapter13/outputs/vlm_decision.json", timeout=60, quiet=True)
    decision = json.loads(r.stdout)
    json.dump(decision, open(decision_path, "w"), ensure_ascii=False)
    print("VLM 决策：", decision)
assert decision["target"] in ("red", "blue", "yellow"), f"决策目标非法：{decision}"

if not os.path.exists("outputs_ch13/target_observation_board.jpg"):
    pull(REMOTE_PROJECT + "/code/code_chapter13/outputs/target_observation_board.jpg",
         "outputs_ch13/target_observation_board.jpg")
from IPython.display import Image as IPyImage, display
display(IPyImage("outputs_ch13/target_observation_board.jpg"))
handson_done("H1_vlm_nav")
""")

# ============ 5 重点：VLA ============
md("""## 第 5 关（重点）：VLA 模型部署（第 14 章）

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

code("""QUIZ["q5_vla"] = {
    "type": "单选",
    "correct": ["B"],
    "hint": "VLA 的 A 代表什么？输出从什么变成什么？",
    "why": "VLM 输出文字，VLA 输出机器人动作。",
}
print("Q5-1（单选）VLA 与 VLM 的核心区别是：")
print("A. VLA 只能处理图像，不能处理文字")
print("B. VLA 输出机器人动作，VLM 输出文本")
print("C. VLA 不需要视觉输入")
print("D. VLA 一定比 VLM 参数少")
""")

code('ANSWER = "B"\nquiz("q5_vla", ANSWER)')

code("""QUIZ["q5_pi0"] = {
    "type": "多选",
    "correct": ["A", "B", "D"],
    "hint": "π0 怎么解决「动作多解取平均」的问题？",
    "why": "π0 = VLM 主干 + 动作专家 + flow matching 一次生成动作块。",
}
print("Q5-2（多选）关于 π0 的结构，正确的是：")
print("A. 用预训练 VLM 处理图像和语言")
print("B. 另加动作专家生成连续动作块")
print("C. 把动作分箱成文字 token 逐个生成")
print("D. 用 flow matching 表达条件动作分布，避免两种抓法取平均")
""")

code('ANSWER = ["A", "B", "D"]\nquiz("q5_pi0", ANSWER)')

code("""QUIZ["q5_loop"] = {
    "type": "多选",
    "correct": ["A", "C"],
    "hint": "模型输出能直接播完吗？归一化能随便换吗？",
    "why": "动作块执行一段要重新观察重规划；归一化必须与 checkpoint 配套。",
}
print("Q5-3（多选）VLA 部署时正确的是：")
print("A. 模型输出的是候选动作块，执行一段后要重新观察和规划")
print("B. 归一化统计可以随意更换，不影响结果")
print("C. 关节限位裁剪和夹爪符号转换是执行前必须做的安全处理")
print("D. 行为克隆不存在分布偏移问题")
""")

code('ANSWER = ["A", "C"]\nquiz("q5_loop", ANSWER)')

md("""### 实操 H2：云端跑 π0.5 抓红块入盒（第 14 章）

分两步：先在云端起 π0.5 策略服务（监听 8000 端口），再跑推理客户端抓红块。首次运行模型要编译，可能要多等几分钟；看日志出现 `[完成]` 才算过。""")

code("""gate("q5_vla", "q5_pi0", "q5_loop")
import time

# 1) 在云端启动 π0.5 策略服务（后台保持）
server_cmd = ssh_cmd(
    "cd " + REMOTE_PROJECT + "/code/code_chapter14 && "
    "source ../../deployment/openpi_env.sh && "
    "export OPENPI_DATA_HOME=/root/gpufree-data/hello-robot/shared/openpi && "
    "openpi/.venv/bin/python serve_model.py --model finetuned "
    "--checkpoint /root/gpufree-data/hello-robot/chapter14/checkpoints/pi05_g2_color_blocks/color_blocks_lora_v1/9999 "
    "--port 8000 > /tmp/onramp_ch14_server.log 2>&1"
)
server_proc = subprocess.Popen(server_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("服务启动中（PID", server_proc.pid, "），等待 8000 端口监听...")
for _ in range(60):
    r = run_remote("ss -ltn | grep 8000 || true", timeout=30, quiet=True)
    if "8000" in r.stdout:
        break
    time.sleep(5)
else:
    raise RuntimeError("服务 5 分钟还没起来，看 /tmp/onramp_ch14_server.log")
print("服务已监听。")
""")

code("""# 2) 跑推理：只抓红块（首次编译较慢，耐心等日志）
os.makedirs("outputs_ch14", exist_ok=True)
if skip_if_done("H2_vla_pi05", "结果已存在 outputs_ch14/，直接进收尾格"):
    pass
else:
    cmd = (
        f"cd {REMOTE_PROJECT} && source env.sh && "
        f"/root/isaacsim/python.sh code/code_chapter14/run_inference.py "
        f"--host 127.0.0.1 --port 8000 --target-color red"
    )
    r = run_remote(cmd, timeout=1800)
    assert "[完成]" in r.stdout, "未完成？看上面的日志找原因（也可能达到最大重规划次数）"
    open("outputs_ch14/inference.log", "w").write(r.stdout)
""")

code("""# 3) 收尾：关掉云端服务，记录进度
try:
    server_proc.terminate()
except Exception:
    pass
run_remote("pkill -f 'serve_model[.]py' || true", timeout=30, quiet=True)
handson_done("H2_vla_pi05")
""")

# ============ 6 扩展：CANN ============
md("""## 第 6 关（扩展·类脑）：CANN 认知地图导航

这一关不用云端，在 notebook 里就能跑——它复现的是北京大学吴思老师组的**连续吸引子神经网络（CANN）路径积分**。

**CANN 是什么**：一群神经元靠"局部兴奋、全局抑制"连成一个环或一片，活动会自发聚成一个鼓包（bump），鼓包的位置编码"智能体在哪"。速度信号进来时，鼓包沿环/片平移，这就是路径积分（path integration）——大脑在 GPS 信号全无时也能知道自己走了多远。

**我们复现的结构**（Chu et al., NeurIPS 2025）：两条一维 band CANN 各自积分一个速度分量（x、y），外积成二维网格片解码二维位置。吴思组拆黑箱的发现是：band cells 才是速度积分的主力，grid cells 提供二维度量表征，两者是层级分工。

**为什么我们这个小实验里 CANN 没有"赢过"裸里程计**：闭合轨迹上，2% 的系统偏差自己抵消了，裸积分末端误差只有 0.08 m；CANN 的环量化（1 个神经元 ≈ 0.156 m）和相位取整反而带来抖动，平均误差 2.42 m。但加上**路标重观测校正**（类似回环）后，平均误差压到 1.57 m——CANN 的价值是**可校正、误差有界**，而不是单次积分精度。这正是第 8 章 DriftedOdometry + 回环那套结构的类脑版本。

**一个诊断点**：我们的解码用圆周均值，只有 bump 是单峰时才可靠；bump 散了或多峰时解码会乱跳，运行后可以从快照里看出来。
""")

code("""# —— 类脑 CANN 路径积分（本关核心代码，本地运行，无需云端）——
import numpy as np
from PIL import Image, ImageDraw
import os

os.makedirs("outputs_cann", exist_ok=True)
rng = np.random.default_rng(11)

W = H = 20
walls = set()
for x in range(W):
    walls.add((x, 0)); walls.add((x, H - 1))
for y in range(H):
    walls.add((0, y)); walls.add((W - 1, y))
for y in range(1, 14):
    if y != 7:
        walls.add((6, y))
for y in range(6, 19):
    if y != 12:
        walls.add((13, y))
for x in range(6, 14):
    if x != 10:
        walls.add((x, 6))
START = np.array([1.5, 1.5]); GOAL = np.array([18.5, 18.5])
LANDMARKS = [START.copy(), np.array([9.5, 7.5]), np.array([13.5, 12.5]), GOAL.copy()]

NR, SIG, A, B, TAU = 128, 4.0, 2.2, 0.35, 1.0
_idx = np.arange(NR)
_dij = np.minimum(np.abs(_idx[:, None] - _idx[None, :]), NR - np.abs(_idx[:, None] - _idx[None, :]))
Wexc = A * np.exp(-(_dij ** 2) / (2 * SIG ** 2))

def ring_step(u, phase, dt=0.1):
    fu = np.maximum(u, 0.0)
    u = u + (-u + (Wexc @ fu - B * fu.mean())) / TAU * dt
    u = np.maximum(u, 0.0)
    m = u.max()
    if m > 1.0:
        u = u / m
    if phase != 0.0:
        u = np.roll(u, int(round(phase)))
    return u

def bump1d(c, amp=1.0, sig=3.0):
    d = np.minimum(np.abs(_idx - c), NR - np.abs(_idx - c))
    return amp * np.exp(-(d ** 2) / (2 * sig ** 2))

def center1d(u):
    ang = 2 * np.pi * _idx / NR
    z = (u * np.exp(1j * ang)).sum() / (u.sum() + 1e-12)
    return (np.angle(z) % (2 * np.pi)) / (2 * np.pi) * NR

wp = [START, np.array([9.5, 7.5]), np.array([13.5, 12.5]), GOAL, START]
path = []
for a, b in zip(wp[:-1], wp[1:]):
    n = int(np.linalg.norm(b - a) / 0.05)
    path += [a + (b - a) * k / n for k in range(n)]
path = np.array(path)
steps = len(path); dt = 0.1
vel_true = np.vstack([np.diff(path, axis=0), [0, 0]]) / dt
vel_meas = vel_true * 1.02 + rng.normal(0, 0.02, vel_true.shape)   # 2% 系统偏差 + 噪声

GAIN = NR / W
# 可调旋钮：校正强度（1.0=硬重置到真值；0=不校正）与触发半径
CORR_STRENGTH = 1.0
LM_R = 0.9
ux, uy = bump1d(START[0] * GAIN), bump1d(START[1] * GAIN)
odo, hier, corr = [START.copy()], [START.copy()], [START.copy()]
acc_x = acc_y = 0.0
last_corr = {}
snapshots = {}
for k in range(steps):
    odo.append(odo[-1] + vel_meas[k] * dt)
    acc_x += vel_meas[k, 0] * dt * GAIN; acc_y += vel_meas[k, 1] * dt * GAIN
    sx, sy = int(round(acc_x)), int(round(acc_y))
    acc_x -= sx; acc_y -= sy
    ux, uy = ring_step(ux, sx, dt), ring_step(uy, sy, dt)
    px, py = center1d(ux) / GAIN, center1d(uy) / GAIN
    hier.append(np.array([px, py]))
    did = False
    for li, lm in enumerate(LANDMARKS):
        if np.linalg.norm(np.array([px, py]) - lm) < LM_R and k - last_corr.get(li, -1000) > 100:
            ux = CORR_STRENGTH * bump1d(lm[0] * GAIN) + (1 - CORR_STRENGTH) * ux
            uy = CORR_STRENGTH * bump1d(lm[1] * GAIN) + (1 - CORR_STRENGTH) * uy
            last_corr[li] = k; did = True
    corr.append(np.array([center1d(ux) / GAIN, center1d(uy) / GAIN]) if did
                else corr[-1] + vel_meas[k] * dt)
    if k in (steps // 4, steps // 2, 3 * steps // 4, steps - 1):
        snapshots[k] = np.outer(uy, ux)

odo, hier, corr = map(np.array, (odo, hier, corr))
err = lambda a: np.linalg.norm(a[1:] - path, axis=1)
e_odo, e_hier, e_corr = err(odo), err(hier), err(corr)
print(f"末端误差  裸里程计={e_odo[-1]:.2f}  CANN={e_hier[-1]:.2f}  CANN+校正={e_corr[-1]:.2f}")
print(f"平均误差  裸里程计={e_odo.mean():.2f}  CANN={e_hier.mean():.2f}  CANN+校正={e_corr.mean():.2f}")

# 回家任务
p = GOAL.copy(); home = [p.copy()]
u2x, u2y = bump1d(p[0] * GAIN), bump1d(p[1] * GAIN)
CELL = 28
for _ in range(1200):
    v = START - p
    d = np.linalg.norm(v)
    if d < 0.1:
        break
    v = v / (d + 1e-9) * min(0.5, d)
    nxt = p + v * dt
    if (int(nxt[0]), int(nxt[1])) in walls:
        cands = [p + np.array([v[1], -v[0]]) * dt, p + np.array([-v[1], v[0]]) * dt, p - v * dt]
        ok = [c for c in cands if (int(c[0]), int(c[1])) not in walls]
        nxt = min(ok, key=lambda c: np.linalg.norm(c - START)) if ok else p
    p = nxt
    u2x = ring_step(u2x, v[0] * dt * GAIN, dt)
    u2y = ring_step(u2y, v[1] * dt * GAIN, dt)
    home.append(p.copy())
home = np.array(home)
HOMING_OK = bool(np.linalg.norm(home[-1] - START) < 0.2)
print(f"回家任务：{'成功' if HOMING_OK else '失败'}，{len(home)} 步")

def base_img():
    img = Image.new("RGB", (W * CELL, H * CELL), (250, 250, 248))
    dr = ImageDraw.Draw(img)
    for (x, y) in walls:
        dr.rectangle([x * CELL, y * CELL, (x + 1) * CELL, (y + 1) * CELL], fill=(40, 40, 45))
    return img

def draw_path(dr, pts, color, width=3):
    for i in range(len(pts) - 1):
        dr.line([pts[i][0] * CELL, pts[i][1] * CELL, pts[i + 1][0] * CELL, pts[i + 1][1] * CELL],
                fill=color, width=width)

img = base_img(); dr = ImageDraw.Draw(img)
draw_path(dr, path, (60, 120, 220), 3)
draw_path(dr, odo, (150, 150, 150), 2)
draw_path(dr, hier, (220, 120, 60), 3)
draw_path(dr, corr, (60, 170, 90), 2)
for lm in LANDMARKS:
    dr.ellipse([lm[0] * CELL - 8, lm[1] * CELL - 8, lm[0] * CELL + 8, lm[1] * CELL + 8], outline=(200, 60, 60), width=2)
dr.text((4, H * CELL - 16), "blue=truth gray=odom orange=CANN green=+cue", fill=(60, 60, 60))
img.save("outputs_cann/traj.png")

scale = 4
imgs = []
for k in sorted(snapshots):
    u_k = snapshots[k]
    um = (u_k / (u_k.max() + 1e-9) * 255).astype(np.uint8)
    imgs.append(Image.fromarray(um).resize((NR * scale, NR * scale), Image.NEAREST))
sheet = Image.new("RGB", (NR * scale * 2 + 20, NR * scale * 2 + 46), "white")
sheet.paste(imgs[0], (0, 22)); sheet.paste(imgs[1], (NR * scale + 20, 22))
sheet.paste(imgs[2], (0, NR * scale + 42)); sheet.paste(imgs[3], (NR * scale + 20, NR * scale + 42))
sheet.save("outputs_cann/bump.png")

img = base_img(); dr = ImageDraw.Draw(img)
draw_path(dr, home, (200, 60, 60), 3)
img.save("outputs_cann/homing.png")
print("图已输出到 outputs_cann/")
""")

code("""# 看图：轨迹对比与 bump 快照
from IPython.display import Image as IPyImage, display
display(IPyImage("outputs_cann/traj.png"))
display(IPyImage("outputs_cann/bump.png"))
display(IPyImage("outputs_cann/homing.png"))
""")

md("""### 测验 Q6：CANN 与认知地图""")

code("""QUIZ["q6_cann"] = {
    "type": "多选",
    "correct": ["A", "C", "D"],
    "hint": "bump 编码什么？band 和 grid 谁管速度积分？",
    "why": "bump 位置编码位置；band 管速度积分，grid 提供二维度量；层级结构用更少神经元完成积分。",
}
print("Q6-1（多选）关于 CANN 与 band→grid 层级，正确的是：")
print("A. bump 的位置编码智能体的位置")
print("B. bump 的形状编码智能体的任务")
print("C. band cells 主要负责速度积分，grid cells 提供二维度量表征")
print("D. 两条一维环外积可以得到二维网格表征")
""")

code('ANSWER = ["A", "C", "D"]\nquiz("q6_cann", ANSWER)')

code("""QUIZ["q6_corr"] = {
    "type": "单选",
    "correct": ["B"],
    "hint": "想想这组实验里裸里程计为什么低。",
    "why": "CANN 的价值是可校正、误差有界，不是单次积分一定最准。",
}
print("Q6-2（单选）在我们的实验里，CANN 平均误差高于裸里程计，主要原因是：")
print("A. CANN 的原理是错的")
print("B. 闭合轨迹上裸积分的系统偏差互相抵消，而 CANN 的环量化和相位取整带来额外抖动")
print("C. 路标校正写反了")
print("D. 神经元数量太多")
""")

code('ANSWER = "B"\nquiz("q6_corr", ANSWER)')

md("""### 实操 H3：跑通路径积分与校正（本地，无需云端）

跑上面那格代码已经得到数字了。这格做验收：路标校正必须让平均误差下降，回家任务必须成功。想玩的话可以改 `CORR_STRENGTH`（0.5 就是软校正）或 `LM_R`（触发半径）再跑一遍，看数字怎么变——这就是认知地图的手感。""")

code("""gate("q6_cann", "q6_corr")
assert e_corr.mean() < e_hier.mean(), f"校正没有起效：{e_corr.mean():.2f} >= {e_hier.mean():.2f}"
assert HOMING_OK, "回家任务没成功"
print(f"验收通过：校正把平均误差从 {e_hier.mean():.2f} m 压到 {e_corr.mean():.2f} m，回家 {len(home)} 步成功")
handson_done("H3_cann_nav")
""")

# ============ 7 毕业 ============
md("""## 毕业自查（Mastery Checklist）

都点亮了才算真的学完了：

- [ ] 能在不看笔记的情况下说清：env.sh 为什么必须先 source；
- [ ] FK / IK 各是什么方向；
- [ ] 相机和激光雷达各管什么，G2 为什么选 3D LiDAR；
- [ ] 全局规划、局部规划、轨迹跟踪各管什么，频率谁快谁慢；
- [ ] 机械臂为什么用采样规划而不是栅格搜索；
- [ ] 自回归生成、视觉 token 是怎么来的；
- [ ] 好 Prompt 四件套：系统提示、用户指令、外部事实、解析校验；
- [ ] VLA 与 VLM 的区别，行为克隆的两个坑（多解、分布偏移）；
- [ ] π0 的三件套：VLM 主干、动作专家、flow matching；
- [ ] 闭环执行为什么要重规划、为什么要做限位和夹爪转换；
- [ ] CANN 的 bump 编码什么，band 与 grid 怎么分工；
- [ ] 为什么 CANN 的价值是"可校正、误差有界"而不是单次积分最准。

**下一步**：第 15 章（经验驱动的 VLA 强化学习微调）、第 16 章（潜在动作世界模型）。把这份 notebook 推给同样在学的同学也行——他们只需要一台 GPUFree 实例和这份文件。
""")

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.9"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

with open("hello-robot-onramp.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("已生成 hello-robot-onramp.ipynb，共", len(cells), "个单元格")
