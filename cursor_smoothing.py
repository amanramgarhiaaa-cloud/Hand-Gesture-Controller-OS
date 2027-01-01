"""Pure-Python adaptive One Euro filter; independent of the webcam and OS."""
import math
import config

def alpha(cutoff, dt):
    return 1.0 / (1.0 + 1.0 / (2.0 * math.pi * cutoff * dt))

class OneEuro:
    def __init__(self):
        self.reset()

    def reset(self):
        self.t = self.raw = self.value = None
        self.derivative = 0.0

    def update(self, value, now):
        if self.t is None:
            self.t = now
            self.raw = self.value = value
            return value
        dt = max(0.001, min(0.2, now - self.t))
        speed = (value - self.raw) / dt
        a = alpha(config.FILTER_D_CUTOFF, dt)
        self.derivative += a * (speed - self.derivative)
        cutoff = config.FILTER_MIN_CUTOFF + config.FILTER_BETA * abs(self.derivative)
        self.value += alpha(cutoff, dt) * (value - self.value)
        self.t, self.raw = now, value
        return self.value

class CursorSmoother:
    def __init__(self):
        self.x, self.y = OneEuro(), OneEuro()
        self.last = None

    def reset(self):
        self.x.reset()
        self.y.reset()
        self.last = None

    def update(self, x, y, now):
        result = (self.x.update(x, now), self.y.update(y, now))
        if self.last is None or math.dist(self.last, result) >= config.CURSOR_DEAD_ZONE:
            self.last = result
        return tuple(round(v) for v in self.last)

def screen_position(point, width, height):
    def map_axis(v, margin, size):
        ratio = max(0.0, min(1.0, (v - margin) / (1 - 2 * margin)))
        inset = min(config.CURSOR_SCREEN_INSET, (size - 1) / 2)
        return inset + ratio * (size - 1 - 2 * inset)
    return (map_axis(point[0], config.CURSOR_MARGIN_X, width),
            map_axis(point[1], config.CURSOR_MARGIN_Y, height))
