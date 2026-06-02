"""
智能健康桌面管家 - 闭眼 / 疲劳检测配置

本模块基于 MediaPipe Face Mesh 人脸关键点实现眼睛状态检测。
核心指标：EAR（Eye Aspect Ratio，眼睛纵横比）

EAR 越小，说明上下眼睑距离越小，越可能闭眼。
"""

# 是否启用闭眼检测
ENABLE_EYE_DETECTION = True

# MediaPipe Face Mesh 配置
MAX_NUM_FACES = 1
REFINE_LANDMARKS = True
MIN_DETECTION_CONFIDENCE = 0.5
MIN_TRACKING_CONFIDENCE = 0.5

# EAR 阈值
# 一般 0.18~0.25 之间可调。
# 如果睁眼也被判断为闭眼：调小一点，例如 0.18
# 如果闭眼检测不出来：调大一点，例如 0.24
EAR_CLOSED_THRESHOLD = 0.21

# 连续闭眼多久认为疑似疲劳，单位秒
# 演示阶段建议 1.5~2 秒，正式使用可 2~3 秒。
EYE_CLOSED_WARNING_SECONDS = 6.0

# 眨眼最短持续时间，单位秒。
# 小于这个时间的闭眼不计入眨眼，避免误判。
MIN_BLINK_SECONDS = 0.08

# 眨眼最长持续时间，单位秒。
# 超过这个时间更像是闭眼休息，不算普通眨眼。
MAX_BLINK_SECONDS = 0.6

# 平滑窗口大小，避免单帧误判
EAR_SMOOTH_WINDOW_SIZE = 5

# 是否在画面上绘制 EAR 和眼睛状态
DRAW_EYE_DEBUG = True
