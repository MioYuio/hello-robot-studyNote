#!/bin/zsh
# 只安装官方 Mac 客户端，不安装 Isaac Sim 本体、不启动远端服务。
set -eu

TOOLS_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="1.1.5"
ARCH="$(uname -m)"
case "$ARCH" in
    arm64) PACKAGE_ARCH="arm64" ;;
    x86_64) PACKAGE_ARCH="x64" ;;
    *) print -u2 "不支持的 Mac 架构：$ARCH"; exit 1 ;;
esac
DMG="$TOOLS_DIR/downloads/isaacsim-webrtc-streaming-client-$VERSION-macos-$PACKAGE_ARCH.dmg"
URL="https://downloads.isaacsim.nvidia.com/isaacsim-webrtc-streaming-client-$VERSION-macos-$PACKAGE_ARCH.dmg"
APP="/Applications/Isaac Sim WebRTC Streaming Client.app"

if [[ -d "$APP" ]]; then
    print "已存在 $APP；为保留现有版本，不覆盖安装。"
    exit 0
fi
if [[ ! -f "$DMG" ]]; then
    print "客户端约 215 MiB，仅从 NVIDIA 官方地址下载。"
    /usr/bin/curl --fail --location --output "$DMG" "$URL"
fi

MOUNT_DIR="$TOOLS_DIR/mounts/webrtc-$VERSION-$PACKAGE_ARCH"
mkdir -p "$MOUNT_DIR"
if ! /usr/bin/hdiutil attach -nobrowse -readonly -mountpoint "$MOUNT_DIR" "$DMG"; then
    print -u2 "DMG 挂载失败，未安装任何应用。"
    exit 1
fi

detach() { /usr/bin/hdiutil detach "$MOUNT_DIR" >/dev/null 2>&1 || true; }
trap detach EXIT INT TERM
[[ -d "$MOUNT_DIR/Isaac Sim WebRTC Streaming Client.app" ]] || {
    print -u2 "挂载目录没有预期应用，未复制文件。"
    exit 1
}

/usr/bin/ditto "$MOUNT_DIR/Isaac Sim WebRTC Streaming Client.app" "$APP"
print "已安装到 $APP"
print "启动前请阅读 tools/本地远程开发指南.md；需先准备远端 Isaac Sim。"
/usr/bin/open -a "$APP"
