#!/bin/zsh
# 启动 Mac 原生客户端；连接地址在应用内手动填写，不保存凭据。
set -eu
APP="/Applications/Isaac Sim WebRTC Streaming Client.app"
if [[ ! -d "$APP" ]]; then
    print -u2 "未安装 WebRTC 客户端。先运行 tools/scripts/install_webrtc_client.sh"
    exit 1
fi
exec /usr/bin/open -a "$APP"
