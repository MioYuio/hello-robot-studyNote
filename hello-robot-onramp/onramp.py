"""课程存档和 GPUFree 实操。导入模块时不会连接远端或创建进度。"""
import hashlib
import json
import os
import re
import shlex
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from uuid import uuid4


def new_id():
    return f"{datetime.now():%Y%m%d-%H%M%S-%f}-{uuid4().hex[:8]}"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, value):
    temp = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


class Course:
    def __init__(self, directory, questions):
        self.directory = Path(directory)
        self.state = self.directory / ".onramp"
        self.questions = questions
        self.legacy_quiz = set()
        self.legacy_hands_on = set()
        for path in (self.directory / "progress.json", self.directory.parent / "progress.json"):
            if path.is_file():
                try:
                    old = read_json(path)
                    self.legacy_quiz.update(key for key, done in old.get("quiz", {}).items() if done is True)
                    self.legacy_hands_on.update(key for key, done in old.get("handson", {}).items() if done is True)
                except (OSError, ValueError, AttributeError):
                    print(f"旧进度无法读取，原文件已保留：{path}")
        if self.legacy_hands_on:
            print("旧版实操勾选保留为学习历史。新版依据本次日志和图表验收。")

    def quiz_done(self, key):
        if key in self.legacy_quiz:
            return True
        for receipt in (self.state / "quiz").glob(f"{key}-*.json"):
            try:
                if read_json(receipt) == {"quiz": key, "passed": True}:
                    return True
            except (OSError, ValueError):
                continue
        return False

    def quiz(self, key, answer=None, review=False):
        title, choices, correct, hint, why = self.questions[key]
        if self.quiz_done(key) and not review:
            print(f"✓ {title} 已通过。设 REVIEW = True 可以重答。")
            return True
        if answer is None:
            print(f"{title}\n{choices}\n\n填写 ANSWER，再运行本格。")
            return False
        entries = answer if isinstance(answer, (list, tuple, set)) else [answer]
        selected = sorted(str(item).strip().upper() for item in entries)
        if selected != correct:
            print(f"{title}\n{choices}\n\n再试一次。{hint}")
            return False
        if not self.quiz_done(key):
            folder = self.state / "quiz"
            folder.mkdir(parents=True, exist_ok=True)
            save_json(folder / f"{key}-{new_id()}.json", {"quiz": key, "passed": True})
        print("✓ " + why)
        return True

    def gate(self, *keys):
        missing = []
        for key in keys:
            if key in self.questions:
                if not self.quiz_done(key):
                    missing.append(self.questions[key][0].split("（")[0])
            elif not self.last_pass(key):
                missing.append(key.split("_", 1)[0])
        if missing:
            print("先完成 " + "、".join(missing) + "，再运行本格。")
        return not missing

    def runs(self, key):
        return sorted((self.state / "runs").glob(f"{key}-*/"), reverse=True)

    def last_pass(self, key, request=None):
        for run in self.runs(key):
            try:
                if request is not None and request != read_json(run / "request.json"):
                    continue
            except (OSError, ValueError):
                continue
            for receipt in sorted(run.glob("proof-*.json"), reverse=True):
                try:
                    proof = read_json(receipt)
                    files = proof["files"]
                    if files and all(hashlib.sha256((run / name).read_bytes()).hexdigest() == digest
                                     for name, digest in files.items()):
                        return run, proof
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    continue
        return None

    def matching_run(self, key, request):
        for run in self.runs(key):
            try:
                if read_json(run / "request.json") == request:
                    return run
            except (OSError, ValueError):
                continue
        return None

    def new_run(self, key, request):
        run = self.state / "runs" / f"{key}-{new_id()}"
        run.mkdir(parents=True)
        save_json(run / "request.json", request)
        return run

    @staticmethod
    def finish(run, summary, files):
        if not files or not all(path.is_file() for path in files):
            raise ValueError("验收材料尚未写齐。")
        hashes = {str(path.relative_to(run)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
        proof = {"summary": summary, "files": hashes}
        save_json(run / f"proof-{new_id()}.json", proof)
        return run, proof

    def progress(self, levels):
        print("学习进度 ⏵ 已通过的题与实操")
        for number, topic, questions, lab in levels:
            done = sum(self.quiz_done(key) for key in questions)
            hands_on = "" if lab is None else f"  ·  {lab.split('_', 1)[0]} {'✓' if self.last_pass(lab) else '待验收'}"
            unlocked = done == len(questions) and (lab is None or self.last_pass(lab))
            print(f"{'✓' if unlocked else '○'} 第 {number} 关  {topic}  ·  {done}/{len(questions)} 题{hands_on}")


@dataclass
class Cloud:
    host: str
    port: str
    user: str
    project: str
    data: str
    isaac_python: str

    def ssh_target(self):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", self.host):
            raise ValueError("请填写 GPUFree 的主机名、IPv4 或本机 SSH 别名。")
        if not self.port.isdecimal() or not 1 <= int(self.port) <= 65535:
            raise ValueError("请填写课程控制台给出的 SSH 端口。")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", self.user):
            raise ValueError("SSH 用户名有误。")
        return f"{self.user}@{self.host}"

    def run(self, script, timeout=60):
        command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-p", self.port, self.ssh_target(),
                   shlex.join(["bash", "-lc", script])]
        return subprocess.run(command, capture_output=True, text=True, timeout=timeout)

    def pull(self, remote_path, local_path):
        command = ["scp", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-P", self.port,
                   f"{self.ssh_target()}:{remote_path}", str(local_path)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=120)
        if result.returncode:
            raise RuntimeError(f"取回 {remote_path.name} 失败。{result.stderr.strip()[-450:]}")


NAVIGATION_SUCCESS = re.compile(r"^\[完成\] success=True[，,]", re.MULTILINE)
TARGET_LABELS = {"red": "红", "blue": "蓝", "yellow": "黄", "green": "绿"}


def validate_h1(log, decision, target):
    if not NAVIGATION_SUCCESS.search(log):
        raise RuntimeError("本次日志没有 Nav2 到达验收。")
    if not isinstance(decision, dict) or decision.get("target") != target:
        raise RuntimeError(f"本次 VLM 决策与目标 {target} 不一致。")


def validate_h2(log, target):
    pattern = rf"^\[完成\] 第\d+次重规划后完成{re.escape(target)}单物块入盒\s*$"
    if not re.search(pattern, log, re.MULTILINE) or re.search(r"^\[(结束|运行失败)\]", log, re.MULTILINE):
        raise RuntimeError(f"本次 {target} 物块尚未通过入盒验收。查看本次日志的重规划或运行错误。")


def launch_h0(course, cloud):
    cloud.ssh_target()
    run = course.new_run("H0_connect", {})
    try:
        result = cloud.run(
            f"hostname && nvidia-smi -L && test -r {shlex.quote(cloud.project + '/env.sh')} && "
            f"test -x {shlex.quote(cloud.isaac_python)} && printf '\\nONRAMP_ENV_OK\\n'"
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("SSH 超时。请在课程控制台核对实例状态与 SSH 端口。") from exc
    log = run / "connection.log"
    log.write_text(result.stdout + "\n" + result.stderr, encoding="utf-8")
    if result.returncode or not re.search(r"^GPU \d+:", result.stdout, re.MULTILINE) or "ONRAMP_ENV_OK" not in result.stdout.splitlines():
        raise RuntimeError(f"连接、GPU、env.sh 或 Isaac Python 有一项未通过。日志 {log}")
    return course.finish(run, "SSH、GPU 和项目路径预检通过。", [log])


def h1_script(cloud, remote_run, request):
    chapter = "code/code_chapter13"
    command = shlex.join([
        cloud.isaac_python, chapter + "/demo_vlm_navigation.py", "--headless",
        "--instruction", request["instruction"], "--output-dir", str(remote_run / "observation"),
        "--vlm-model", cloud.data + "/chapter13/Qwen3-VL-4B-Instruct",
        "--yolo-model", cloud.data + "/chapter13/yolov8l-world.pt",
        "--vlm-python", cloud.project + "/.runtime/qwen3-vl/bin/python",
    ])
    return f"cd {shlex.quote(cloud.project)} && source env.sh && exec {command}"


def h2_script(cloud, remote_run, request):
    project = shlex.quote(cloud.project)
    checkpoint = (cloud.data + "/chapter14/checkpoints/pi05_g2_color_blocks/color_blocks_lora_v1/9999")
    serve = shlex.join(["openpi/.venv/bin/python", "-u", "serve_model.py", "--model", "finetuned",
                       "--checkpoint", checkpoint, "--port", "8000"])
    infer = shlex.join([cloud.isaac_python, "code/code_chapter14/run_inference.py", "--headless",
                        "--host", "127.0.0.1", "--port", "8000", "--target-color", request["target"]])
    return f"""set -e
cd {project}/code/code_chapter14
source ../../deployment/openpi_env.sh
export OPENPI_DATA_HOME={shlex.quote(cloud.data + '/shared/openpi')}
if [ -n "$(ss -H -ltn 'sport = :8000')" ]; then
  echo '8000 已由其他服务占用，请在自己的独立课程实例上运行。'
  exit 2
fi
{serve} > {shlex.quote(str(remote_run / 'server.log'))} 2>&1 &
server_pid=$!
cleanup() {{
  kill -TERM "$server_pid" 2>/dev/null || true
  wait "$server_pid" 2>/dev/null || true
}}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' HUP TERM
for ((attempt=0; attempt<90; attempt++)); do
  if ! kill -0 "$server_pid" 2>/dev/null; then
    echo 'π0.5 服务提前退出，请看 server.log。'
    exit 3
  fi
  if ss -H -ltnp 'sport = :8000' | grep -Fq "pid=$server_pid,"; then
    cd {project}
    source env.sh
    {infer}
    exit
  fi
  sleep 5
done
echo '等待本次 π0.5 服务监听超时，请看 server.log。'
exit 4
"""


def launch_remote(cloud, key, run, remote_run, request):
    seconds = 900 if key == "H1_vlm_nav" else 2400
    script = h1_script if key == "H1_vlm_nav" else h2_script
    body = shlex.quote(script(cloud, remote_run, request))
    directory = shlex.quote(str(remote_run))
    wrapper = f"""mkdir -m 700 -- {directory} || exit
flock -n -E 75 /tmp/hello-robot-onramp.lock \
  timeout --kill-after=20s {seconds}s bash -lc {body} > {directory}/run.log 2>&1
status=$?
printf '%s\n' "$status" > {directory}/exit_code
"""
    print(f"本次云端运行 {run.name}。日志写入 {remote_run / 'run.log'}。")
    try:
        result = cloud.run(wrapper, timeout=seconds + 45)
    except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
        raise RuntimeError("本地等待已中断。下次用 ACTION = 'fetch' 取回同一次运行。") from exc
    if result.returncode:
        raise RuntimeError(f"SSH 会话退出。若远端已经启动，可用 fetch 取回。{result.stderr.strip()[-400:]}")


def fetch_remote(course, cloud, key, run, remote_run, request):
    fetch = run / f"fetch-{new_id()}"
    fetch.mkdir()
    status, log_file = fetch / "exit_code", fetch / "run.log"
    try:
        cloud.pull(remote_run / status.name, status)
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("本次退出记录暂不可用。核对实例，等待后执行 fetch；需要新实验时用 retry。") from exc
    cloud.pull(remote_run / log_file.name, log_file)
    files = [status, log_file]
    if key == "H2_vla_pi05":
        server_log = fetch / "server.log"
        try:
            cloud.pull(remote_run / server_log.name, server_log)
            files.append(server_log)
        except (RuntimeError, subprocess.TimeoutExpired):
            print("本次服务日志暂不可用，推理日志已记录。")
    code = status.read_text(encoding="utf-8").strip()
    if code != "0":
        if code == "75":
            raise RuntimeError(f"同一实例已有 Onramp 实操在运行。等待结束后使用 retry。记录在 {fetch}")
        raise RuntimeError(f"本次云端脚本退出码 {code}。日志在 {fetch}")
    log = log_file.read_text(encoding="utf-8", errors="replace")
    target = request["target"]
    try:
        if key == "H1_vlm_nav":
            from PIL import Image

            decision, board = fetch / "vlm_decision.json", fetch / "target_observation_board.jpg"
            for file in (decision, board):
                cloud.pull(remote_run / "observation" / file.name, file)
            validate_h1(log, read_json(decision), target)
            with Image.open(board) as image:
                image.verify()
            files.extend((decision, board))
            summary = f"VLM 选择 {TARGET_LABELS[target]}色，Nav2 到达。"
        else:
            validate_h2(log, target)
            summary = f"{TARGET_LABELS[target]}色物块入盒，π0.5 实操通过。"
    except (OSError, ValueError, RuntimeError) as exc:
        raise RuntimeError(f"验收未通过。{exc} 证据在 {fetch}") from exc
    return course.finish(run, summary, files)


def cloud_lab(course, cloud, key, action="view", **request):
    if action not in ("view", "run", "fetch", "retry"):
        raise ValueError("ACTION 填 view、run、fetch 或 retry。")
    cached = course.last_pass(key, request if key != "H0_connect" else {})
    if cached and action in ("view", "run"):
        return cached
    if action == "view":
        print("本设置暂无已验收结果。run 启动或继续，fetch 只取回，retry 新开一轮。")
        return None
    if key == "H0_connect":
        if action == "fetch":
            raise ValueError("H0 是即时检测。可用 run 或 retry。")
        return launch_h0(course, cloud)

    allowed = ("red", "blue", "yellow") if key == "H1_vlm_nav" else ("red", "green", "blue")
    if request.get("target") not in allowed:
        raise ValueError(f"本章目标颜色可选 {'、'.join(allowed)}。")
    if key == "H1_vlm_nav" and not request.get("instruction", "").strip():
        raise ValueError("导航指令不能为空。")
    matching = course.matching_run(key, request)
    if action == "fetch" and cached and matching == cached[0]:
        return cached
    cloud.ssh_target()
    launch = action == "retry" or (action == "run" and matching is None)
    if action == "fetch" and matching is None:
        raise ValueError("找不到同设置的运行记录。填写启动时的颜色和指令后再取回。")
    run = course.new_run(key, request) if launch else matching
    remote_run = PurePosixPath("/tmp") / f"hello-robot-onramp-{run.name}"
    if launch:
        launch_remote(cloud, key, run, remote_run, request)
    return fetch_remote(course, cloud, key, run, remote_run, request)


def show(run_and_proof):
    from IPython.display import Image, display

    if run_and_proof is None:
        return
    run, proof = run_and_proof
    print(proof["summary"])
    print("验收目录", run)
    for name in proof["files"]:
        file = run / name
        if file.suffix in (".jpg", ".png"):
            display(Image(filename=str(file), width=770))


def local_lab(course, key, action="view", **request):
    if action not in ("view", "run", "retry"):
        raise ValueError("本地 ACTION 填 view、run 或 retry。")
    cached = course.last_pass(key, request)
    if cached and action != "retry":
        return cached
    if action == "view":
        print("尚未验收。设 ACTION = 'run' 可在本机生成图和指标。")
        return None

    import sys

    tutorial = course.directory.parent / "类脑导航复现"
    if str(tutorial) not in sys.path:
        sys.path.insert(0, str(tutorial))
    try:
        from g2_brain_lab import run_lab
    except ModuleNotFoundError as exc:
        raise RuntimeError("本地实操需要完整学习仓库，以及当前 Jupyter 内核中的 numpy、matplotlib。") from exc
    gain = request.get("cue_gain", 0.65)
    threshold = request.get("threshold", 0.85)
    rate = request.get("learning_rate", 0.28)
    if not 0 <= gain <= 1 or not 0.5 < threshold < 1 or not 0 <= rate <= 1:
        raise ValueError("cue_gain、learning_rate 取 0 到 1；threshold 取大于 0.5、小于 1。")
    run = course.new_run(key, request)
    if key == "H3_cann_nav":
        parameters = {"memory": {"angle_deg": request.get("angle_deg", 45), "delay": 10},
                      "localization": {"cue_gain": gain}}
    else:
        parameters = {"observe": {"threshold": threshold}, "reach": {"learning_rate": rate},
                      "select": {}, "predict": {}}
    results = {name: run_lab(name, run / name, **values) for name, values in parameters.items()}
    files = [run / name / file for name in results for file in ("figure.png", "metrics.json")]
    if key == "H3_cann_nav":
        result = results["localization"]
        plain, corrected = result["ring_mae_m"], result["ring_cued_mae_m"]
        control = result["odometry_cued_mae_m"]
        memory = results["memory"]
        retained = memory["peak_retained"]
        cut = memory["peak_retained_cut"]
        memory_ok = retained > 0.2 and cut < 0.001 and memory["drift_deg"] < 1
        calibration_ok = plain - corrected > 1e-6 and abs(corrected - control) < 1e-6
        passed = memory_ok and calibration_ok
        summary = (f"记忆对照{'通过' if memory_ok else '待复查'}。保留反馈时峰高剩 {retained:.1%}，"
                   f"切断时剩 {cut:.4%}。\n定位对照{'通过' if calibration_ok else '待复查'}。"
                   f"环表征误差 {plain:.3f} → {corrected:.3f} m，同线索里程计为 {control:.3f} m。")
    else:
        observation, reach = results["observe"], results["reach"]
        selector, predictor = results["select"], results["predict"]
        passed = (observation["first_view"] == observation["duplicate"]
                  and observation["confirm_agreement"] and not observation["confirm_conflict"]
                  and reach["adaptive_late_mae_mm"] < reach["frozen_late_mae_mm"] and reach["catch_error_mm"] > 0
                  and selector["decisions"] == ["EXECUTE", "OBSERVE", "PLAN", "STOP", "EXECUTE"]
                  and predictor["action_contact_mae_mm"] < predictor["kinematic_mae_mm"])
        summary = (f"同向侧视后概率 {observation['agrees']:.2f}，相反侧视后 {observation['conflicts']:.2f}。"
                   f"抓取末段平均绝对误差 {reach['frozen_late_mae_mm']:.1f} → "
                   f"{reach['adaptive_late_mae_mm']:.1f} mm。"
                   f"动作条件预测留出误差 {predictor['action_contact_mae_mm']:.2f} mm。")
    if passed:
        return course.finish(run, "✓ " + summary, files)
    return run, {"summary": "这组参数没有达到本关默认验收条件。图和指标已保存。\n" + summary,
                 "files": [str(file.relative_to(run)) for file in files]}
