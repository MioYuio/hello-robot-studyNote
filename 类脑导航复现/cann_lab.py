"""Continuous attractor exercises after the PKU/BrainPy training course.

Source notebook and parameter differences are documented in CANN复现与G2可行性.md.
Times are measured in units of the synaptic time constant. Angles in the model
are in radians. All robot observations in these exercises are synthetic.
"""
from io import BytesIO

import matplotlib as mpl
from matplotlib import font_manager
from matplotlib.figure import Figure
import numpy as np

N = 512
DT = 0.05
WIDTH = 0.5
THETA = np.linspace(-np.pi, np.pi, N, endpoint=False)
PHASORS = np.exp(1j * THETA)


def wrap(angle):
    return (angle + np.pi) % (2 * np.pi) - np.pi


def drive(center):
    """Gaussian sensory input with its centre at a preferred angle."""
    distance = wrap(THETA - center)
    return 10 * np.exp(-0.25 * (distance / WIDTH) ** 2)


def recurrent_weights(strength):
    distance = wrap(THETA[:, None] - THETA)
    return strength * np.exp(-0.5 * (distance / WIDTH) ** 2) / (np.sqrt(2 * np.pi) * WIDTH)


def step(u, v, stimulus, weights, inhibition, adaptation):
    """One simultaneous Euler update. No stored coordinate enters this step."""
    rate = u**2 / (1 + inhibition * np.sum(u**2, axis=-1, keepdims=True))
    feedback = np.einsum("ij,...j->...i", weights, rate)
    du = -u + feedback + stimulus - v
    dv = (adaptation * u - v) / 10
    return np.maximum(0, u + DT * du), v + DT * dv


def decode(u):
    """Centre of the rate distribution. The shared divisive factor cancels."""
    mass = u**2
    resultant = np.sum(mass * PHASORS, axis=-1)
    return np.where(np.abs(resultant) > 1e-10, np.angle(resultant), np.nan)


def memory_trial(angle_deg=45, delay=10):
    """Encode once, then branch from exactly the same state at cue offset."""
    if not np.isfinite(angle_deg) or not 1 <= delay <= 30:
        raise ValueError("角度应为有限数，延迟时间取 1 到 30 个时间常数。")
    angle = np.deg2rad(angle_deg)
    weights = recurrent_weights(1.0)
    cue = drive(angle)
    u = np.zeros(N)
    v = np.zeros(N)
    encoded = [u]
    for i in range(round(12 / DT)):
        u, v = step(u, v, cue if i * DT >= 2 else 0, weights, 0.1, 0)
        encoded.append(u)
    intact = list(encoded)
    cut = list(encoded)
    for _ in range(round(delay / DT)):
        u, v = step(u, v, 0, weights, 0.1, 0)
        intact.append(u)
        # With J=0, m=0 and I=0 only the leak term remains.
        cut.append(cut[-1] * (1 - DT))
    return np.arange(len(intact)) * DT, np.array(intact), np.array(cut)


def tracking_trial(adaptation=0.16):
    """A target moves at constant speed and reverses at t=60."""
    if not 0 <= adaptation <= 2:
        raise ValueError("放电频率适应强度取 0 到 2。")
    times = np.arange(round(110 / DT) + 1) * DT
    target = -1 + 0.04 * np.clip(50 - np.abs(times - 60), 0, 50)
    weights = recurrent_weights(4.0)
    # A common target trajectory for the two adaptation levels.
    u = np.zeros((2, N))
    v = np.zeros_like(u)
    strength = np.array([[0.0], [adaptation]])
    tracked = [decode(u)]
    for angle in target[1:]:
        u, v = step(u, v, drive(angle), weights, 8.1, strength)
        tracked.append(decode(u))
    return times, target, np.array(tracked).T


def observed_axis(points):
    """Planar PCA analogue of the observability check in chapter 9."""
    if points is None:
        return None
    values, vectors = np.linalg.eigh(np.cov(points.T))
    if values[-1] / max(values[0], 1e-10) <= 1.35:
        return None
    return np.arctan2(vectors[1, -1], vectors[0, -1]) % np.pi


def grasp_trial(hidden_turn_deg=30):
    """A table-fixed object is masked from t=10 to 20. Truth is for scoring only."""
    if not -90 < hidden_turn_deg < 90:
        raise ValueError("遮挡期间的转角需大于 -90 度且小于 90 度。")
    xy = np.mgrid[-0.045:0.045:25j, -0.015:0.015:9j].reshape(2, -1).T

    def cloud(yaw):
        cosine, sine = np.cos(yaw), np.sin(yaw)
        return xy @ np.array([[cosine, sine], [-sine, cosine]])

    initial = np.deg2rad(35)
    final = initial + np.deg2rad(hidden_turn_deg)
    before, after = cloud(initial), cloud(final)
    times = np.arange(round(30 / DT) + 1) * DT
    truth = np.where(times < 15, initial, final) % np.pi
    weights = recurrent_weights(1.0)
    u = np.zeros(N)
    v = np.zeros(N)
    predicted = [np.nan]
    last = np.nan
    baseline = [last]
    for time in times[1:]:
        if time <= 10:
            points = before
        elif time <= 20:
            points = None
        else:
            points = after
        axis = observed_axis(points)
        stimulus = 0
        if axis is not None:
            last = axis
            # A line has period pi. Double its angle before using a 2*pi ring.
            stimulus = drive(2 * axis)
        u, v = step(u, v, stimulus, weights, 0.1, 0)
        predicted.append((decode(u) / 2) % np.pi)
        baseline.append(last)
    return times, truth, np.array(predicted), np.array(baseline), before, after


def axis_error(predicted, actual):
    return np.rad2deg(np.abs(wrap(2 * (predicted - actual))) / 2)


# The checked-in figures have Chinese captions. Keep the labels legible on
# machines with only the Latin fonts bundled in Matplotlib.
_available = {entry.name for entry in font_manager.fontManager.ttflist}
_fonts = ["Microsoft YaHei", "Hiragino Sans GB", "Noto Sans CJK SC", "SimHei", "Heiti SC"]
_cjk = next((name for name in _fonts if name in _available), None)
INK, TEAL, RUST, GREY = "#17324c", "#00796b", "#b6441e", "#627287"
STYLE = {
    "font.family": ["DejaVu Sans"] + ([_cjk] if _cjk else []),
    "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
    "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": "#bbc8d3",
    "xtick.color": GREY, "ytick.color": GREY, "axes.grid": False, "legend.frameon": False,
    "axes.titleweight": "bold", "axes.titlepad": 10, "figure.dpi": 140,
}


def label(zh, en):
    return zh if _cjk else en


def render(fig, output):
    if output is None:
        from IPython.display import Image, display

        with BytesIO() as png:
            fig.savefig(png, format="png")
            display(Image(data=png.getvalue(), width=800))
    else:
        fig.savefig(output / "figure.png")


def memory(output=None, angle_deg=45, delay=10):
    """Cue, persistent state, matched cut and an unscaled amplitude readout."""
    time, intact, cut = memory_trial(angle_deg, delay)
    offset = round(12 / DT)
    peak = intact[offset].max()
    retained = intact[-1].max() / peak
    leak = cut[-1].max() / peak
    drift = np.rad2deg(abs(wrap(decode(intact[-1]) - np.deg2rad(angle_deg))))
    with mpl.rc_context(STYLE):
        fig = Figure(figsize=(9.2, 6.7), layout="constrained")
        upper, lower, trace = fig.subplots(3, 1, sharex=True)
        for axis, activity, title in (
            (upper, intact, label("A   保留递归连接", "A   Recurrent input intact")),
            (lower, cut, label("B   撤去线索时切断递归连接", "B   Recurrence cut at cue offset")),
        ):
            heat = axis.imshow(activity.T, aspect="auto", origin="lower", cmap="magma",
                               extent=(-DT / 2, time[-1] + DT / 2, -180, 180), vmin=0, vmax=peak)
            axis.set_ylabel(label("偏好角度 (°)", "Preference (°)"))
            axis.set_yticks([-180, -90, 0, 90, 180])
            axis.set_title(title, loc="left")
            for t in (2, 12):
                axis.axvline(t, color="white", ls=":", lw=1.2)
        fig.colorbar(heat, ax=[upper, lower], label=label("突触输入 u", "Synaptic drive u"), shrink=0.86)
        trace.set_title(label("C   比较峰高，检查活动是否还在", "C   Check the absolute peak"), loc="left")
        trace.axvspan(2, 12, color="#e7eef4")
        trace.plot(time, intact.max(axis=1), color=TEAL, lw=2.5,
                   label=label("保留递归", "Intact") + f"   {retained:.1%}")
        trace.plot(time, cut.max(axis=1), color=RUST, ls="--", lw=2,
                   label=label("切断递归", "Cut") + f"   {leak:.4%}")
        trace.set(xlabel=label("模型时间 (τ)", "Model time (τ)"), ylabel=label("峰高", "Peak u"),
                  xlim=(0, time[-1]), ylim=(-0.6, peak * 1.18))
        trace.text(7, peak * 0.48, label("线索可见", "Cue on"), ha="center", color=INK)
        trace.legend(loc="upper right", fontsize=10, facecolor="white", frameon=True, edgecolor="none")
        render(fig, output)
    return {"peak_retained": float(retained), "peak_retained_cut": float(leak),
            "drift_deg": float(drift), "peak_at_offset": float(peak)}


def tracking(output=None, adaptation=0.16):
    time, target, tracks = tracking_trial(adaptation)
    error = np.rad2deg(wrap(tracks - target))
    steady = (time >= 40) & (time < 60)
    reversal = (time >= 60) & (time < 65)
    mae = np.stack([np.mean(abs(error[:, mask]), axis=1) for mask in (steady, reversal)])
    with mpl.rc_context(STYLE):
        fig = Figure(figsize=(9.2, 5.7), layout="constrained")
        trajectory, residual = fig.subplots(2, 1, sharex=True)
        trajectory.plot(time, np.rad2deg(target), color=INK, lw=3, alpha=0.72,
                        label=label("目标", "Target"))
        residual.axhline(0, color=INK, lw=0.9)
        for track, delta, color, style, legend in (
            (tracks[0], error[0], RUST, "--", label("无适应", "No adaptation")),
            (tracks[1], error[1], TEAL, "-", f"SFA   m = {adaptation:g}"),
        ):
            trajectory.plot(time, np.rad2deg(track), color=color, ls=style, lw=1.9, label=legend)
            residual.plot(time, delta, color=color, ls=style, lw=2)
        trajectory.set_title(label("A   目标在 60τ 突然反向", "A   Target reverses at 60τ"), loc="left")
        trajectory.set_ylabel(label("方向 (°)", "Direction (°)"))
        trajectory.legend(loc="upper right", fontsize=10)
        residual.set_title(label("B   解码角度减目标角度", "B   Decoded angle minus target angle"), loc="left")
        residual.set(xlabel=label("模型时间 (τ)", "Model time (τ)"), ylabel=label("有符号误差 (°)", "Error (°)"))
        for axis in (trajectory, residual):
            axis.set_xlim(0, time[-1])
            axis.axvspan(40, 60, color=TEAL, alpha=0.09)
            axis.axvspan(60, 65, color=RUST, alpha=0.11)
            axis.axvline(60, color=INK, lw=0.9, ls=":")
        render(fig, output)
    return {"steady_mae_deg": float(mae[0, 0]), "steady_sfa_mae_deg": float(mae[0, 1]),
            "reversal_mae_deg": float(mae[1, 0]), "reversal_sfa_mae_deg": float(mae[1, 1])}


def grasp(output=None, hidden_turn_deg=30):
    time, truth, prediction, baseline, before, after = grasp_trial(hidden_turn_deg)
    delay_end = round(20 / DT)
    error = axis_error(prediction, truth)
    with mpl.rc_context(STYLE):
        fig = Figure(figsize=(9.2, 5.5), layout="constrained")
        grid = fig.add_gridspec(2, 3, height_ratios=(1, 1.25))
        for i, (points, title, index) in enumerate((
            (before, label("观察主轴", "Measure axis"), round(10 / DT)),
            (None, label("遮挡中，暂停抓取", "Occluded: hold"), delay_end),
            (after, label("重观测，再规划", "Reobserve and plan"), -1),
        )):
            ax = fig.add_subplot(grid[0, i])
            ax.set_aspect("equal")
            ax.set(xlim=(-57, 57), ylim=(-55, 55), xticks=[], yticks=[])
            ax.spines[:].set_visible(False)
            ax.set_facecolor("#f1f5f7")
            ax.set_title(title, fontsize=12)
            if points is not None:
                ax.scatter(*points.T * 1000, s=7, color="#7595b3", lw=0)
            else:
                ax.axvspan(-57, 57, color="#f8ede5")
            theta = truth[0] + wrap(2 * (prediction[index] - truth[0])) / 2
            ax.plot(np.array([-50, 50]) * np.cos(theta), np.array([-50, 50]) * np.sin(theta),
                    color=TEAL, lw=2.4, ls="--" if points is None else "-")
            ax.text(0.06, 0.86, f"{np.rad2deg(theta):.1f}°", transform=ax.transAxes, color=INK,
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.88, "pad": 2})
        ax = fig.add_subplot(grid[1, :])
        ax.axvspan(10, 20, color="#f8ede5")
        # Use one continuous branch around the original 35° axis across 0°.
        center = truth[0]
        visible_truth = center + wrap(2 * (truth - center)) / 2
        network = center + wrap(2 * (prediction - center)) / 2
        last = center + wrap(2 * (baseline - center)) / 2
        ax.plot(time, np.rad2deg(visible_truth), color=INK, ls=":", lw=2.6, label=label("真值，仅评分", "Truth for scoring"))
        ax.plot(time, np.rad2deg(network), color=TEAL, lw=2.3, label=label("网络读出", "Ring readout"))
        ax.plot(time, np.rad2deg(last), color=RUST, lw=1.5, ls="--", label=label("保留上次观测", "Last observation"))
        ax.set(xlabel=label("模型时间 (τ)", "Model time (τ)"), xlim=(0, 30),
               ylabel=label("物体主轴 (°)", "Object axis (°)"))
        ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.24), fontsize=10)
        render(fig, output)
    return {"before_reobservation_deg": float(error[delay_end]), "final_error_deg": float(error[-1]),
            "last_sample_error_deg": float(axis_error(baseline[delay_end], truth[delay_end]))}
