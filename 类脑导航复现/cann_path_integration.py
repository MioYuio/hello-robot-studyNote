"""双环路径积分教学。python cann_path_integration.py 生成一份独立的同帧复核记录。"""
import argparse
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path

import numpy as np
from matplotlib import patches
from matplotlib.figure import Figure
import matplotlib as mpl

if __package__:
    from . import cann_lab as cann
else:
    import cann_lab as cann

SIDE = 20
DT = 0.1             # seconds per movement observation
SPEED = 0.5          # m/s
BIAS = 0.02
VELOCITY_SD = 0.02   # m/s per coordinate
CUE_SD = 0.035       # m per coordinate
RADIUS = 0.9        # observation distance in the synthetic environment
START = (1.5, 1.5)
GOAL = (18.5, 18.5)
LANDMARKS = np.array([START, (9.5, 7.5), (13.5, 12.5), GOAL])
OUTBOUND = [START, (4.5, 4.5), (4.5, 7.5), (9.5, 7.5), (10.5, 10.5),
            (10.5, 12.5), (15.5, 12.5), (17.5, 15.5), GOAL]
RETURN = [GOAL, (15.5, 17.5), (15.5, 12.5), (11.5, 12.5), (11.5, 15.5),
          (8.5, 17.5), (4.5, 16.5), (1.5, 13.5), START]
WALLS = np.array([(x, y) for x in range(SIDE) for y in range(SIDE)
                  if x in (0, SIDE - 1) or y in (0, SIDE - 1)
                  or (x == 6 and y < 14 and y != 7)
                  or (x == 13 and y >= 6 and y != 12)
                  or (y == 6 and 6 <= x < 14 and x != 10)])
WEIGHTS = cann.recurrent_weights(1.0)
WEIGHTS.setflags(write=False)
METRES_PER_RADIAN = SIDE / (2 * np.pi)


def clear_segment(start, end):
    """Slab intersection against closed 1 m wall cells, including corner contact."""
    start, end = np.asarray(start), np.asarray(end)
    if not (np.all(start > 0) and np.all(start < SIDE) and
            np.all(end > 0) and np.all(end < SIDE)):
        return False
    enter = np.zeros(len(WALLS))
    leave = np.ones(len(WALLS))
    for coordinate, delta, lower in zip(start, end - start, WALLS.T):
        if delta == 0:
            leave[(coordinate < lower) | (coordinate > lower + 1)] = -1
        else:
            t0 = (lower - coordinate) / delta
            t1 = (lower + 1 - coordinate) / delta
            enter = np.maximum(enter, np.minimum(t0, t1))
            leave = np.minimum(leave, np.maximum(t0, t1))
    return not np.any(enter <= leave)


def route():
    """Sample each segment once, including t=0 and the final return to START."""
    waypoints = OUTBOUND + RETURN[1:]
    points = [START]
    for a, b in zip(waypoints, waypoints[1:]):
        if not clear_segment(a, b):
            raise ValueError(f"参考路径碰墙 {a} → {b}")
        steps = int(np.ceil(np.linalg.norm(np.subtract(b, a)) / (SPEED * DT)))
        points.extend(np.linspace(a, b, steps + 1)[1:])
    return np.asarray(points)


class Sensors:
    """Only the simulated sensors see true motion and landmark visibility."""

    def __init__(self, seed, radius=RADIUS):
        self.radius = radius
        wheel, beacon = np.random.SeedSequence(seed).spawn(2)
        self.wheel = np.random.default_rng(wheel)
        self.beacon = np.random.default_rng(beacon)

    def observe(self, previous, current):
        step = (current - previous) * (1 + BIAS) + self.wheel.normal(0, VELOCITY_SD * DT, 2)
        distances = np.linalg.norm(LANDMARKS - current, axis=1)
        landmark = LANDMARKS[distances.argmin()]
        boundary = self.radius + 1e-10  # include exact boundary hits despite floating-point rounding
        if distances.min() <= boundary < np.linalg.norm(landmark - previous):
            relative = landmark - current + self.beacon.normal(0, CUE_SD, 2)
            return step, landmark - relative
        return step, None


def translate(activity, displacement):
    """Periodic translation of each activity profile by a fractional cell count."""
    shift = displacement * cann.N / SIDE
    if np.any(abs(shift) >= cann.N / 2):
        raise ValueError("一次位移达到半个编码周期，无法唯一展开。")
    source = np.arange(cann.N) - shift[:, None]
    lo = np.floor(source).astype(int)
    fraction = source - lo
    rows = np.arange(2)[:, None]
    return ((1 - fraction) * activity[rows, lo % cann.N]
            + fraction * activity[rows, (lo + 1) % cann.N])


def read_position(activity, previous):
    """Unwrap against the last readout, never against the simulated position."""
    phase = cann.decode(activity)
    if not np.all(np.isfinite(phase)):
        raise ValueError("环活动没有可读的方向。")
    last_phase = previous / METRES_PER_RADIAN - np.pi
    return previous + cann.wrap(phase - last_phase) * METRES_PER_RADIAN


class RingPair:
    def __init__(self, start):
        self.position = np.array(start, dtype=float)
        angles = self.position / METRES_PER_RADIAN - np.pi
        self.activity = np.stack([cann.drive(angle) for angle in angles])

    def advance(self, displacement, cue=None, gain=0.0):
        shifted = translate(self.activity, displacement)
        self.activity, _ = cann.step(shifted, 0, 0, WEIGHTS, 0.1, 0)
        self.position = read_position(self.activity, self.position)
        if cue is not None and gain:
            self.activity = translate(self.activity, gain * (cue - self.position))
            self.position = read_position(self.activity, self.position)
        return self.position


@dataclass
class Replay:
    truth: np.ndarray
    odometry: np.ndarray
    calibrated: np.ndarray
    open_ring: np.ndarray
    cued_ring: np.ndarray
    cues: dict
    snapshots: dict

    @property
    def time(self):
        return np.arange(len(self.truth)) * DT

    def errors(self):
        return {name: np.linalg.norm(getattr(self, name) - self.truth, axis=1)
                for name in ("odometry", "calibrated", "open_ring", "cued_ring")}


def replay(seed=11, gain=0.65):
    if not 0 <= gain <= 1:
        raise ValueError("路标增益必须在 0 到 1 之间。")
    truth = route()
    sensors = Sensors(seed)
    observations = [sensors.observe(a, b) for a, b in zip(truth, truth[1:])]
    cues = {i: cue for i, (_, cue) in enumerate(observations, 1) if cue is not None}
    # Include two actual correction frames and two frames between cues.
    events = list(cues)
    frames = [events[0], np.flatnonzero(np.all(truth == OUTBOUND[4], axis=1)).item(),
              events[2], np.flatnonzero(np.all(truth == RETURN[5], axis=1)).item()]
    snapshots = {}
    open_pair, cued_pair = RingPair(START), RingPair(START)
    odometry, calibrated, open_ring, cued_ring = [np.empty_like(truth) for _ in range(4)]
    for series in (odometry, calibrated, open_ring, cued_ring):
        series[0] = START
    for i, (step, cue) in enumerate(observations, 1):
        odometry[i] = odometry[i - 1] + step
        calibrated[i] = calibrated[i - 1] + step
        if cue is not None:
            calibrated[i] += gain * (cue - calibrated[i])
        open_ring[i] = open_pair.advance(step)
        cued_ring[i] = cued_pair.advance(step, cue, gain)
        if i in frames:
            # Store the joint firing-rate sheet only after this frame's cue update.
            power = cued_pair.activity ** 2
            x, y = power / (1 + 0.1 * power.sum(axis=1, keepdims=True))
            snapshots[i] = np.outer(y, x)
    return Replay(truth, odometry, calibrated, open_ring, cued_ring, cues, snapshots)


def decode_sheet(sheet, previous):
    # read_position expects potentials and squares them, so pass sqrt(rate).
    return read_position(np.sqrt([sheet.sum(axis=0), sheet.sum(axis=1)]), previous)


def command(estimate, target):
    """The controller receives only the readout and the current waypoint."""
    delta = np.subtract(target, estimate)
    return delta * min(1.0, SPEED * DT / max(np.linalg.norm(delta), 1e-12))


@dataclass
class Homing:
    truth: np.ndarray
    estimates: np.ndarray
    reason: str

    @property
    def error(self):
        return float(np.linalg.norm(self.truth[-1] - START))

    @property
    def success(self):
        return self.reason == "estimated_arrival" and self.error < 0.2


def home(seed=11, gain=0.65, radius=RADIUS, limit=1600):
    """Closed-loop waypoint following in a point-robot world."""
    sensors = Sensors(seed + 1, radius)
    pair = RingPair(GOAL)
    actual = [np.array(GOAL)]
    estimates = [pair.position]
    target = 1
    reason = "timeout"
    for _ in range(limit):
        delta = command(pair.position, RETURN[target])
        proposed = actual[-1] + delta
        if not clear_segment(actual[-1], proposed):
            reason = "collision"
            break
        step, cue = sensors.observe(actual[-1], proposed)
        actual.append(proposed)
        estimates.append(pair.advance(step, cue, gain))
        if np.linalg.norm(pair.position - RETURN[target]) < 0.075:
            target += 1
            if target == len(RETURN):
                reason = "estimated_arrival"
                break
    return Homing(np.array(actual), np.array(estimates), reason)


BLUE = "#275fa7"
ORANGE = "#c65317"
GREEN = "#007a6c"
INK = cann.INK
label = cann.label


def map_axes(axis):
    for x, y in WALLS:
        axis.add_patch(patches.Rectangle((x, y), 1, 1, color="#d4dee6", lw=0))
    axis.set(xlim=(0, SIDE), ylim=(SIDE, 0), aspect="equal", xlabel="x (m)", ylabel="y (m)")
    axis.set_xticks(range(0, 21, 5))
    axis.set_yticks(range(0, 21, 5))
    axis.scatter(*LANDMARKS.T, s=105, edgecolor=INK, marker="o", facecolor="white", lw=1.2, zorder=2)
    axis.text(2, 1.8, "S", color=INK, weight="bold")
    axis.text(18.1, 19.55, "G", color=INK, weight="bold")


def map_figure(run, output):
    fig = Figure(figsize=(10.5, 5.95), layout="constrained")
    axes = fig.subplots(1, 2)
    for ax, trace, color, title in (
        (axes[0], run.open_ring, ORANGE, label("双环开环", "Open-loop rings")),
        (axes[1], run.cued_ring, GREEN, label("双环 + 路标", "Rings + cues")),
    ):
        map_axes(ax)
        ax.set_title(title, loc="left", color=color)
        ax.plot(*run.truth.T, color=BLUE, lw=2.6, alpha=0.88)
        ax.plot(*trace.T, color=color, lw=1.75, ls="--")
        for letter, i, offset in zip("ABCD", run.snapshots, [(-12, -19), (11, 2), (-24, 6), (0, -20)]):
            ax.scatter(*trace[i], c=color, s=42, edgecolor="white", lw=1, zorder=4)
            ax.annotate(letter, trace[i], xytext=offset, textcoords="offset points", ha="center",
                        fontsize=11, weight="bold", color=color)
    fig.suptitle(label("蓝线为实际位置，虚线为估计，空心圆为路标",
                       "Actual path in blue, estimates dashed, landmarks circled"), fontsize=14)
    fig.savefig(output / "traj_compare.png", bbox_inches="tight", pad_inches=0.13)


def error_figure(run, output):
    errors = run.errors()
    fig = Figure(figsize=(10, 4.7), layout="constrained")
    ax = fig.subplots()
    for i in run.cues:
        ax.axvline(run.time[i], color="#99aabc", lw=1, ls=":")
    for key, color, title in (
        ("open_ring", ORANGE, label("开环", "Open loop")),
        ("cued_ring", GREEN, label("路标校正", "With cues")),
    ):
        ax.plot(run.time, errors[key], lw=2, c=color, label=title)
        frames = list(run.snapshots)
        ax.scatter(run.time[frames], errors[key][frames], c=color, edgecolor="white", lw=1, s=43, zorder=4)
    # Plot matched scalar controls at sparse intervals so overlap remains visible.
    for key in ("odometry", "calibrated"):
        ax.scatter(run.time[::40], errors[key][::40], marker="o", facecolor="none",
                   edgecolor=INK, lw=0.9, s=20, zorder=3,
                   label=label("同输入里程计", "Matched odometry") if key == "odometry" else None)
    high = max(errors["open_ring"].max(), errors["cued_ring"].max())
    for letter, i in zip("ABCD", run.snapshots):
        ax.text(run.time[i], high * 1.04, f"{letter}\n{run.time[i]:.1f} s", ha="center",
                weight="bold", fontsize=10, color=INK)
    ax.set(xlim=(0, run.time[-1]), ylim=(-0.01, high * 1.26), xlabel=label("时间 (s)", "Time (s)"),
           ylabel=label("同帧位置误差 (m)", "Position error (m)"))
    ax.set_title(label("每条竖虚线代表一次路标观测", "Vertical lines mark cue arrivals"), loc="left")
    ax.grid(axis="y", alpha=0.19)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.33), ncol=3, fontsize=10)
    fig.savefig(output / "error_curve.png")


def activity_figure(run, output):
    fig = Figure(figsize=(9.6, 8.7), layout="constrained")
    axes = fig.subplots(2, 2)
    scale = max(sheet.max() for sheet in run.snapshots.values())
    half_cell = SIDE / (2 * cann.N)
    extent = (-half_cell, SIDE - half_cell, SIDE - half_cell, -half_cell)
    for ax, letter, (i, sheet) in zip(axes.flat, "ABCD", run.snapshots.items()):
        position = decode_sheet(sheet, run.cued_ring[i - 1])
        np.testing.assert_allclose(position, run.cued_ring[i], atol=1e-8, rtol=0)
        image = ax.imshow(sheet / scale, cmap="magma", vmin=0, vmax=1, extent=extent,
                          origin="upper", interpolation="bilinear")
        ax.scatter(*(position % SIDE), marker="+", color=INK, s=125, lw=2)
        ax.set_title(f"{letter}    {run.time[i]:.1f} s     ({position[0]:.2f}, {position[1]:.2f}) m",
                     loc="left", fontsize=11)
        ax.set(xticks=range(0, 21, 5), yticks=range(0, 21, 5), xlabel="x (m)", ylabel="y (m)")
    fig.colorbar(image, ax=axes, shrink=0.65, label=label("相对活动强度", "Relative activity"))
    fig.suptitle(label("校正分支的双环联合活动   + 为解码位置",
                       "Joint activity of the cued rings   + decoded position"), fontsize=14)
    fig.savefig(output / "bump_snapshots.png")


def homing_figure(trials, output):
    fig = Figure(figsize=(10, 5.4), layout="constrained")
    left, right = fig.subplots(1, 2, width_ratios=(1.25, 1))
    map_axes(left)
    left.set_title(label("回家路径与终点", "Return to home"), loc="left")
    left.plot(*np.asarray(RETURN).T, ls=":", color=INK, lw=1.6, label=label("航点", "Waypoints"))
    right.set_title(label("停车时的真实位置", "Actual stopping positions"), loc="left")
    right.set(aspect="equal", xlabel="x (m)", ylabel="y (m)")
    right.add_patch(patches.Circle(START, 0.2, facecolor="#e2f2ed", edgecolor=GREEN, ls="--"))
    right.scatter(*START, marker="+", s=130, color=INK, lw=2)
    right.text(1.5, 1.37, label("起点", "Home"), color=INK, ha="center")
    for (radius, result), color in zip(trials.items(), (GREEN, ORANGE)):
        left.plot(*result.truth.T, color=color, lw=1.6, ls="-" if radius == RADIUS else "--",
                  label=f"R = {radius:g} m")
        right.scatter(*result.truth[-1], color=color, s=55, zorder=4)
        status = label("到达", "Arrived") if result.success else label("未到达", "Missed")
        right.annotate(f"R = {radius:g} m\n{status}   {result.error:.3f} m", result.truth[-1], xytext=(13, 3),
                       textcoords="offset points", color=color, weight="bold", fontsize=10)
    stops = np.array([result.truth[-1] for result in trials.values()])
    right.set(xlim=(min(1.23, stops[:, 0].min() - 0.1), max(2.05, stops[:, 0].max() + 0.28)),
              ylim=(max(1.99, stops[:, 1].max() + 0.15), min(1.23, stops[:, 1].min() - 0.15)))
    right.grid(alpha=0.2)
    left.legend(loc="upper left", bbox_to_anchor=(0, -0.13), ncol=3, fontsize=9)
    fig.suptitle(label("同一控制器，两种路标可见半径 R   ·   虚线圆内为到家区",
                       "Two visibility radii R   ·   dashed circle marks arrival zone"), fontsize=14)
    fig.savefig(output / "homing.png", bbox_inches="tight", pad_inches=0.14)


def summary(run, trials, seed, gain):
    errors = run.errors()
    frames = []
    for letter, (i, sheet) in zip("ABCD", run.snapshots.items()):
        pos = decode_sheet(sheet, run.cued_ring[i - 1])
        frames.append({"label": letter, "step": int(i), "time_s": round(i * DT, 1),
                       "cue": i in run.cues, "truth_m": run.truth[i].tolist(),
                       "decoded_m": pos.tolist(), "error_m": float(errors["cued_ring"][i])})
    return {
        "seed": seed, "gain": gain, "steps": len(run.truth) - 1, "dt_s": DT,
        "velocity_bias": BIAS, "velocity_sd_m_s": VELOCITY_SD, "cue_sd_m": CUE_SD,
        "cue_radius_m": RADIUS, "home_seed": seed + 1,
        "cue_steps": list(run.cues), "snapshots": frames,
        "errors_m": {name: {"mean": float(values[1:].mean()), "end": float(values[-1]),
                            "maximum": float(values.max())} for name, values in errors.items()},
        "homing": [{"radius_m": radius, "steps": len(result.truth) - 1,
                    "reason": result.reason, "success": result.success, "actual_error_m": result.error,
                    "estimated_error_m": float(np.linalg.norm(result.estimates[-1] - START))}
                   for radius, result in trials.items()],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--gain", type=float, default=0.65)
    parser.add_argument("--output", type=Path, help="新的输出目录")
    args = parser.parse_args()
    output = args.output or Path("g2-lab-runs") / f"maze-{datetime.now():%Y%m%d-%H%M%S-%f}"
    if output.exists():
        parser.error("请指定尚未使用的输出目录。")
    run = replay(args.seed, args.gain)
    trials = {radius: home(args.seed, args.gain, radius) for radius in (RADIUS, 0.35)}
    metrics = summary(run, trials, args.seed, args.gain)
    output.mkdir(parents=True, exist_ok=False)
    with mpl.rc_context(cann.STYLE):
        map_figure(run, output)
        error_figure(run, output)
        activity_figure(run, output)
        homing_figure(trials, output)
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for item in metrics["homing"]:
        task = "回家任务" if item["radius_m"] == RADIUS else "缩短路标可见距离的挑战"
        status = "通过" if item["success"] else "未通过"
        print(f"{task} · {status}   R={item['radius_m']} m   {item['steps']} 步   "
              f"success={item['success']}   error={item['actual_error_m']:.3f} m")
    for key, values in metrics["errors_m"].items():
        print(f"{key:12s}  mean {values['mean']:.3f} m   end {values['end']:.3f} m")
    print(output.resolve())


if __name__ == "__main__":
    main()
