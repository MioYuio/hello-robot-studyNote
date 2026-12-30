"""G2 类脑控制教程的 CPU 教学模型。数据由脚本生成，输出不发送给机器人。"""
import argparse
import json
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

if __package__:
    from . import cann_lab
else:
    import cann_lab

BLUE, GREEN, ORANGE, GRAY = "#2459a6", "#087c76", "#b65423", "#697382"
plt.rcParams.update({
    "figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False,
    "axes.labelcolor": "#253349", "text.color": "#253349", "axes.grid": True,
    "grid.alpha": 0.21, "legend.frameon": False, "font.size": 11,
})


def localization(output, cue_gain=0.65):
    """同一运动、同一传感数据，比较预测、校正及带同样校正的里程计。"""
    rng = np.random.default_rng(11)
    time = np.arange(121) * 0.1
    truth = 1.0 + 0.47 * time
    measured_steps = np.diff(truth) * 1.16 + rng.normal(0, 0.012, size=len(time) - 1)
    cue_times = np.array([32, 66, 100])
    cues = dict(zip(cue_times, truth[cue_times] + rng.normal(0, 0.035, len(cue_times))))
    period = 12.0
    preferred = np.linspace(0, period, 96, endpoint=False)
    phase = np.exp(2j * np.pi * preferred / period)

    def bump(center):
        distance = (preferred - center + period / 2) % period - period / 2
        return np.exp(-0.5 * (distance / 0.24) ** 2)

    def decode(activity):
        return np.angle(activity @ phase) % (2 * np.pi) * period / (2 * np.pi)

    odom = np.r_[truth[0], truth[0] + np.cumsum(measured_steps)]
    scalar, population, corrected = [truth[0]], [bump(truth[0])], [truth[0]]
    uncorrected = [truth[0]]
    for index, step in enumerate(measured_steps, start=1):
        scalar.append(scalar[-1] + step)
        uncorrected.append(decode(bump(uncorrected[-1] + step)))
        prediction = decode(bump(corrected[-1] + step))
        cue = cues.get(index)
        if cue is not None:
            # 环上沿短弧更新。例中轨迹远离边界，标量基线使用同样的观测增益。
            innovation = (cue - prediction + period / 2) % period - period / 2
            prediction += cue_gain * innovation
            scalar[-1] += cue_gain * (cue - scalar[-1])
        population.append(bump(prediction))
        corrected.append(decode(population[-1]))

    errors = [np.abs(series - truth) for series in (odom, uncorrected, corrected, scalar)]
    fig, (trace, error, activity) = plt.subplots(3, 1, figsize=(8.6, 7.5), sharex=True, layout="constrained")
    trace.plot(time, truth, color=BLUE, label="Truth")
    trace.plot(time, odom, color=ORANGE, linestyle="--", label="Odometry / ring prediction (overlap)")
    trace.plot(time, corrected, color=GREEN, label="Ring + cues")
    trace.scatter(time[cue_times], list(cues.values()), color=GREEN, marker="D", zorder=4, label="Cue measurement")
    trace.set(ylabel="Position (m)", title="A. Follow a drifting position estimate")
    trace.legend(loc="upper left", fontsize=9)
    error.plot(time, errors[1], color=ORANGE, linestyle="--", label="Ring without cues")
    error.plot(time, errors[2], color=GREEN, label="Ring + cues")
    error.plot(time, errors[3], color=GRAY, linestyle=":", label="Odometry + same cues (overlap)")
    error.set(ylabel="Absolute error (m)", title="B. Test the same sensory correction in both representations")
    error.legend(loc="upper left", fontsize=9)
    activity.imshow(np.array(population).T, origin="lower", aspect="auto", interpolation="nearest",
                    extent=(time[0], time[-1], 0, period), cmap="viridis")
    activity.set(xlabel="Time (s)", ylabel="Preferred position (m)", title="C. Population activity  ·  brighter = higher")
    for axis in (trace, error, activity):
        for index in cue_times:
            axis.axvline(time[index], color="#78848f", alpha=0.5, linewidth=1)
    fig.savefig(output / "figure.png")
    plt.close(fig)
    return {label: float(values.mean()) for label, values in zip(
        ("odometry_mae_m", "ring_mae_m", "ring_cued_mae_m", "odometry_cued_mae_m"), errors
    )}


def observe(output, threshold=0.85):
    """把重复帧与独立视角分开，低证据时请求下一条观测。"""
    def posterior(second_vote):
        score, used, history = 0.0, set(), [0.5]
        for view, vote, reliability in (("front", 1, 0.69), ("front", 1, 0.69), ("side", second_vote, 0.80)):
            if view not in used:
                score += vote * np.log(reliability / (1 - reliability))
                used.add(view)
            history.append(float(1 / (1 + np.exp(-score))))
        return history

    agree, conflict = posterior(1), posterior(-1)
    fig, ax = plt.subplots(figsize=(8.2, 4), layout="constrained")
    ax.axhspan(threshold, 1, color=GREEN, alpha=0.09)
    ax.axhline(threshold, color=GRAY, linestyle=":", label=f"Confirmation threshold ({threshold:.2f})")
    ax.plot(agree, "o-", color=GREEN, label="Independent side view agrees")
    ax.plot(conflict, "s--", color=ORANGE, label="Independent side view disagrees")
    ax.set(xticks=range(4), xticklabels=["Prior", "Front view", "Same frame again", "Side view"],
           ylim=(0.2, 1.02), ylabel="P(target identity | observations)",
           title="One additional viewpoint can confirm or challenge the hypothesis")
    ax.legend(loc="lower left", fontsize=9)
    fig.savefig(output / "figure.png")
    plt.close(fig)
    return {"first_view": agree[1], "duplicate": agree[2], "agrees": agree[-1], "conflicts": conflict[-1],
            "confirm_agreement": agree[-1] >= threshold, "confirm_conflict": conflict[-1] >= threshold}


def reach(output, learning_rate=0.28):
    """同一目标下的偏置学习、冻结对照和扰动撤除后的首试。"""
    trials = np.arange(1, 31)
    bias = np.where((trials >= 5) & (trials < 25), -0.032, 0.0)
    noise = np.random.default_rng(13).normal(0, 0.001, len(trials))
    prior_bias = 0.0
    command, endpoint = [], []
    for movement_bias, jitter in zip(bias, noise):
        correction = float(np.clip(-prior_bias, -0.05, 0.05))
        predicted = correction + prior_bias
        measured = correction + movement_bias + jitter
        command.append(correction)
        endpoint.append(measured)
        prior_bias = 0.98 * prior_bias + learning_rate * (measured - predicted)
    frozen = bias + noise
    endpoint = np.array(endpoint)
    fig, (error, action) = plt.subplots(2, 1, figsize=(8.6, 5.8), sharex=True, layout="constrained")
    error.plot(trials, frozen * 1000, "s--", markersize=3, color=GRAY, label="Frozen feedforward")
    error.plot(trials, endpoint * 1000, "o-", markersize=4, color=GREEN, label="Adaptive feedforward")
    error.axhline(0, color=BLUE, linewidth=1)
    error.set(ylabel="Signed endpoint error (mm)", title="A. Less undershoot during exposure, overshoot on the first catch trial")
    error.legend(loc="lower right", fontsize=9)
    action.plot(trials, np.array(command) * 1000, "o-", markersize=4, color=GREEN)
    action.set(xlabel="Trial", ylabel="Command correction (mm)", title="B. Compensation is chosen before observing the outcome")
    for axis in (error, action):
        axis.axvspan(4.5, 24.5, color=ORANGE, alpha=0.08)
        axis.axvline(25, linewidth=1, color=ORANGE, linestyle=":")
    fig.savefig(output / "figure.png")
    plt.close(fig)
    return {"frozen_late_mae_mm": float(np.abs(frozen[20:24]).mean() * 1000),
            "adaptive_late_mae_mm": float(np.abs(endpoint[20:24]).mean() * 1000),
            "catch_error_mm": float(endpoint[24] * 1000),
            "frozen_catch_error_mm": float(frozen[24] * 1000)}


def select(output):
    """同一个技能请求，在输入有效性不同的情况下交给不同分支。"""
    scenarios = [
        ("Clear & planned", True, True, True),
        ("Occluded", True, False, True),
        ("No valid plan", True, True, False),
        ("Stop requested", False, True, True),
        ("Clear again", True, True, True),
    ]
    choices = []
    for label, allowed, evidence_ok, plan_ok in scenarios:
        if not allowed:
            action = "STOP"
        elif not evidence_ok:
            action = "OBSERVE"
        elif not plan_ok:
            action = "PLAN"
        else:
            action = "EXECUTE"
        choices.append(action)
    fig, ax = plt.subplots(figsize=(8.6, 2.8), layout="constrained")
    ax.grid(False)
    ax.set_axis_off()
    headers = ["Observation", "Fixed request", "Evidence-gated request"]
    rows = [[scenario[0], "EXECUTE", action] for scenario, action in zip(scenarios, choices)]
    table = ax.table(cellText=rows, colLabels=headers, cellLoc="center", loc="center", colWidths=[0.31, 0.31, 0.38])
    table.set_fontsize(11)
    table.scale(1, 1.8)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor("white")
        if row == 0:
            cell.set_facecolor("#dbe7f6")
            cell.set_text_props(weight="bold")
        elif col == 2:
            cell.set_facecolor("#d8eee9" if choices[row - 1] == "EXECUTE" else "#fae8dc")
        else:
            cell.set_facecolor("#f0f3f6")
    ax.set_title("A grasp request meets different observations")
    fig.savefig(output / "figure.png")
    plt.close(fig)
    return {"decisions": choices, "fixed_unvalidated_requests": sum(item != "EXECUTE" for item in choices),
            "gated_unvalidated_requests": sum(action == "EXECUTE" and not all(scenario[1:])
                                              for action, scenario in zip(choices, scenarios))}


def predict(output):
    """用独立回合检验动作条件预测。接触标签和末端位移均为合成数据。"""
    def episode(seed, length):
        rng = np.random.default_rng(seed)
        action = rng.uniform(-4, 4, length)
        contact = rng.integers(0, 2, length)
        features = np.column_stack((np.ones(length), action, contact * action))
        change = (0.96 - 0.59 * contact) * action + rng.normal(0, 0.18, length)
        return features, change

    train, training_change = episode(21, 32)
    test, truth = episode(42, 12)
    weights = np.linalg.lstsq(train, training_change, rcond=None)[0]
    estimate = test @ weights
    held_out_error = float(np.abs(estimate - truth).mean())
    kinematic_error = float(np.abs(test[:, 1] - truth).mean())
    fig, ax = plt.subplots(figsize=(8.6, 3.8), layout="constrained")
    ax.axhline(0, color=GRAY, linewidth=1)
    index = np.arange(1, len(truth) + 1)
    ax.plot(index, truth, "o-", color=BLUE, label="Observed displacement")
    ax.plot(index, test[:, 1], "x--", color=ORANGE, label="Kinematic model (command = displacement)")
    ax.plot(index, estimate, "s:", color=GREEN, label="Action + contact model")
    ax.set(xlabel="Held-out sample", ylabel="Displacement (mm)", title="Predict the next outcome before observing it")
    ax.legend(loc="lower left", fontsize=9)
    fig.savefig(output / "figure.png")
    plt.close(fig)
    return {"kinematic_mae_mm": kinematic_error, "action_contact_mae_mm": held_out_error}


LABS = {
    "memory": cann_lab.memory, "tracking": cann_lab.tracking, "grasp": cann_lab.grasp,
    "localization": localization, "observe": observe, "reach": reach, "select": select, "predict": predict,
}


def run_lab(name, output, **parameters):
    """每次使用新目录，保留已有图和参数。figure.png 与 metrics.json 可脱离内核阅读。"""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    metrics = LABS[name](output, **parameters)
    (output / "metrics.json").write_text(
        json.dumps({"lesson": name, "parameters": parameters, "metrics": metrics}, indent=2) + "\n",
        encoding="utf-8",
    )
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lesson", choices=LABS)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--gain", type=float, default=0.65, help="localization: cue correction gain")
    parser.add_argument("--threshold", type=float, default=0.85, help="observe: confirmation threshold")
    parser.add_argument("--learning-rate", type=float, default=0.28, help="reach: prediction-error gain")
    args = parser.parse_args()
    if not 0 <= args.gain <= 1 or not 0.5 < args.threshold < 1 or not 0 <= args.learning_rate <= 1:
        parser.error("gain and learning rate must be in [0, 1]; threshold must be in (0.5, 1)")
    parameters = {"localization": {"cue_gain": args.gain}, "observe": {"threshold": args.threshold},
                  "reach": {"learning_rate": args.learning_rate}}.get(args.lesson, {})
    output = args.output or Path("g2-lab-runs") / f"{args.lesson}-{datetime.now():%Y%m%d-%H%M%S-%f}"
    print(json.dumps(run_lab(args.lesson, output, **parameters), indent=2))
    print(f"Figure and metrics: {output.resolve()}")
