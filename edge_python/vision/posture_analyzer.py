"""
智能健康桌面管家 - 姿态分析模块
"""

from __future__ import annotations

import math
from collections import deque, Counter
from typing import Dict, List, Optional, Sequence, Tuple

try:
    from . import posture_config as cfg
except ImportError:
    import posture_config as cfg


NOSE = 0
LEFT_EYE = 1
RIGHT_EYE = 2
LEFT_EAR = 3
RIGHT_EAR = 4
LEFT_SHOULDER = 5
RIGHT_SHOULDER = 6
LEFT_HIP = 11
RIGHT_HIP = 12

Keypoint = Tuple[float, float, float]


class PostureAnalyzer:
    def __init__(self) -> None:
        self.status_history: deque[str] = deque(maxlen=cfg.SMOOTH_WINDOW_SIZE)
        self.last_keypoints_norm: Optional[List[Tuple[float, float]]] = None
        self.head_down_seconds = 0
        self.static_seconds = 0
        self.lying_seconds = 0

        self.static_limit = cfg.DEMO_STATIC_SECONDS if cfg.USE_DEMO_THRESHOLDS else cfg.STATIC_SECONDS
        self.lying_limit = cfg.DEMO_LYING_SECONDS if cfg.USE_DEMO_THRESHOLDS else cfg.LYING_SECONDS

    def analyze(
        self,
        keypoints: Optional[Sequence[Sequence[float]]],
        bbox: Optional[Sequence[float]] = None,
        person_confidence: float = 0.0,
        dt_seconds: int = 1,
    ) -> Dict[str, object]:
        if not keypoints or bbox is None or person_confidence < cfg.PERSON_CONF_THRESHOLD:
            self._reset_when_absent()
            return self._result(False, False, "absent", person_confidence)

        points = self._normalize_keypoints(keypoints)
        if len(points) < 17:
            return self._result(True, False, "unknown", person_confidence)

        x1, y1, x2, y2 = [float(v) for v in bbox]
        box_height = max(y2 - y1, 1.0)

        head_down = self._is_head_down(points, box_height)
        hunch_back = self._is_hunch_back(points)
        movement_score = self._movement_score(points, box_height)

        long_static_now = movement_score is not None and movement_score < cfg.STATIC_MOVEMENT_THRESHOLD

        if head_down:
            self.head_down_seconds += dt_seconds
        else:
            self.head_down_seconds = 0

        if long_static_now:
            self.static_seconds += dt_seconds
        else:
            self.static_seconds = 0

        lying_candidate = head_down and self.static_seconds >= self.lying_limit
        if lying_candidate:
            self.lying_seconds += dt_seconds
        else:
            self.lying_seconds = 0

        long_static = self.static_seconds >= self.static_limit
        lying_on_desk = self.lying_seconds >= self.lying_limit

        raw_status = self._choose_status(head_down, hunch_back, lying_on_desk, long_static)
        posture_status = self._smooth_status(raw_status)
        self.last_keypoints_norm = [(p[0], p[1]) for p in points]

        return self._result(
            person_detected=True,
            pose_detected=True,
            posture_status=posture_status,
            confidence=person_confidence,
            head_down=head_down,
            hunch_back=hunch_back,
            lying_on_desk=lying_on_desk,
            long_static=long_static,
            movement_score=movement_score,
            head_down_seconds=self.head_down_seconds,
            static_seconds=self.static_seconds,
        )

    def _normalize_keypoints(self, keypoints: Sequence[Sequence[float]]) -> List[Keypoint]:
        points: List[Keypoint] = []
        for item in keypoints:
            x = float(item[0]) if len(item) >= 1 else 0.0
            y = float(item[1]) if len(item) >= 2 else 0.0
            conf = float(item[2]) if len(item) >= 3 else 1.0
            points.append((x, y, conf))
        return points

    def _valid(self, points: Sequence[Keypoint], idx: int) -> bool:
        return idx < len(points) and points[idx][2] >= cfg.KEYPOINT_CONF_THRESHOLD

    def _point(self, points: Sequence[Keypoint], idx: int) -> Optional[Tuple[float, float]]:
        if not self._valid(points, idx):
            return None
        return points[idx][0], points[idx][1]

    def _mean_point(self, points: Sequence[Keypoint], indices: Sequence[int]) -> Optional[Tuple[float, float]]:
        valid_points = [self._point(points, idx) for idx in indices]
        valid_points = [p for p in valid_points if p is not None]
        if not valid_points:
            return None
        x = sum(p[0] for p in valid_points) / len(valid_points)
        y = sum(p[1] for p in valid_points) / len(valid_points)
        return x, y

    def _is_head_down(self, points: Sequence[Keypoint], box_height: float) -> bool:
        head_center = self._mean_point(points, [NOSE, LEFT_EYE, RIGHT_EYE, LEFT_EAR, RIGHT_EAR])
        shoulder_center = self._mean_point(points, [LEFT_SHOULDER, RIGHT_SHOULDER])
        if head_center is None or shoulder_center is None:
            return False
        vertical_distance = shoulder_center[1] - head_center[1]
        ratio = vertical_distance / max(box_height, 1.0)
        return ratio < cfg.HEAD_DOWN_RATIO

    def _is_hunch_back(self, points: Sequence[Keypoint]) -> bool:
        shoulder_center = self._mean_point(points, [LEFT_SHOULDER, RIGHT_SHOULDER])
        hip_center = self._mean_point(points, [LEFT_HIP, RIGHT_HIP])
        if shoulder_center is None or hip_center is None:
            return False

        dx = shoulder_center[0] - hip_center[0]
        dy = hip_center[1] - shoulder_center[1]
        if abs(dy) < 1e-6:
            return False

        angle = abs(math.degrees(math.atan2(dx, dy)))
        return angle > cfg.TORSO_ANGLE_THRESHOLD

    def _movement_score(self, points: Sequence[Keypoint], box_height: float) -> Optional[float]:
        current = [(p[0], p[1]) for p in points]
        if self.last_keypoints_norm is None:
            return None
        distances = [
            math.hypot(x1 - x2, y1 - y2) / max(box_height, 1.0)
            for (x1, y1), (x2, y2) in zip(current, self.last_keypoints_norm)
        ]
        if not distances:
            return None
        return sum(distances) / len(distances)

    def _choose_status(self, head_down: bool, hunch_back: bool, lying_on_desk: bool, long_static: bool) -> str:
        if lying_on_desk:
            return "lying_on_desk"
        if long_static:
            return "long_static"
        if head_down:
            return "head_down"
        if hunch_back:
            return "hunch_back"
        return "normal"

    def _smooth_status(self, status: str) -> str:
        self.status_history.append(status)
        return Counter(self.status_history).most_common(1)[0][0]

    def _reset_when_absent(self) -> None:
        self.status_history.clear()
        self.last_keypoints_norm = None
        self.head_down_seconds = 0
        self.static_seconds = 0
        self.lying_seconds = 0

    def _result(
        self,
        person_detected: bool,
        pose_detected: bool,
        posture_status: str,
        confidence: float,
        head_down: bool = False,
        hunch_back: bool = False,
        lying_on_desk: bool = False,
        long_static: bool = False,
        movement_score: Optional[float] = None,
        head_down_seconds: int = 0,
        static_seconds: int = 0,
    ) -> Dict[str, object]:
        return {
            "person_detected": person_detected,
            "pose_detected": pose_detected,
            "head_down": head_down,
            "hunch_back": hunch_back,
            "lying_on_desk": lying_on_desk,
            "long_static": long_static,
            "posture_status": posture_status,
            "confidence": round(float(confidence), 3),
            "movement_score": None if movement_score is None else round(float(movement_score), 4),
            "head_down_seconds": head_down_seconds,
            "static_seconds": static_seconds,
        }
