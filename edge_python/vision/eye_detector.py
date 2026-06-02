"""
智能健康桌面管家 - 闭眼 / 疲劳闭眼检测模块

功能：
1. 使用 MediaPipe Face Mesh 检测人脸关键点。
2. 根据眼睛关键点计算 EAR（Eye Aspect Ratio，眼睛纵横比）。
3. 判断睁眼 / 闭眼 / 疲劳闭眼。
4. 统计眨眼次数。

安装依赖：
    pip install mediapipe opencv-python

说明：
    该模块不单独控制摄像头，推荐接入 pose_detector.py，
    由 pose_detector 读取同一帧图像后调用 EyeDetector.analyze_frame(frame)。
"""

from __future__ import annotations

from collections import deque
from typing import Dict, Optional, Tuple
import math
import time

try:
    from . import eye_config as cfg
except ImportError:
    import eye_config as cfg


# MediaPipe Face Mesh 常用眼部关键点
# 每只眼取 6 个点用于 EAR 计算
# EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)
LEFT_EYE_IDX = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_IDX = [33, 160, 158, 133, 153, 144]


class EyeDetector:
    def __init__(self) -> None:
        self.face_mesh = None
        self.mp_face_mesh = None
        self.available = False
        self._import_error: Optional[str] = None

        self.ear_history: deque[float] = deque(maxlen=cfg.EAR_SMOOTH_WINDOW_SIZE)

        self.eyes_closed = False
        self.closed_start_time: Optional[float] = None
        self.closed_eye_seconds = 0.0
        self.blink_count = 0

        self._last_update_time = time.time()

        self._init_mediapipe()

    def _init_mediapipe(self) -> None:
        if not cfg.ENABLE_EYE_DETECTION:
            self.available = False
            self._import_error = "eye detection disabled"
            return

        try:
            import mediapipe as mp
        except ImportError as exc:
            self.available = False
            self._import_error = "缺少 mediapipe，请运行：pip install mediapipe"
            return

        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            max_num_faces=cfg.MAX_NUM_FACES,
            refine_landmarks=cfg.REFINE_LANDMARKS,
            min_detection_confidence=cfg.MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=cfg.MIN_TRACKING_CONFIDENCE,
        )
        self.available = True

    def analyze_frame(self, frame) -> Dict[str, object]:
        """
        输入 OpenCV BGR 图像，输出眼睛状态。

        返回示例：
            {
                "face_detected": True,
                "eyes_closed": False,
                "closed_eye_seconds": 0.0,
                "blink_count": 3,
                "eye_status": "normal",
                "ear": 0.28
            }
        """
        now = time.time()
        dt = max(now - self._last_update_time, 0.0)
        self._last_update_time = now

        if not self.available or self.face_mesh is None:
            return self._unknown_result(error=self._import_error or "eye detector unavailable")

        try:
            import cv2
        except ImportError:
            return self._unknown_result(error="缺少 opencv-python")

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(rgb)

        if not results.multi_face_landmarks:
            self._reset_closed_state()
            return {
                "face_detected": False,
                "eyes_closed": False,
                "closed_eye_seconds": 0.0,
                "blink_count": self.blink_count,
                "eye_status": "unknown",
                "ear": None,
            }

        h, w = frame.shape[:2]
        landmarks = results.multi_face_landmarks[0].landmark

        left_eye = self._extract_points(landmarks, LEFT_EYE_IDX, w, h)
        right_eye = self._extract_points(landmarks, RIGHT_EYE_IDX, w, h)

        left_ear = self._calculate_ear(left_eye)
        right_ear = self._calculate_ear(right_eye)
        ear = (left_ear + right_ear) / 2.0

        self.ear_history.append(ear)
        smooth_ear = sum(self.ear_history) / len(self.ear_history)

        currently_closed = smooth_ear < cfg.EAR_CLOSED_THRESHOLD
        self._update_eye_state(currently_closed=currently_closed, now=now)

        eye_status = self._choose_eye_status()

        return {
            "face_detected": True,
            "eyes_closed": self.eyes_closed,
            "closed_eye_seconds": round(self.closed_eye_seconds, 2),
            "blink_count": self.blink_count,
            "eye_status": eye_status,
            "ear": round(smooth_ear, 3),
        }

    def draw_debug(self, frame, eye_result: Dict[str, object]) -> None:
        """
        在画面上绘制眼睛状态调试信息。
        """
        if not cfg.DRAW_EYE_DEBUG:
            return

        try:
            import cv2
        except ImportError:
            return

        ear = eye_result.get("ear")
        eye_status = eye_result.get("eye_status", "unknown")
        closed_seconds = eye_result.get("closed_eye_seconds", 0)

        text = f"eye={eye_status} EAR={ear} closed={closed_seconds}s"
        cv2.putText(
            frame,
            text,
            (20, 80),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (255, 255, 0),
            2,
        )

    def _extract_points(self, landmarks, indices, image_width: int, image_height: int):
        points = []
        for idx in indices:
            lm = landmarks[idx]
            points.append((lm.x * image_width, lm.y * image_height))
        return points

    def _calculate_ear(self, eye_points) -> float:
        p1, p2, p3, p4, p5, p6 = eye_points

        vertical_1 = self._distance(p2, p6)
        vertical_2 = self._distance(p3, p5)
        horizontal = self._distance(p1, p4)

        if horizontal <= 1e-6:
            return 0.0

        return (vertical_1 + vertical_2) / (2.0 * horizontal)

    def _distance(self, p1, p2) -> float:
        return math.hypot(p1[0] - p2[0], p1[1] - p2[1])

    def _update_eye_state(self, currently_closed: bool, now: float) -> None:
        if currently_closed:
            if not self.eyes_closed:
                self.eyes_closed = True
                self.closed_start_time = now
                self.closed_eye_seconds = 0.0
            else:
                assert self.closed_start_time is not None
                self.closed_eye_seconds = now - self.closed_start_time
        else:
            if self.eyes_closed and self.closed_start_time is not None:
                duration = now - self.closed_start_time

                # 普通眨眼：闭眼时间在合理范围内
                if cfg.MIN_BLINK_SECONDS <= duration <= cfg.MAX_BLINK_SECONDS:
                    self.blink_count += 1

            self._reset_closed_state(keep_blink_count=True)

    def _choose_eye_status(self) -> str:
        if self.eyes_closed and self.closed_eye_seconds >= cfg.EYE_CLOSED_WARNING_SECONDS:
            return "fatigue_warning"

        if self.eyes_closed:
            return "eyes_closed"

        return "normal"

    def _reset_closed_state(self, keep_blink_count: bool = True) -> None:
        self.eyes_closed = False
        self.closed_start_time = None
        self.closed_eye_seconds = 0.0

        if not keep_blink_count:
            self.blink_count = 0

    def _unknown_result(self, error: Optional[str] = None) -> Dict[str, object]:
        return {
            "face_detected": False,
            "eyes_closed": False,
            "closed_eye_seconds": 0.0,
            "blink_count": self.blink_count,
            "eye_status": "unknown",
            "ear": None,
            "eye_error": error,
        }

    def close(self) -> None:
        if self.face_mesh is not None:
            self.face_mesh.close()
            self.face_mesh = None


def run_eye_demo(camera_index: int = 0) -> None:
    """
    单独测试闭眼检测模块。
    """
    import cv2

    detector = EyeDetector()
    cap = cv2.VideoCapture(camera_index)

    if not cap.isOpened():
        raise RuntimeError(f"无法打开摄像头：camera_index={camera_index}")

    print("闭眼检测 demo 启动。按 q 退出。")

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                continue

            result = detector.analyze_frame(frame)
            detector.draw_debug(frame, result)

            cv2.imshow("SmartHealthDesk Eye Detection", frame)
            print(result)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:
        detector.close()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run_eye_demo()
