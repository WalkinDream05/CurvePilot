"""Empirical ETS2 1.62.4.2 indicator model. Never used as a penalty threshold."""
from collections import deque
from math import pi, hypot, isfinite
from typing import NamedTuple
from time import monotonic

SIDE = 5.0
SIDE_WINDOW = 1.0
LONG_WINDOW = 1.05
WARN = .75
HIGH = .90
LEAD = .35


class Load(NamedTuple):
    lateral: float
    longitudinal: float

    @property
    def axes(self):
        # Fit to the displayed dot, not a physical friction circle. Both
        # components shrink a little with simultaneous turning and braking.
        x, z = self
        horizontal = x / SIDE * (1 - min(.22, abs(z) * .085))
        vertical = z * (.233 + min(.013, .003 * abs(z))) * (1 - min(.24, abs(x) * .08))
        return horizontal, vertical

    @property
    def fraction(self):
        return hypot(*self.axes)


def approaching(path, speed, longitudinal):
    """Find sustained bends in the next two seconds on the resolved path.

    Short spikes at lane joins are common. Require half a second of
    continuous curvature of the same sign, even through an S-bend.
    """
    v = speed / 3.6
    if not path or v < 3:
        return None
    accel = max(-3., min(1.5, longitudinal))
    index = 0
    direction = run = 0
    distance = 0.
    for tick in range(21):
        if tick:
            next_v = max(0., v + accel * .1)
            distance += (v + next_v) * .05
            v = next_v
        if v < 3 or distance > path[-1][0]:
            break
        while index + 1 < len(path) and path[index+1][0] < distance:
            index += 1
        if index + 1 >= len(path):
            break
        start, p = path[index]
        end, q = path[index+1]
        if not 0 < end-start <= 6 or start > distance:
            break
        curvature = p.k + (q.k-p.k) * ((distance-start) / (end-start))
        lateral = v*v*curvature
        sign = 1 if lateral > 0 else -1
        if abs(lateral) < 1.5 or hypot(lateral/SIDE, accel/4.5) < WARN:
            run = 0
            continue
        run = run+1 if direction == sign else 1
        direction = sign
        if run >= 6:
            return '右' if sign > 0 else '左'
    return None


class BendAlert:
    """Reject transient matches at junctions. Never hold a lost direction."""
    def __init__(self):
        self.turn = None
        self.frames = 0

    def update(self, path, speed, load):
        turn = approaching(path, speed, load.longitudinal) if load else None
        if turn != self.turn or not turn:
            self.frames = 0
        self.turn = turn
        if turn:
            self.frames = min(3, self.frames + 1)
        return turn if self.frames == 3 else None


def caution(load, advice, speed, trend=None, turn=None):
    if load is None:
        return None
    if load.fraction >= WARN:
        x, z = load.axes
        if abs(z) > abs(x):
            return '纵向 G 偏高，留意加减速'
        return '横向 G 偏高，留意转向'
    if trend and trend.fraction >= WARN and trend.fraction > load.fraction + .03:
        return '偏移正在增大，注意平稳操作'
    if abs(load.longitudinal) > 1 and abs(load.lateral) > 1 and hypot(
            load.lateral / SIDE, load.longitudinal / 4.5) >= WARN:
        return '弯中加减速，留意 G 力'
    if turn:
        return f'{turn}弯 G 力可能偏高，留意车速'
    if advice and advice.distance <= speed / 3.6 * 2 and advice.radius > 0:
        lat = (min(speed, advice.speed) / 3.6)**2 / advice.radius
        # Conservative margin for planning, separate from dot display.
        if hypot(lat / SIDE, load.longitudinal / 4.5) >= WARN:
            return '即将过弯，尽量平稳加减速'
    return None


class Meter:
    def __init__(self):
        self.history = deque(maxlen=48)
        self.reset()

    def reset(self):
        self._clear()
        self.prev = self.last = None

    def _clear(self):
        self.history.clear()
        self.load = self.trend = None

    def update(self, f, now=None):
        if f is None:
            self.reset()
            return None
        if now is None:
            now = monotonic()
        prev = self.prev
        dt = now - self.last if prev is not None else 0
        if prev is None or not .005 < dt < .42:
            self.reset()
            self.prev, self.last = f, now
            return None
        ds = hypot(f.x - prev.x, f.z - prev.z)
        da = (f.angle - prev.angle + pi) % (2*pi) - pi
        v0, v1 = prev.speed / 3.6, f.speed / 3.6
        v = (v0 + v1) / 2
        if ds < .0001 and v > 1 and dt < .2:
            return self.load
        self.prev, self.last = f, now
        if ds > max(3, dt*(v+5)*2) or abs(da) > .65 or abs(v1-v0) > max(3, dt*22):
            self._clear()
            return None
        return self.push(v0, v1, ds, da, dt, (prev.ax + f.ax) / 2)

    def _mean(self, side_window, long_window):
        elapsed = side = longitudinal = 0.
        for duration, turn, dv in self.history:
            side += turn * min(duration, max(0, side_window - elapsed))
            longitudinal += dv * min(duration, max(0, long_window - elapsed))
            elapsed += duration
            if elapsed >= max(side_window, long_window):
                break
        return Load(side / min(elapsed, side_window),
                    longitudinal / min(elapsed, long_window)), elapsed

    def push(self, v0, v1, ds, da, wall, ax=0.):
        v = (v0 + v1) * .5
        dt = ds / v if v > 1. and ds > .001 else wall
        if not .005 < dt < .42 or not all(map(isfinite, (v0,v1,ds,da,wall,ax))):
            self._clear()
            return None
        # SDK X on its own omits steady cornering. Include only a bounded
        # transient correction to the forward speed * yaw rate estimate.
        correction = max(-2., min(2., ax)) * .5 if v > 1 else 0.
        self.history.appendleft((dt, v*da/dt + correction, (v1-v0)/dt))
        avg, elapsed = self._mean(SIDE_WINDOW, LONG_WINDOW)
        self.load = avg if elapsed >= .35 else None
        self.trend = None
        if elapsed >= LONG_WINDOW and v1 > 3:
            # Retain only samples still inside the windows at t + LEAD.
            # Fill the new part with the recent average, never future frames.
            kept, _ = self._mean(SIDE_WINDOW - LEAD, LONG_WINDOW - LEAD)
            recent, _ = self._mean(.25, .25)
            self.trend = Load(kept.lateral + (recent.lateral-kept.lateral)*LEAD/SIDE_WINDOW,
                              kept.longitudinal + (recent.longitudinal-kept.longitudinal)*LEAD/LONG_WINDOW)
        return self.load

