# Hello-Robot 学习随笔

> Datawhale 组织的 hello-robot 学习随笔。

教程仓库：[datawhalechina/hello-robot](https://github.com/datawhalechina/hello-robot) ｜ 在线文档：[datawhalechina.github.io/hello-robot](https://datawhalechina.github.io/hello-robot)

本仓库记录跟随 Hello-Robot 教程学习 G2 机器人的打卡笔记。

## 学习笔记

- [第一次打卡心得](./第一次打卡心得.md)：第 4–6 章，底盘、机械臂、夹爪与 FK/IK 入门
- [第二次打卡心得](./第二次打卡心得.md)：第 7–8 章视觉感知与雷达建图，扩展第 9 章视觉引导抓取
- [第三次打卡心得](./第三次打卡心得.md)：第 10–11 章底盘与机械臂规划，扩展第 12 章全场景移动操作
- [第四次打卡心得](./第四次打卡心得.md)：第 13–14 章 VLM 接入与 VLA 部署（π0.5 抓放入盒）
- [第五次打卡心得](./第五次打卡心得.md)：第 15–16 章 VLA 强化微调与潜在动作世界模型，附类脑导航复现与 JEPA 类脑实现调研

## 互动入门课

在仓库根目录运行 `./letsgolearn.sh`，首次会自动安装依赖，并在浏览器打开 Notebook。只准备环境时运行 `./setup.sh`。[课程配置与使用指南](./课程使用指南.md)

- [Hello-Robot Onramp（Jupyter Notebook）](./hello-robot-onramp/hello-robot-onramp.ipynb) · 8 关图解、测验与断点续学。可先跑本地类脑实操，GPUFree 提供语义导航与抓放验收。
- [Hello G2 类脑控制教程](./类脑导航复现/G2类脑控制教程.md) · 从定位、主动感知到抓取适应、任务选择和动作后果预测。含输入输出说明、对照图与本地脚本。

## 经验沉淀

- [用 WorkBuddy 伴我学 Hello-Robot 的经验沉淀](./用WorkBuddy伴我学Hello-Robot的经验沉淀.md)：Mac + Agent + 云端 GPUFree 的学法、铁律、隐私边界与踩坑清单
- [JEPA 类脑实现调研](./JEPA类脑实现调研.md)：JEPA 家族、机器人/导航世界模型与认知地图的关系（学习总结选 3）
- [类脑导航复现](./类脑导航复现/README.md)：位置细胞 + 后继表征 + 多巴胺式 RPE 门控的迷宫导航（加分项 1）
  - [CANN 复现（吴思组）与 G2 可行性评估](./类脑导航复现/CANN复现与G2可行性.md)：band→grid 层级连续吸引子路径积分 + 路标重观测校正

## 开发环境

- [Mac + 远端 Ubuntu / Isaac Sim 本地准备](./tools/本地远程开发指南.md)
