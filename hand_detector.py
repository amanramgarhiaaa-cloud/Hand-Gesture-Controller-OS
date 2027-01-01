"""One-hand tracking, using the MediaPipe Solutions API from the original project."""
import cv2
import mediapipe as mp
import config
from hand_pose import from_landmarks

class HandDetector:
    def __init__(self):
        if not hasattr(mp, "solutions"):
            raise RuntimeError("MediaPipe Solutions missing. Install the pinned requirements in a fresh Python 3.11 environment.")
        self.mp_hands = mp.solutions.hands
        self.draw = mp.solutions.drawing_utils
        self.hands = self.mp_hands.Hands(
            static_image_mode=False, max_num_hands=1,
            min_detection_confidence=config.DETECTION_CONFIDENCE,
            min_tracking_confidence=config.TRACKING_CONFIDENCE)

    def process_frame(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self.hands.process(rgb)
        if not results.multi_hand_landmarks:
            return frame, None
        hand = results.multi_hand_landmarks[0]
        self.draw.draw_landmarks(
            frame, hand, self.mp_hands.HAND_CONNECTIONS,
            self.draw.DrawingSpec(color=(225, 205, 77), thickness=2, circle_radius=3),
            self.draw.DrawingSpec(color=(192, 155, 60), thickness=2))
        h, w = frame.shape[:2]
        pose = from_landmarks(hand.landmark, w, h)
        if pose:
            x, y = (round(pose.index[0]*w), round(pose.index[1]*h))
            cv2.circle(frame, (x, y), 8, (255, 220, 90), 2)
        return frame, pose

    def close(self):
        self.hands.close()
