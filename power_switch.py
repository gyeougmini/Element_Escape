from pico2d import *

import notice
from electric import ELECTRIC_IMAGE

# 전기 공격에 맞으면 켜지는 장치 (배전함, 테슬라 코일). 켜진 동안 electric.png 맨 아래 줄의 작은 스파크가 튐
SPARK_SIZE, SPARK_FRAMES, SPARK_FPS = 64, 4, 10
SPARK_CLIP_BOTTOM = 0  # 스파크 줄은 시트 맨 아래 (pico2d는 아래쪽이 원점)


class PowerSwitch:
    """지나갈 수 없는 장치. 전기 공격에 맞으면 켜지고(is_on) 스파크가 튐. 불/물에는 반응하지 않음"""
    image = None

    def __init__(self, background, box, spark_pos):
        # box: 장치의 바닥 면적 (left, top, right, bottom), spark_pos: 스파크가 튈 자리 (x, y). 둘 다 배경 이미지 기준
        if PowerSwitch.image is None:
            PowerSwitch.image = load_image(ELECTRIC_IMAGE)
        left, top, right, bottom = box
        self.bb = (background.to_canvas_x(left), background.to_canvas_y(bottom),
                   background.to_canvas_x(right), background.to_canvas_y(top))
        self.spark_x = background.to_canvas_x(spark_pos[0])
        self.spark_y = background.to_canvas_y(spark_pos[1])
        self.on = False
        self.anim_time = 0.0

    def is_on(self):
        return self.on

    def on_fire_hit(self, damage):
        """파이어볼에 맞았을 때 (금속 장치라 반응 없음). 처리하지 않았으므로 False"""
        return False

    def on_electric_hit(self, damage):
        if not self.on:
            notice.request_science('circuit')  # 처음 켠 스위치면 과학 노트
        self.on = True

    def get_obstacle(self):
        # (bb, burnable, on_hit): 전기 공격은 on_hit의 주인(self)의 on_electric_hit을 부름
        return self.bb, False, self.on_fire_hit

    def get_bb(self):
        return self.bb

    def update(self, frame_time):
        self.anim_time += frame_time

    def draw(self):
        if not self.on:
            return
        col = int(self.anim_time * SPARK_FPS) % SPARK_FRAMES
        PowerSwitch.image.clip_draw(col * SPARK_SIZE, SPARK_CLIP_BOTTOM, SPARK_SIZE, SPARK_SIZE,
                                    self.spark_x, self.spark_y)


class PowerOverlay:
    """배경 그림의 일부를 '전기가 들어온' 모습으로 덮어 그리는 그림 (노랗게 된 전선, 녹색으로 바뀐 등 등).
    그림은 배경에서 그 부분만 잘라 색을 바꾼 것이고, 바뀌지 않은 픽셀은 투명함"""

    def __init__(self, background, image_path, box):
        # box: 그림이 덮을 배경 이미지 기준 자리 (left, top, right, bottom)
        self.image = load_image(image_path)
        left, top, right, bottom = box
        self.bb = (background.to_canvas_x(left), background.to_canvas_y(bottom),
                   background.to_canvas_x(right), background.to_canvas_y(top))
        self.on = False

    def turn_on(self):
        self.on = True

    def draw(self):
        if not self.on:
            return
        left, bottom, right, top = self.bb
        self.image.draw((left + right) / 2, (bottom + top) / 2, right - left, top - bottom)
