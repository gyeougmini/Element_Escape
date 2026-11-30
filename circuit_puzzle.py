import math
import random

from pico2d import *

from collision import collide
from electric import ELECTRIC_IMAGE, LAUNCH_SIZE, LAUNCH_FRAMES, LAUNCH_CLIP_BOTTOM

# 수용액 회로실의 퍼즐 장치들 (모두 circuit_bg.png 기준 좌표를 받아 캔버스 좌표로 바꿔 씀)
#   배수 홈: 물을 맞히면 6초 동안 물이 참. 물이 찬 동안 전기를 맞히면 전류가 홈 -> 유리 밑 전선 -> 스위치로 흘러감
#   스위치: 강화 유리 부스 안이라 직접 맞힐 수 없음. 전류가 닿으면 켜지고 코일 위 전구가 빛남
#   물웅덩이: 물 위로 전기가 날아오면 웅덩이 전체에 전기가 흐름 (장갑 쥐 감전 체인의 시작점)
OVERLAY_DIR = 'sprite_sheet/sprit_sheet_object/'

# electric.png의 번개 줄기(가로로 긴 줄)와 작은 스파크 (pico2d는 아래쪽이 원점)
BOLT_CLIP = (0, 68, 256, 24)
SPARK_SIZE, SPARK_FRAMES = 64, 4

WATER_COLOR = (70, 150, 215)
WATER_HIGHLIGHT = (170, 220, 245)
CURRENT_COLOR = (255, 215, 70)
CURRENT_CORE = (255, 250, 210)


class Electric:
    """전기 그림을 그리는 도구: 두 점 사이 번개 줄기, 스파크"""
    image = None

    @staticmethod
    def load():
        if Electric.image is None:
            Electric.image = load_image(ELECTRIC_IMAGE)
        return Electric.image

    @staticmethod
    def bolt(x1, y1, x2, y2, thickness=16):
        length = math.hypot(x2 - x1, y2 - y1)
        if length < 1:
            return
        angle = math.atan2(y2 - y1, x2 - x1)
        flip = 'v' if random.random() < 0.5 else ''  # 매번 모양이 달라 보이게
        Electric.load().clip_composite_draw(*BOLT_CLIP, angle, flip, (x1 + x2) / 2, (y1 + y2) / 2,
                                            length, thickness)

    @staticmethod
    def spark(x, y, scale=0.6, frame=None):
        frame = random.randrange(SPARK_FRAMES) if frame is None else frame
        size = SPARK_SIZE * scale
        Electric.load().clip_draw(frame * SPARK_SIZE, 0, SPARK_SIZE, SPARK_SIZE, x, y, size, size)

    @staticmethod
    def flash(x, y, frame, scale=1.0):
        size = LAUNCH_SIZE * scale
        Electric.load().clip_draw(frame * LAUNCH_SIZE, LAUNCH_CLIP_BOTTOM, LAUNCH_SIZE, LAUNCH_SIZE, x, y, size, size)


def to_canvas_box(background, box):
    left, top, right, bottom = box
    return (background.to_canvas_x(left), background.to_canvas_y(bottom),
            background.to_canvas_x(right), background.to_canvas_y(top))
