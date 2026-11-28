import math
import random

from pico2d import *

from electric import ELECTRIC_IMAGE

# 발전실 가운데 발전기: 테슬라 코일 두 개가 모두 켜지면 전기가 흐르는 연출
#   - 구리 코일이 노랗게 빛나며 깜빡임 (powerroom_generator_coil_on.png: 배경의 코일 선만 노랗게 바꾼 그림)
#   - 코일 위로 번개 줄기와 스파크가 자리를 바꿔 가며 튐 (electric.png의 번개 줄기, 스파크 프레임)
#   - 앞 패널의 등 세 개가 녹색으로 켜짐
COIL_IMAGE = 'sprite_sheet/sprit_sheet_object/powerroom_generator_coil_on.png'
COIL_BOX = (378, 30, 520, 124)       # 코일 그림이 덮을 자리: powerroom_bg.png 기준 (left, top, right, bottom)
PANEL_LIGHTS = [(434, 138), (446, 138), (458, 138)]  # 앞 패널 등의 왼쪽 위 (각 6x6)
PANEL_LIGHT_SIZE = 6
PANEL_LIGHT_COLOR = (90, 245, 110)

# electric.png 안의 위치 (pico2d는 아래쪽이 원점)
BOLT_CLIP = (0, 68, 256, 24)         # 가로로 긴 번개 줄기 (위에서부터 y 676~699)
SPARK_SIZE, SPARK_FRAMES = 64, 4     # 맨 아래 줄의 작은 스파크

GLOW_MIN, GLOW_MAX = 0.55, 1.0       # 코일 빛의 밝기(투명도) 범위
ARC_INTERVAL = (0.1, 0.22)           # 번개와 스파크가 자리를 바꾸는 간격(초)
BOLT_COUNT = (1, 1)                  # 한 번에 보이는 번개 줄기 수
SPARK_COUNT = (0, 1)                 # 한 번에 보이는 스파크 수 (없을 때도 있음)
SPARK_SCALE = 0.6                    # 스파크 크기 (원래 64px 프레임 대비)
BOLT_HEIGHT = 14                     # 번개 줄기 두께 (캔버스 px)


class Generator:
    """테슬라 코일이 모두 켜지면 turn_on: 코일이 빛나고 번개가 흐름 (꺼져 있을 때는 배경 그림 그대로)"""

    def __init__(self, background):
        self.coil_image = load_image(COIL_IMAGE)
        self.electric_image = load_image(ELECTRIC_IMAGE)
        self.bg = background
        self.coil_bb = self.to_bb(*COIL_BOX)
        self.light_bbs = [self.to_bb(x, y, x + PANEL_LIGHT_SIZE, y + PANEL_LIGHT_SIZE) for x, y in PANEL_LIGHTS]
        self.on = False
        self.time = 0.0
        self.next_arc = 0.0
        self.bolts = []   # (y, 가로 뒤집기 여부)
        self.sparks = []  # (x, y, 프레임)

    def to_bb(self, left, top, right, bottom):
        bg = self.bg
        return (bg.to_canvas_x(left), bg.to_canvas_y(bottom), bg.to_canvas_x(right), bg.to_canvas_y(top))

    def turn_on(self):
        self.on = True

    def update(self, frame_time):
        if not self.on:
            return
        self.time += frame_time
        self.next_arc -= frame_time
        if self.next_arc <= 0:
            self.next_arc = random.uniform(*ARC_INTERVAL)
            left, bottom, right, top = self.coil_bb
            self.bolts = [(random.uniform(bottom + BOLT_HEIGHT, top - BOLT_HEIGHT), random.random() < 0.5)
                          for _ in range(random.randint(*BOLT_COUNT))]
            self.sparks = [(random.uniform(left, right), random.uniform(bottom, top), random.randrange(SPARK_FRAMES))
                           for _ in range(random.randint(*SPARK_COUNT))]

    def glow(self):
        # 두 가지 빠르기의 물결을 섞고 살짝 흔들어서 불규칙하게 깜빡이는 밝기
        wave = (math.sin(self.time * 13) + math.sin(self.time * 31 + 1.7)) / 4 + 0.5
        wave = min(1.0, max(0.0, wave + random.uniform(-0.08, 0.08)))
        return GLOW_MIN + (GLOW_MAX - GLOW_MIN) * wave

    def draw(self):
        if not self.on:
            return
        left, bottom, right, top = self.coil_bb
        cx, cy = (left + right) / 2, (bottom + top) / 2
        # 빛나는 코일: 이미지 전체의 투명도라서 그린 뒤 원래대로 돌려 놓음
        self.coil_image.opacify(self.glow())
        self.coil_image.draw(cx, cy, right - left, top - bottom)
        self.coil_image.opacify(1)
        # 코일을 가로지르는 번개 줄기
        for y, flip in self.bolts:
            self.electric_image.clip_composite_draw(*BOLT_CLIP, 0, 'h' if flip else '', cx, y,
                                                    right - left, BOLT_HEIGHT)
        # 코일 위의 스파크
        for x, y, frame in self.sparks:
            self.electric_image.clip_draw(frame * SPARK_SIZE, 0, SPARK_SIZE, SPARK_SIZE, x, y,
                                          SPARK_SIZE * SPARK_SCALE, SPARK_SIZE * SPARK_SCALE)
        # 앞 패널의 녹색 등
        for bb in self.light_bbs:
            draw_rectangle(*bb, *PANEL_LIGHT_COLOR, 255, filled=True)
