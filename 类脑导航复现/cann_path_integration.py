#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
复现北京大学吴思组连续吸引子神经网络（CANN）路径积分与导航

采用 Chu, Wu, Burgess, Ji & Wu (NeurIPS 2025) 的层级结构：
两条一维 band CANN（x、y 分量各一条环吸引子）作为上游，
驱动下游二维网格（两环外积构成的 grid sheet）完成二维路径积分。
每条环的动力学是 WAW（Wu-Amari-Wong）连续吸引子：
局部兴奋 + 全局抑制使活动聚成 bump，速度驱动让 bump 沿环平移
（工程上用相位推进近似，连续极限下等价于权重按速度方向偏移）。

对照实验（带噪速度，含 2% 系统偏差）：
- 裸里程计（naive 积分，会累积偏差）
- band 层级 CANN（一维环×2 外积成二维）
- CANN + 路标校正（靠近路标时给强输入，把 bump 拉回真值）
最后执行回家任务：用校正后的解码位置做比例控制回到起点。
"""
import numpy as np
from PIL import Image, ImageDraw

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
START = np.array([1.5, 1.5])
GOAL = np.array([18.5, 18.5])
LANDMARKS = [np.array([1.5, 1.5]), np.array([9.5, 7.5]), np.array([13.5, 12.5]), np.array([18.5, 18.5])]
CELL = 28

NR = 128
SIG = 4.0
A, B, TAU = 2.2, 0.35, 1.0
_idx = np.arange(NR)
_dij = np.minimum(np.abs(_idx[:, None] - _idx[None, :]), NR - np.abs(_idx[:, None] - _idx[None, :]))
Wexc = A * np.exp(-(_dij ** 2) / (2 * SIG ** 2))

def ring_step(u, I_ext, phase, dt=0.1):
    fu = np.maximum(u, 0.0)
    inp = Wexc @ fu - B * fu.mean()
    u = u + (-u + inp + I_ext) / TAU * dt
    u = np.maximum(u, 0.0)
    m = u.max()
    if m > 1.0:
        u = u / m
    if phase != 0.0:
        u = np.roll(u, int(round(phase)))
    if u.sum() <= 1e-9:
        u = np.exp(-((_idx - NR // 2) ** 2) / (2 * 3.0 ** 2))
    return u

def bump1d(center, amp=1.0, sig=3.0):
    d = np.minimum(np.abs(_idx - center), NR - np.abs(_idx - center))
    return amp * np.exp(-(d ** 2) / (2 * sig ** 2))

def center1d(u):
    ang = 2 * np.pi * _idx / NR
    z = (u * np.exp(1j * ang)).sum() / (u.sum() + 1e-12)
    return (np.angle(z) % (2 * np.pi)) / (2 * np.pi) * NR

wp = [START, np.array([9.5, 7.5]), np.array([13.5, 12.5]), GOAL, START]
path = []
for a, b in zip(wp[:-1], wp[1:]):
    n = int(np.linalg.norm(b - a) / 0.05)
    for k in range(n):
        path.append(a + (b - a) * k / n)
path = np.array(path)
steps = len(path)
dt = 0.1
vel_true = np.vstack([np.diff(path, axis=0), [0, 0]]) / dt
vel_meas = vel_true * 1.02 + rng.normal(0, 0.02, vel_true.shape)

GAIN = NR / W

ux = bump1d(START[0] * GAIN)
uy = bump1d(START[1] * GAIN)
odo = [START.copy()]
hier = [START.copy()]
corr = [START.copy()]
snapshots = {}
LM_R = 0.9
last_corr = {}

acc_x = acc_y = 0.0
for k in range(steps):
    odo.append(odo[-1] + vel_meas[k] * dt)
    acc_x += vel_meas[k, 0] * dt * GAIN
    acc_y += vel_meas[k, 1] * dt * GAIN
    sx, sy = int(round(acc_x)), int(round(acc_y))
    acc_x -= sx; acc_y -= sy
    ux = ring_step(ux, 0.0, sx, dt)
    uy = ring_step(uy, 0.0, sy, dt)
    px, py = center1d(ux) / GAIN, center1d(uy) / GAIN
    hier.append(np.array([px, py]))
    did = False
    for li, lm in enumerate(LANDMARKS):
        # 路标重观测（类似回环）：距上次校正超过 100 步才允许再次触发
        if np.linalg.norm(np.array([px, py]) - lm) < LM_R and k - last_corr.get(li, -1000) > 100:
            ux = bump1d(lm[0] * GAIN)
            uy = bump1d(lm[1] * GAIN)
            last_corr[li] = k
            did = True
    if did:
        corr.append(np.array([center1d(ux) / GAIN, center1d(uy) / GAIN]))
    else:
        corr.append(corr[-1] + vel_meas[k] * dt)
    if k in (steps // 4, steps // 2, 3 * steps // 4, steps - 1):
        snapshots[k] = np.outer(uy, ux)

odo = np.array(odo); hier = np.array(hier); corr = np.array(corr)
err_odo = np.linalg.norm(odo[1:] - path, axis=1)
err_hier = np.linalg.norm(hier[1:] - path, axis=1)
err_corr = np.linalg.norm(corr[1:] - path, axis=1)
print(f"末端误差  裸里程计={err_odo[-1]:.2f}  band层级CANN={err_hier[-1]:.2f}  CANN+校正={err_corr[-1]:.2f}")
print(f"全程平均误差  裸里程计={err_odo.mean():.2f}  band层级CANN={err_hier.mean():.2f}  CANN+校正={err_corr.mean():.2f}")

p = GOAL.copy(); home = [p.copy()]
u2x = bump1d(p[0] * GAIN); u2y = bump1d(p[1] * GAIN)
for _ in range(1200):
    tgt = START
    v = tgt - p
    d = np.linalg.norm(v)
    if d < 0.1:
        break
    v = v / (d + 1e-9) * min(0.5, d)
    nxt = p + v * dt
    if (int(nxt[0]), int(nxt[1])) in walls:
        c1 = p + np.array([v[1], -v[0]]) * dt
        c2 = p + np.array([-v[1], v[0]]) * dt
        c3 = p - v * dt
        opts = [c for c in (c1, c2, c3) if (int(c[0]), int(c[1])) not in walls]
        nxt = min(opts, key=lambda c: np.linalg.norm(c - tgt)) if opts else p
    p = nxt
    u2x = ring_step(u2x, 0.0, v[0] * dt * GAIN, dt)
    u2y = ring_step(u2y, 0.0, v[1] * dt * GAIN, dt)
    home.append(p.copy())
home = np.array(home)
homing_ok = np.linalg.norm(home[-1] - START) < 0.2
print(f"回家任务：{'成功' if homing_ok else '失败'}，{len(home)} 步")

import os
os.makedirs("figures_cann", exist_ok=True)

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
dr.text((6, 4), "S", fill=(60, 120, 220))
dr.text((4, H * CELL - 16), "blue=truth gray=odom orange=band-CANN green=+cue", fill=(60, 60, 60))
img.save("figures_cann/traj_compare.png")

Wc, Hc = 720, 260
img = Image.new("RGB", (Wc, Hc), "white"); dr = ImageDraw.Draw(img)
dr.line([(30, Hc - 30), (Wc - 10, Hc - 30)], fill=(180, 180, 180))
dr.line([(30, 10), (30, Hc - 30)], fill=(180, 180, 180))
mx = max(err_odo.max(), err_hier.max()) * 1.05
for arr, color in [(err_odo, (150, 150, 150)), (err_hier, (220, 120, 60)), (err_corr, (60, 170, 90))]:
    pts = [(30 + i / (len(arr) - 1) * (Wc - 50), (Hc - 30) - v / mx * (Hc - 50)) for i, v in enumerate(arr)]
    dr.line(pts, fill=color, width=2)
dr.text((36, 12), "gray=odom orange=band-CANN green=+cue", fill=(60, 60, 60))
img.save("figures_cann/error_curve.png")

scale = 4
imgs = []
for k in sorted(snapshots):
    u_k = snapshots[k]
    um = (u_k / (u_k.max() + 1e-9) * 255).astype(np.uint8)
    im = Image.fromarray(um).resize((NR * scale, NR * scale), Image.NEAREST)
    imgs.append(im)
Wg, Hg = NR * scale, NR * scale
sheet = Image.new("RGB", (Wg * 2 + 20, Hg * 2 + 46), "white")
sheet.paste(imgs[0], (0, 22)); sheet.paste(imgs[1], (Wg + 20, 22))
sheet.paste(imgs[2], (0, Hg + 42)); sheet.paste(imgs[3], (Wg + 20, Hg + 42))
dr = ImageDraw.Draw(sheet)
for i, k in enumerate(sorted(snapshots)):
    dr.text(((i % 2) * (Wg + 20) + 2, (i // 2) * (Hg + 20) + 4), f"t={k * dt:.0f}s", fill=(60, 60, 60))
sheet.save("figures_cann/bump_snapshots.png")

img = base_img(); dr = ImageDraw.Draw(img)
draw_path(dr, home, (200, 60, 60), 3)
dr.ellipse([START[0] * CELL - 9, START[1] * CELL - 9, START[0] * CELL + 9, START[1] * CELL + 9], fill=(60, 160, 90))
dr.text((6, 4), "S", fill="white")
dr.text((4, H * CELL - 16), "homing with band-CANN decoded position", fill=(60, 60, 60))
img.save("figures_cann/homing.png")
print("图已输出到 figures_cann/")
