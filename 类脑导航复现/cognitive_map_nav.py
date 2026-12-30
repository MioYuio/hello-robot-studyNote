#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
类脑导航复现：位置细胞 + 后继表征（Successor Representation, SR）+ 多巴胺式 RPE 门控

脑科学依据（写进报告的出处）：
- Stachenfeld, Botvinick & Gershman, "The hippocampus as a predictive map", Nat. Neurosci. 2017
- Battaglia 等关于 place cell 的预测性表征综述
- 网格细胞做路径积分、位置细胞做地标锚定：把位置细胞活动 φ(s) 当作状态特征，
  用 TD 学习后继表征价值 V(s)=w·φ(s)，多巴胺式 RPE 同时门控价值学习与探索率。

本脚本在 20x20 迷宫里：
1) 位置细胞 = 每个格点一个高斯感受野；
2) SR 价值 = w·φ(s)，RPE δ = R + γV(s') − V(s) 驱动更新（多巴胺样）；
3) 探索阶段 ε 由平均 |δ| 调制（"多巴胺高→敢探索"）；
4) 学习完成后从起点走到终点，输出地图、V 热图、策略箭头和回合奖励曲线。
纯 numpy + PIL，本地学习级小脚本即可运行；也可原样拷到课程云端主机执行。
"""
import numpy as np
from PIL import Image, ImageDraw

rng = np.random.default_rng(7)

# ---------------- 迷宫 ----------------
W = H = 20
walls = set()
for x in range(W):
    walls.add((x, 0)); walls.add((x, H - 1))
for y in range(H):
    walls.add((0, y)); walls.add((W - 1, y))
# 内部障碍（三堵带缺口的墙）
for y in range(1, 14):
    if y != 7:
        walls.add((6, y))
for y in range(6, 19):
    if y != 12:
        walls.add((13, y))
for x in range(6, 14):
    if x != 10:
        walls.add((x, 6))

START, GOAL = (1, 1), (18, 18)
ACTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]

free = [(x, y) for x in range(W) for y in range(H) if (x, y) not in walls]
idx = {s: i for i, s in enumerate(free)}
N = len(free)

# 位置细胞：每个自由格一个感受野中心，高斯调谐
centers = np.array(free, dtype=float)
def place_activity(s):
    d = centers - np.array(s, dtype=float)
    a = np.exp(-(d ** 2).sum(axis=1) / (2 * 1.5 ** 2))
    return a / (a.sum() + 1e-12)

def neighbors(s):
    for dx, dy in ACTIONS:
        t = (s[0] + dx, s[1] + dy)
        if t in idx:
            yield t

# ---------------- SR 价值学习（TD + 多巴胺式门控） ----------------
gamma, alpha, lam = 0.95, 0.1, 0.6
w = np.zeros(N)                      # SR 权重（位置细胞→价值）
episodes = 220
max_steps = 400
rewards_hist = []
for ep in range(episodes):
    s = START
    e = np.zeros(N)                  # 资格迹（eligibility trace）
    total_R = 0.0
    recent_d = []
    for step in range(max_steps):
        # ε 由近期 |RPE| 调制：多巴胺样"惊喜高→多探索"
        eps = min(0.6, 0.05 + 2.0 * (np.mean(recent_d) if recent_d else 0.05))
        a_place = place_activity(s)
        if rng.random() < eps:
            ns = list(neighbors(s)); t = ns[rng.integers(len(ns))]
        else:
            cand = [(float(w @ place_activity(t2)), t2) for t2 in neighbors(s)]
            t = max(cand, key=lambda z: z[0])[1]
        R = 1.0 if t == GOAL else -0.005
        d = R + gamma * (w @ place_activity(t)) - (w @ a_place)   # RPE
        e = gamma * lam * e + a_place
        w += alpha * d * e
        recent_d.append(abs(d)); recent_d = recent_d[-50:]
        total_R += R
        s = t
        if s == GOAL:
            break
    rewards_hist.append(total_R)

# 策略与 V 图
V = np.full((H, W), np.nan)
pi_arrow = {}
for (x, y) in free:
    V[y, x] = float(w @ place_activity((x, y)))
for s in free:
    cand = [(float(w @ place_activity(t)), t) for t in neighbors(s)]
    b = max(cand, key=lambda z: z[0])[1]
    pi_arrow[s] = (b[0] - s[0], b[1] - s[1])

# 学完后从起点走到终点的贪心轨迹
traj = [START]; s = START
for _ in range(200):
    cand = [(float(w @ place_activity(t)), t) for t in neighbors(s)]
    s = max(cand, key=lambda z: z[0])[1]
    traj.append(s)
    if s == GOAL:
        break
success = traj[-1] == GOAL

# ---------------- 画图（PIL） ----------------
CELL = 28
import os
os.makedirs("figures", exist_ok=True)

def base_img():
    img = Image.new("RGB", (W * CELL, H * CELL), (250, 250, 248))
    dr = ImageDraw.Draw(img)
    for (x, y) in walls:
        dr.rectangle([x * CELL, y * CELL, (x + 1) * CELL, (y + 1) * CELL], fill=(40, 40, 45))
    return img

def dot(dr, s, color, r=9):
    x, y = s
    dr.ellipse([x * CELL + CELL / 2 - r, y * CELL + CELL / 2 - r,
                x * CELL + CELL / 2 + r, y * CELL + CELL / 2 + r], fill=color)

# 1) 迷宫
img = base_img(); dr = ImageDraw.Draw(img)
dot(dr, START, (60, 160, 90)); dot(dr, GOAL, (200, 60, 60))
dr.text((6, 4), "S", fill="white"); dr.text((GOAL[0] * CELL + 6, GOAL[1] * CELL + 4), "G", fill="white")
img.save("figures/maze.png")

# 2) V 热图（蓝低红高）
vmin, vmax = np.nanmin(V), np.nanmax(V)
img = base_img(); dr = ImageDraw.Draw(img)
for (x, y) in free:
    t = (V[y, x] - vmin) / (vmax - vmin + 1e-9)
    c = (int(40 + 215 * t), int(80 + 40 * (1 - t)), int(220 - 180 * t))
    dr.rectangle([x * CELL, y * CELL, (x + 1) * CELL, (y + 1) * CELL], fill=c)
dot(dr, START, (60, 160, 90)); dot(dr, GOAL, (255, 255, 255))
img.save("figures/value_heatmap.png")

# 3) 策略箭头 + 轨迹
img = base_img(); dr = ImageDraw.Draw(img)
for s, (dx, dy) in pi_arrow.items():
    x0, y0 = s[0] * CELL + CELL / 2, s[1] * CELL + CELL / 2
    x1, y1 = x0 + dx * CELL * 0.35, y0 + dy * CELL * 0.35
    dr.line([x0, y0, x1, y1], fill=(90, 90, 200), width=2)
for i in range(len(traj) - 1):
    x0 = traj[i][0] * CELL + CELL / 2; y0 = traj[i][1] * CELL + CELL / 2
    x1 = traj[i + 1][0] * CELL + CELL / 2; y1 = traj[i + 1][1] * CELL + CELL / 2
    dr.line([x0, y0, x1, y1], fill=(220, 60, 60), width=4)
dot(dr, START, (60, 160, 90)); dot(dr, GOAL, (200, 60, 60))
img.save("figures/policy_traj.png")

# 4) 回合奖励曲线
Wc, Hc = 560, 220
img = Image.new("RGB", (Wc, Hc), "white"); dr = ImageDraw.Draw(img)
arr = np.array(rewards_hist)
smooth = np.convolve(arr, np.ones(10) / 10, mode="valid")
mn, mx = smooth.min(), smooth.max()
dr.line([(0, Hc - 10), (Wc, Hc - 10)], fill=(180, 180, 180))
dr.line([(0, 10), (0, Hc - 10)], fill=(180, 180, 180))
pts = []
for i, v in enumerate(smooth):
    x = 20 + i / (len(smooth) - 1) * (Wc - 40)
    y = (Hc - 20) - (v - mn) / (mx - mn + 1e-9) * (Hc - 50)
    pts.append((x, y))
dr.line(pts, fill=(60, 120, 200), width=2)
dr.text((10, 4), "episode return (smoothed)", fill=(60, 60, 60))
img.save("figures/reward_curve.png")

print(f"学习完成：episodes={episodes}, 贪心轨迹 {len(traj)} 步, success={success}")
print(f"最终 |RPE| 均值 {np.mean(recent_d):.4f}")
