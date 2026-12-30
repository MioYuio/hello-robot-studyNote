#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
venv_dir="${HELLO_G2_VENV_DIR:-类脑导航复现/.venv}"
venv_python="$venv_dir/bin/python"

check_python_version() {
    "$1" -c 'import sys
if sys.version_info < (3, 10):
    sys.exit("课程需要 Python 3.10 及以上。可用 HELLO_G2_PYTHON 指定解释器，已有环境可用 HELLO_G2_VENV_DIR 另建。")'
}

if [[ ! -x "$venv_python" ]]; then
    if [[ -e "$venv_dir" || -L "$venv_dir" ]]; then
        printf '环境 %s 已存在，但其中的 Python 无法执行。请用 HELLO_G2_VENV_DIR 指向新目录。\n' "$venv_dir" >&2
        exit 1
    fi
    base_python="${HELLO_G2_PYTHON:-python3}"
    if ! command -v "$base_python" >/dev/null 2>&1; then
        printf '找不到 %s。请安装 Python 3.10 或更高版本，或用 HELLO_G2_PYTHON 指定已有的解释器。\n' "$base_python" >&2
        exit 1
    fi
    check_python_version "$base_python"
    printf '创建学习环境 %s\n' "$venv_dir"
    "$base_python" -m venv "$venv_dir"
fi

check_python_version "$venv_python"
"$venv_python" -c 'import sys
if sys.prefix == sys.base_prefix:
    sys.exit("课程依赖需要安装在 Python 虚拟环境中。请用 HELLO_G2_VENV_DIR 指向新目录。")'
check_dependencies() {
    "$venv_python" -c 'import ipykernel, jupyterlab, numpy, PIL
from matplotlib.figure import Figure
Figure(layout="constrained")'
}

if ! check_dependencies 2>/dev/null; then
    printf '%s\n' '安装 JupyterLab 与类脑练习依赖。首次安装需要联网。'
    "$venv_python" -m pip install jupyterlab ipykernel numpy 'matplotlib>=3.6' pillow
    check_dependencies
fi

kernel_dir="$venv_dir/share/jupyter/kernels/hello-g2"
if [[ ! -e "$kernel_dir" && ! -L "$kernel_dir" ]]; then
    "$venv_python" -m ipykernel install --sys-prefix --name hello-g2 --display-name "Python (Hello G2)"
fi

"$venv_python" - "$kernel_dir/kernel.json" <<'PY'
import json
import os
from pathlib import Path
import sys

try:
    executable = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["argv"][0]
    if not os.path.isabs(executable) or os.path.abspath(executable) != os.path.abspath(sys.executable):
        raise ValueError("the kernel points to a different interpreter")
except (OSError, ValueError, TypeError, KeyError, IndexError):
    sys.exit("现有 Hello G2 内核配置无法使用。请用 HELLO_G2_VENV_DIR 指向新目录，原环境仍可保留。")
PY

printf '%s\n' '学习环境已就绪。运行 ./letsgolearn.sh 打开课程。'
