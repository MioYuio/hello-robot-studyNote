#!/usr/bin/env bash
# 将此文件上传或复制到远端后执行；只读检查，不安装、不启动服务。
set -u
ISAAC_DIR="${1:-/root/isaacsim}"
PROJECT_DIR="${2:-/root/hello-robot}"

printf '\n== 系统 ==\n'
uname -a
if [ -r /etc/os-release ]; then . /etc/os-release; printf '发行版: %s\n' "$PRETTY_NAME"; fi

printf '\n== GPU（Isaac 仅在远端运行） ==\n'
if command -v nvidia-smi >/dev/null 2>&1; then
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
    printf 'NVENC 编码器检查: '
    if /sbin/ldconfig -p 2>/dev/null | grep -q 'libnvidia-encode.so'; then
        printf '发现 libnvidia-encode；仍需在 GPU 支持矩阵确认 NVENC。\n'
    else
        printf '未发现 libnvidia-encode，WebRTC 可能不可用。\n'
    fi
else
    printf '未找到 nvidia-smi；请先确认远端 NVIDIA 驱动。\n'
fi

printf '\n== 课程路径 ==\n'
for path in "$ISAAC_DIR/python.sh" "$ISAAC_DIR/isaac-sim.sh" "$ISAAC_DIR/isaac-sim.streaming.sh" \
            "$PROJECT_DIR/env.sh" "$PROJECT_DIR/使用指南.md" \
            "$PROJECT_DIR/code/assets/robot/G2_omnipicker/robot.usda" \
            "$PROJECT_DIR/code/assets/background/room/room_1/background.usda"; do
    if [ -e "$path" ]; then printf '[OK] %s\n' "$path"; else printf '[缺少] %s\n' "$path"; fi
done

printf '\n== ROS ==\n'
if [ -r /opt/ros/humble/setup.bash ]; then printf '[OK] ROS 2 Humble\n'; else printf '[提示] 未发现 /opt/ros/humble/setup.bash\n'; fi

printf '\n== 网络（仅查询，不改防火墙） ==\n'
if command -v ss >/dev/null 2>&1; then
    ss -ltnup 2>/dev/null | grep -E ':(47998|49100)\b' || printf '47998/49100 尚未监听；启动串流服务后再检查。\n'
else
    printf '无 ss 命令，跳过端口检查。\n'
fi
printf '\n注意：课程云镜像优先遵循其中的 使用指南.md，勿混用本地教程命令。\n'
