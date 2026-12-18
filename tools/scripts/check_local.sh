#!/bin/zsh
# 只检查本机工具；不连接远端、不运行仿真。
set -u

print_section() { print -r -- "\n== $1 =="; }
check_command() {
    local label="$1" path="$2"
    if [[ -x "$path" ]]; then
        print -r -- "[OK] $label: $path"
        return 0
    fi
    print -r -- "[缺少] $label"
    return 1
}

print_section "Mac"
print -r -- "架构: $(uname -m)"
print -r -- "系统: $(sw_vers -productVersion)"

exit_code=0
print_section "开发与连接"
check_command "VS Code" "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code" || exit_code=1
check_command "OpenSSH" "$(command -v ssh)" || exit_code=1
if [[ -x "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code" ]]; then
    local code="/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"
    for extension in ms-vscode-remote.remote-ssh ms-python.python ms-python.debugpy nvidia.isaacsim-vscode-edition; do
        if "$code" --list-extensions | /usr/bin/grep -Fxi "$extension" >/dev/null; then
            print -r -- "[OK] VS Code 扩展: $extension"
        else
            print -r -- "[缺少] VS Code 扩展: $extension"
            exit_code=1
        fi
    done
fi

print_section "Isaac 画面客户端"
if [[ -d "/Applications/Isaac Sim WebRTC Streaming Client.app" ]]; then
    print -r -- "[OK] 已安装 Isaac Sim WebRTC Streaming Client"
    /usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' \
        "/Applications/Isaac Sim WebRTC Streaming Client.app/Contents/Info.plist" 2>/dev/null || true
else
    print -r -- "[提示] 尚未安装客户端；可运行 tools/scripts/install_webrtc_client.sh"
fi
print -r -- "[边界] Mac 不需要 NVIDIA GPU、Isaac Sim 或 ROS；这些由远端提供。"

print_section "下一步"
print -r -- "1. 阅读 tools/本地远程开发指南.md"
print -r -- "2. 配置自己的 ~/.ssh/config，再运行 tools/scripts/open_remote.sh"
exit "$exit_code"
