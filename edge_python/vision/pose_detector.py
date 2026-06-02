"""
智能健康桌面管家 - YOLOv8 姿态检测模块 + 闭眼检测集成版 v1.1

v1.1 修复：
低头时眼睛容易被遮挡，MediaPipe 可能误判为闭眼。
因此当 posture_status=head_down / lying_on_desk 时，将 eye_status 降级为 eye_occluded，
不触发 fatigue_warning。
"""

from __future__ import annotations

from typing import Dict, Optional

try:
    from . import posture_config as cfg
    from .posture_analyzer import PostureAnalyzer
    from .eye_detector import EyeDetector
except ImportError:
    import posture_config as cfg
    from posture_analyzer import PostureAnalyzer
    from eye_detector import EyeDetector


class PoseDetector:
    def __init__(
        self,
        model_path: str = cfg.POSE_MODEL_PATH,
        camera_index: int = cfg.CAMERA_INDEX,
        show_preview: bool = cfg.SHOW_PREVIEW,
        enable_eye_detection: bool = True,
    ) -> None:
        self.model_path = model_path
        self.camera_index = camera_index
        self.show_preview = show_preview
        self.enable_eye_detection = enable_eye_detection

        self.model = None
        self.cap = None
        self.analyzer = PostureAnalyzer()
        self.eye_detector = EyeDetector() if enable_eye_detection else None
        self._cv2 = None

    def start(self) -> None:
        try:
            import cv2
            from ultralytics import YOLO
        except ImportError as exc:
            raise ImportError(
                "缺少姿态检测依赖，请先运行：pip install ultralytics opencv-python"
            ) from exc

        self._cv2 = cv2
        self.model = YOLO(self.model_path)

        self.cap = cv2.VideoCapture(self.camera_index)
        if not self.cap.isOpened():
            raise RuntimeError(f"无法打开摄像头：camera_index={self.camera_index}")

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.CAMERA_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.CAMERA_HEIGHT)

    def read_status(self, dt_seconds: int = 1) -> Dict[str, object]:
        if self.cap is None or self.model is None:
            self.start()

        assert self.cap is not None
        assert self.model is not None
        assert self._cv2 is not None

        ok, frame = self.cap.read()
        if not ok or frame is None:
            pose_result = self.analyzer.analyze(
                keypoints=None,
                bbox=None,
                person_confidence=0.0,
                dt_seconds=dt_seconds,
            )
            return self._merge_eye_result(frame=None, pose_result=pose_result)

        pose_result = self._detect_one_person(frame, dt_seconds=dt_seconds)
        final_result = self._merge_eye_result(frame=frame, pose_result=pose_result)

        if self.show_preview:
            self._show_frame(frame, final_result)

        return final_result

    def _detect_one_person(self, frame, dt_seconds: int) -> Dict[str, object]:
        results = self.model(frame, verbose=False)

        if not results:
            return self.analyzer.analyze(None, None, 0.0, dt_seconds=dt_seconds)

        r = results[0]

        if r.boxes is None or len(r.boxes) == 0:
            return self.analyzer.analyze(None, None, 0.0, dt_seconds=dt_seconds)

        best_idx = self._select_best_person(r)
        if best_idx is None:
            return self.analyzer.analyze(None, None, 0.0, dt_seconds=dt_seconds)

        box = r.boxes.xyxy[best_idx].detach().cpu().tolist()
        conf = float(r.boxes.conf[best_idx].detach().cpu().item())

        if r.keypoints is None:
            return self.analyzer.analyze(None, box, conf, dt_seconds=dt_seconds)

        keypoints = r.keypoints.data[best_idx].detach().cpu().tolist()

        return self.analyzer.analyze(
            keypoints=keypoints,
            bbox=box,
            person_confidence=conf,
            dt_seconds=dt_seconds,
        )

    def _merge_eye_result(self, frame, pose_result: Dict[str, object]) -> Dict[str, object]:
        """
        合并姿态结果和闭眼检测结果。

        关键保护逻辑：
        - 低头 / 伏案状态下，眼睛容易被遮挡。
        - 这时即使 EAR 较低，也不直接认为疲劳闭眼。
        - 将 eye_status 改为 eye_occluded，交给健康逻辑按姿态风险处理。
        """
        if self.eye_detector is None or frame is None:
            eye_result = {
                "face_detected": False,
                "eyes_closed": False,
                "closed_eye_seconds": 0.0,
                "blink_count": 0,
                "eye_status": "unknown",
                "ear": None,
            }
        else:
            eye_result = self.eye_detector.analyze_frame(frame)

        merged = dict(pose_result)
        merged.update(eye_result)

        posture_status = str(merged.get("posture_status", "unknown"))

        # 低头 / 伏案时禁用闭眼疲劳触发，避免“低头遮挡眼睛 → 误判闭眼”
        if posture_status in {"head_down", "lying_on_desk"}:
            if merged.get("eye_status") in {"eyes_closed", "fatigue_warning"} or merged.get("eyes_closed"):
                merged["eye_status"] = "eye_occluded"
                merged["eyes_closed"] = False
                merged["closed_eye_seconds"] = 0.0
                merged["eye_note"] = "低头或伏案状态下眼部可能被遮挡，闭眼检测已降权"

        return merged

    def _select_best_person(self, result) -> Optional[int]:
        if result.boxes is None or len(result.boxes) == 0:
            return None

        confs = result.boxes.conf.detach().cpu().tolist()
        best_idx = max(range(len(confs)), key=lambda i: confs[i])

        if confs[best_idx] < cfg.PERSON_CONF_THRESHOLD:
            return None

        return best_idx

    def _show_frame(self, frame, status: Dict[str, object]) -> None:
        cv2 = self._cv2
        if cv2 is None:
            return

        pose_text = f"pose={status.get('posture_status', 'unknown')} conf={status.get('confidence', 0)}"
        cv2.putText(
            frame,
            pose_text,
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.85,
            (0, 255, 0),
            2,
        )

        if self.eye_detector is not None:
            self.eye_detector.draw_debug(frame, status)

        cv2.imshow("SmartHealthDesk Vision Detection", frame)
        cv2.waitKey(1)

        if cfg.SAVE_DEBUG_FRAME:
            cv2.imwrite(cfg.DEBUG_FRAME_PATH, frame)

    def stop(self) -> None:
        if self.eye_detector is not None:
            self.eye_detector.close()

        if self.cap is not None:
            self.cap.release()
            self.cap = None

        if self._cv2 is not None:
            self._cv2.destroyAllWindows()


def run_pose_demo() -> None:
    detector = PoseDetector(show_preview=True, enable_eye_detection=True)
    detector.start()

    print("姿态 + 闭眼检测 demo 启动。按 Ctrl+C 退出。")

    try:
        while True:
            status = detector.read_status(dt_seconds=1)
            print(status)
    except KeyboardInterrupt:
        print("demo 结束。")
    finally:
        detector.stop()


if __name__ == "__main__":
    run_pose_demo()
