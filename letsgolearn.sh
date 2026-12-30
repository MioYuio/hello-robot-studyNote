#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
notebook="hello-robot-onramp/hello-robot-onramp.ipynb"
if [[ ! -f "$notebook" ]]; then
    printf '找不到课程 Notebook %s。请从完整学习仓库运行脚本。\n' "$notebook" >&2
    exit 1
fi
bash ./setup.sh
venv_dir="${HELLO_G2_VENV_DIR:-类脑导航复现/.venv}"
export JUPYTER_PREFER_ENV_PATH=1
venv_python="$venv_dir/bin/python"
JUPYTERLAB_DIR="$("$venv_python" - <<'PYCODE'
from pathlib import Path
import sys

from jupyterlab.commands import get_app_dir

# An existing venv may inherit JupyterLab from its base installation.
for directory in (Path(get_app_dir()), Path(sys.base_prefix) / "share" / "jupyter" / "lab"):
    if (directory / "static" / "index.html").is_file():
        print(directory)
        break
else:
    sys.exit("当前环境缺少 JupyterLab 网页资源。可用 HELLO_G2_VENV_DIR 新建课程环境。")
PYCODE
)"
export JUPYTERLAB_DIR
exec "$venv_python" -m jupyterlab \
    --ServerApp.ip=127.0.0.1 \
    --ServerApp.root_dir="$PWD" \
    --LabApp.default_url="/lab/tree/$notebook" \
    "$@"
