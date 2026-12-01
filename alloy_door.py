import math
import random

from pico2d import *

import game_world
from fire import Burning
from plasma import PlasmaBlast

# 중앙 코어실 오른쪽 위 '합금 출구': AEGIS를 쓰러뜨려야 반응함
#   불을 맞히면 문이 시뻘겋게 달아오르고(HEAT_TIME 동안), 달아오른 문에 전기를 맞히면 플라즈마 과부하로 터져 뚫림
#   물을 맞히면 식어 버림. 뚫린 자리는 검게 그을린 구멍이 되고, 그 앞에 서면 연구소 밖으로 나갈 수 있음
HEAT_TIME = 4.0            # 불에 맞고 달아오른 채로 있는 시간
HEAT_RISE_TIME = 0.4       # 맞은 뒤 다 달아오르기까지
GLOW_COLOR = (255, 90, 30)
GLOW_ALPHA = 150
EMBER_TIME = 3.0           # 뚫린 뒤 가장자리에 불씨가 남아 있는 시간
INSIDE_COLOR = (12, 10, 14)
SCORCH_COLOR = (25, 18, 14)
SCORCH_MARGIN = 10         # 구멍 둘레의 그을음 (이미지 픽셀)


class AlloyDoor:
    def __init__(self, background, box):
        # box: 문짝 자리 (left, top, right, bottom), 배경 이미지 기준 위에서부터의 픽셀 좌표
        self.bg = background
        self.box = box
        self.bb = self.to_bb(*box)
        left, bottom, right, top = self.bb
        self.center = ((left + right) / 2, (bottom + top) / 2)
        self.armed = False       # AEGIS가 쓰러져 문을 터뜨릴 수 있는지
        self.heat_time = 0.0     # 달아오른 뒤 남은 시간
        self.heat_age = 0.0      # 마지막으로 불에 맞은 뒤 흐른 시간
        self.blown_time = None   # 터진 뒤 흐른 시간, None이면 아직 막혀 있음
        self.anim_time = 0.0
        # 터진 구멍 가장자리의 들쭉날쭉한 모양 (한 번 정해 두고 계속 같은 모양으로 그림)
        self.jags = [random.uniform(0.0, 1.0) for _ in range(12)]

    def to_bb(self, left, top, right, bottom):
        bg = self.bg
        return bg.to_canvas_x(left), bg.to_canvas_y(bottom), bg.to_canvas_x(right), bg.to_canvas_y(top)

    def arm(self):
        self.armed = True

    def is_heated(self):
        return self.heat_time > 0

    def is_blown(self):
        return self.blown_time is not None

    # 투사체 반응 (fire.py는 on_hit으로, water.py/electric.py는 on_hit의 주인에게서 찾아 부름)
    def on_fire_hit(self, damage):
        if self.armed and not self.is_blown():
            if not self.is_heated():
                self.heat_age = 0.0
                game_world.add(Burning(*self.center))
            self.heat_time = HEAT_TIME
        return False  # 불꽃 튀는 모습(FireImpact)은 그대로 보여 줌

    def on_water_hit(self, damage):
        self.heat_time = 0.0  # 물에 식음

    def on_electric_hit(self, damage):
        if self.armed and self.is_heated() and not self.is_blown():
            # 플라즈마 과부하: 달아오른 합금에 전기가 더해져 문이 터짐
            self.heat_time = 0.0
            self.blown_time = 0.0
            game_world.add(PlasmaBlast(*self.center))

    def get_obstacle(self):
        """(bb, burnable, on_hit): 위쪽 벽보다 먼저 맞도록 장애물 목록 앞에 넣음. 터지면 None"""
        if self.is_blown():
            return None
        return self.bb, False, self.on_fire_hit

    def update(self, frame_time):
        self.anim_time += frame_time
        self.heat_age += frame_time
        self.heat_time = max(0.0, self.heat_time - frame_time)
        if self.is_blown():
            self.blown_time += frame_time

    def draw(self):
        left, bottom, right, top = self.bb
        if self.is_blown():
            self.draw_hole(left, bottom, right, top)
        elif self.is_heated():
            # 달아오른 문: 붉은빛이 맥박처럼 일렁이고, 식기 직전에는 흐려짐
            rise = min(1.0, self.heat_age / HEAT_RISE_TIME)
            cool = min(1.0, self.heat_time / 1.0)
            pulse = 0.75 + 0.25 * math.sin(self.anim_time * 9)
            draw_rectangle(left, bottom, right, top, *GLOW_COLOR, int(GLOW_ALPHA * rise * cool * pulse), filled=True)

    def draw_hole(self, left, bottom, right, top):
        sx = self.bg.to_canvas_x(1) - self.bg.to_canvas_x(0)
        margin = SCORCH_MARGIN * sx
        # 그을음: 구멍보다 조금 크게, 가장자리는 들쭉날쭉하게
        draw_rectangle(left - margin, bottom, right + margin, top + margin * 0.6, *SCORCH_COLOR, 200, filled=True)
        width = right - left
        step = width / len(self.jags)
        for i, jag in enumerate(self.jags):
            x = left + i * step
            draw_rectangle(x, top, x + step, top + margin * (0.6 + jag), *SCORCH_COLOR, 230, filled=True)
        draw_rectangle(left, bottom, right, top, *INSIDE_COLOR, 255, filled=True)
        # 바깥에서 들어오는 희미한 밤빛
        draw_rectangle(left + width * 0.25, bottom, right - width * 0.25, top - (top - bottom) * 0.3,
                       30, 40, 70, 120, filled=True)
        # 가장자리 불씨
        ember = max(0.0, 1.0 - self.blown_time / EMBER_TIME)
        if ember > 0:
            for i, jag in enumerate(self.jags):
                if (int(self.anim_time * 8) + i) % 3 == 0:
                    continue
                x = left + (i + 0.5) * step
                draw_rectangle(x - 2, top - 2, x + 2, top + 2 + jag * 4, 255, int(120 + 100 * jag), 40,
                               int(255 * ember), filled=True)
