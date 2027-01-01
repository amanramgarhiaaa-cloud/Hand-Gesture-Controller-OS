"""Landmark geometry and pose classification, without platform dependencies."""
from dataclasses import dataclass
import math
import config

@dataclass(frozen=True)
class HandPose:
    fingers: tuple  # index, middle, ring, pinky (thumb intentionally ignored)
    index: tuple    # normalized camera position
    palm_y: float
    pinch: float
    index_reachable: bool
    palm_x: float = None
    thumb_up: bool = False

def angle(a, b, c):
    u = tuple(x-y for x,y in zip(a,b))
    v = tuple(x-y for x,y in zip(c,b))
    length = math.sqrt(sum(x*x for x in u) * sum(x*x for x in v))
    if length < 1e-9:
        return 0
    cosine = sum(x*y for x,y in zip(u,v)) / length
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))

def from_landmarks(landmarks, width, height):
    # MediaPipe x/z are scaled by frame width, y by frame height.
    p = [(lm.x * width, lm.y * height, lm.z * width) for lm in landmarks]
    q = [v[:2] for v in p]
    palm_scale = (math.dist(q[0], q[9]) + math.dist(q[5], q[17])) / 2
    if palm_scale < 12:
        return None
    extended = []
    for mcp in (5, 9, 13, 17):
        pip, dip, tip = mcp+1, mcp+2, mcp+3
        extended.append(angle(p[mcp], p[pip], p[tip]) > 150
                        and angle(p[pip], p[dip], p[tip]) > 145
                        and math.dist(p[0], p[tip]) > 1.05*math.dist(p[0], p[pip]))
    reach = (math.dist(p[0], p[8]) > config.PINCH_INDEX_REACH*math.dist(p[0], p[6])
             and math.dist(q[5], q[8]) > 0.45*palm_scale)
    # A deliberate upward-pointing thumb with the other fingers folded.
    # Joint angles and palm-relative distances avoid handedness assumptions.
    thumb_up = (not any(extended)
                and angle(p[2], p[3], p[4]) > 145
                and angle(p[1], p[2], p[4]) > 125
                and q[3][1] - q[4][1] > 0.09 * palm_scale
                and q[9][1] - q[4][1] > 0.30 * palm_scale
                and math.dist(q[4], q[9]) > 0.90 * palm_scale
                and math.dist(q[4], q[8]) > config.PINCH_OPEN * palm_scale)
    return HandPose(tuple(extended), (landmarks[8].x, landmarks[8].y),
                    (landmarks[0].y + landmarks[9].y)/2,
                    math.dist(q[4], q[8])/palm_scale, reach,
                    (landmarks[0].x + landmarks[9].x)/2, thumb_up)

def classify(pose):
    if pose is None:
        return "NO HAND"
    i, m, r, p = pose.fingers
    if not any(pose.fingers) and pose.thumb_up:
        return "WINDOW MENU"
    if not (m or r or p):
        if i or (pose.index_reachable and pose.pinch < config.PINCH_OPEN):
            return "CURSOR"
        return "IDLE"  # closed fist or curled fingers: never an OS command
    if i and not m and not r and p:
        return "DOUBLE CLICK"
    if i and not m and r and not p:
        return "RIGHT CLICK"
    if i and m and not r and not p:
        return "SCROLL"
    if i and m and r and not p:
        return "VOLUME"
    if i and m and r and p:
        return "BRIGHTNESS"
    return "IDLE"
