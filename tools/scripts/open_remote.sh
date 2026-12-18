#!/bin/zsh
# 在 Mac 上用 VS Code Remote-SSH 打开远端项目。
set -eu

CODE="/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"
REMOTE_HOST="${1:-hello-robot}"
REMOTE_PROJECT="${HELLO_ROBOT_REMOTE_DIR:-/root/hello-robot}"

[[ -x "$CODE" ]] || { print -u2 "未找到 VS Code：$CODE"; exit 1; }
if ! /usr/bin/grep -Eq "^[[:space:]]*Host[[:space:]]+([^#]*[[:space:]])?${REMOTE_HOST}([[:space:]]|$)" "$HOME/.ssh/config" 2>/dev/null; then
    print -u2 "没有在 ~/.ssh/config 找到 Host $REMOTE_HOST。"
    print -u2 "参考 tools/ssh-config.example 自行添加，勿把地址或密钥写入本仓库。"
    exit 1
fi

print "将以 Remote-SSH 打开 $REMOTE_HOST:$REMOTE_PROJECT"
print "首次连接需要验证主机指纹，并按提示输入认证信息。"
exec "$CODE" --remote "ssh-remote+$REMOTE_HOST" "$REMOTE_PROJECT"
