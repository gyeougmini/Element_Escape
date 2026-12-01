import math
import random

from pico2d import *

import game_world
from aegis import AEGIS_IMAGE, FRAME_SIZE, SHEET_HEIGHT
from circuit_puzzle import Electric

# AEGIS의 부품들: 위성 포드, 보호막 (그림은 모두 aegis_all.png)
#   4행 9~12열 보호막 / 13~14열 보호막에 공격이 막힘(물결) / 15열 금이 감 / 16~19열 깨짐
#   5행 6열부터는 작은 프레임 64x64가 3줄:
#     첫째 줄(y 960~1023): 위성 포드 0~3열 떠 있기 / 4열 맞음 / 5~8열 젖음(합선) / 9~11열 감전
#                          12열 과열 / 13~14열 폭발 / 15~16열 연기 나는 잔해 / 17열 잔해
SMALL_SIZE = 64
SMALL_LEFT = 1152                        # 작은 프레임이 시작하는 x
POD_CLIP_BOTTOM = SHEET_HEIGHT - 1024    # 첫째 줄의 아래쪽 끝 (pico2d는 아래쪽이 원점)

SHIELD_ROW = 4
SHIELD_COLS = (9, 10, 11, 12)
SHIELD_BLOCK_COLS = (13, 14)
SHIELD_CRACK_COL = 15
SHIELD_BREAK_COLS = (16, 17, 18, 19)
SHIELD_FPS = 6
SHIELD_BLOCK_TIME = 0.25
SHIELD_BREAK_FPS = 8

POD_HOVER_COLS = (0, 1, 2, 3)
POD_HIT_COL = 4
POD_WET_COLS = (5, 6, 7, 8)
POD_SHOCK_COLS = (9, 10, 11)
POD_EXPLODE_COLS = (13, 14)
POD_WRECK_COLS = (15, 16, 17)
POD_FPS = 8
POD_EXPLODE_FPS = 8
POD_SCALE = 1.25
POD_FLOAT = 30       # 바닥 원판에서 포드 그림 가운데까지의 높이
POD_BOB = 2
POD_HIT_HALF_WIDTH, POD_HIT_BOTTOM, POD_HIT_TOP = 28, -24, 26  # 포드 그림 가운데 기준

POD_HP = 60
POD_FLASH_TIME = 0.12
POD_WET_TIME = 4.0          # 물에 맞으면 이 시간 동안 젖어서 합선
POD_SHOCK_TIME = 0.35       # 연쇄 감전으로 지직거린 뒤 폭발
CHAIN_TIME = 0.45           # 포드끼리 이어진 번개를 보여주는 시간

_sheet = None


def sheet():
    """aegis_all.png를 한 번만 불러와서 함께 씀"""
    global _sheet
    if _sheet is None:
        _sheet = load_image(AEGIS_IMAGE)
    return _sheet


class SatellitePod:
    HURT_SOUND = 'drone_hurt'  # 기계 포드: 드론처럼 쇳소리와 전자음
    """AEGIS의 위성 포드 (HP 60): 살아 있는 동안 코어의 보호막을 유지함.
    물에 맞으면 젖어서 합선되고, 젖은 포드에 전기를 맞히면 젖어 있는 포드 전부에 연쇄 감전이 일어나 한꺼번에 부서짐"""
    def __init__(self, x, y, group):
        # (x, y): 포드가 떠 있는 바닥 원판 가운데. group: 같은 보스의 포드 목록 (연쇄 감전에 씀)
        self.x, self.ground_y = x, y
        self.y = y + POD_FLOAT
        self.group = group
        self.hp = POD_HP
        self.anim_time = len(group) * 0.3  # 포드마다 떠 있는 박자가 어긋나도록
        self.flash_time = 0.0
        self.wet_time = 0.0
        self.shock_time = 0.0       # 연쇄 감전으로 지직거리는 중 (끝나면 폭발)
        self.death_time = 0.0

    def is_dead(self):
        return self.hp <= 0 and self.shock_time <= 0

    def is_destroyed(self):
        # 감전되어 터지기 직전까지 포함해서 더 이상 맞지 않는 상태
        return self.hp <= 0

    def is_wet(self):
        return self.wet_time > 0

    def foot_y(self):
        return self.ground_y

    def get_bb(self):
        return (self.x - 20, self.ground_y - 8, self.x + 20, self.ground_y + 8)

    def get_hit_bb(self):
        return (self.x - POD_HIT_HALF_WIDTH, self.y + POD_HIT_BOTTOM,
                self.x + POD_HIT_HALF_WIDTH, self.y + POD_HIT_TOP)

    def take_damage(self, damage):
        if self.is_destroyed():
            return
        self.hp = max(0, self.hp - damage)
        self.flash_time = POD_FLASH_TIME

    def on_fireball_hit(self, dir_x, dir_y, damage):
        self.take_damage(damage)
        self.wet_time = 0.0  # 불에 맞으면 말라 버림

    def on_water_hit(self, dir_x, dir_y, damage):
        self.take_damage(damage)
        if not self.is_destroyed():
            self.wet_time = POD_WET_TIME

    def on_electric_hit(self, dir_x, dir_y, damage):
        if self.is_destroyed():
            return
        if self.is_wet():
            # 연쇄 감전: 젖어 있는 포드 전부가 지직거리다 한꺼번에 터짐
            wet_pods = [pod for pod in self.group if pod.is_wet() and not pod.is_destroyed()]
            for pod in wet_pods:
                pod.short_out()
            game_world.add(ChainShock([(pod.x, pod.y) for pod in wet_pods]))
            return
        self.take_damage(damage)

    def on_plasma_hit(self, dir_x, dir_y, damage):
        self.take_damage(damage)

    def short_out(self):
        self.hp = 0
        self.wet_time = 0.0
        self.shock_time = POD_SHOCK_TIME

    def update(self, frame_time):
        self.anim_time += frame_time
        self.flash_time = max(0.0, self.flash_time - frame_time)
        self.wet_time = max(0.0, self.wet_time - frame_time)
        if self.shock_time > 0:
            self.shock_time = max(0.0, self.shock_time - frame_time)
        elif self.is_destroyed():
            self.death_time += frame_time

    def current_col(self):
        t = self.anim_time
        if self.shock_time > 0:
            return POD_SHOCK_COLS[int(t * POD_FPS * 2) % len(POD_SHOCK_COLS)]
        if self.is_destroyed():
            step = int(self.death_time * POD_EXPLODE_FPS)
            if step < len(POD_EXPLODE_COLS):
                return POD_EXPLODE_COLS[step]
            # 터진 뒤에는 연기 나는 잔해를 잠깐 보여 주고 잔해만 남음
            return POD_WRECK_COLS[min(step - len(POD_EXPLODE_COLS), len(POD_WRECK_COLS) - 1)]
        if self.flash_time > 0:
            return POD_HIT_COL
        if self.is_wet():
            return POD_WET_COLS[int(t * POD_FPS) % len(POD_WET_COLS)]
        return POD_HOVER_COLS[int(t * POD_FPS) % len(POD_HOVER_COLS)]

    def draw(self):
        y = self.y
        if not self.is_destroyed():
            y += math.sin(self.anim_time * 2 * math.pi / 1.2) * POD_BOB
        else:
            y = self.ground_y + POD_FLOAT * 0.5  # 부서지면 원판 위로 떨어짐
        size = SMALL_SIZE * POD_SCALE
        sheet().clip_draw(SMALL_LEFT + self.current_col() * SMALL_SIZE, POD_CLIP_BOTTOM,
                          SMALL_SIZE, SMALL_SIZE, self.x, y, size, size)


class ChainShock:
    """연쇄 감전: 젖은 포드들 사이를 번개가 이어 줌 (그림만)"""

    def __init__(self, points):
        self.points = points
        self.time = 0.0
        self.alive = True

    def update(self, frame_time):
        self.time += frame_time
        if self.time >= CHAIN_TIME:
            self.alive = False

    def draw(self):
        for (x1, y1), (x2, y2) in zip(self.points, self.points[1:] + self.points[:1]):
            if (x1, y1) != (x2, y2):
                Electric.bolt(x1, y1, x2, y2, 18)
        for x, y in self.points:
            Electric.spark(x, y, 0.8)


# 페이즈 2: 바닥 배수구에서 흘러나온 물웅덩이 (타원)
PUDDLE_RADIUS_X, PUDDLE_RADIUS_Y = 135, 82
PUDDLE_FILL_TIME = 2.0      # 배수구에서 물이 흘러나와 다 퍼지는 시간
PUDDLE_DRY_TIME = 2.5       # 페이즈 3에서 코어의 열로 말라 없어지는 시간
PUDDLE_STRIP = 3            # 타원을 이 높이(px)의 가로 줄로 나눠 칠함
WATER_COLOR = (60, 140, 210)
WATER_ALPHA = 140
RIPPLE_COLOR = (170, 220, 245)
CURRENT_COLOR = (255, 215, 70)
CURRENT_ALPHA = 170
PLAYER_SHOCK_TIME = 0.6     # 카이가 웅덩이에 전기를 쏘면 이 시간 동안 전기가 흐름


class Puddle:
    """배수구에서 흘러나와 퍼지는 물웅덩이. 전기가 흐르면(electrify) 잠깐 노랗게 번쩍임"""

    def __init__(self, x, y):
        self.x, self.y = x, y        # 배수구 가운데 (캔버스 좌표)
        self.level = 0.0             # 0: 없음 ~ 1: 다 퍼짐
        self.filling = False
        self.drying = False
        self.current_time = 0.0      # 전기가 흐르는 남은 시간
        self.warning = False         # 곧 AEGIS가 전기를 흘린다는 예고 (가장자리에 스파크가 튐)
        self.charged = False         # 카이가 쏜 전기가 흘렀는데 아직 core_mode가 가져가지 않음
        self.anim_time = random.uniform(0, 1)
        self.ripples = [(random.uniform(-0.7, 0.7), random.uniform(-0.6, 0.6)) for _ in range(5)]

    def fill(self):
        self.filling, self.drying = True, False

    def dry(self):
        self.filling, self.drying = False, True

    def has_water(self):
        return self.level > 0.3

    def radii(self):
        return PUDDLE_RADIUS_X * self.level, PUDDLE_RADIUS_Y * self.level

    def contains(self, x, y, scale=1.0):
        """(x, y)가 웅덩이 안인지 (scale: 웅덩이를 이 배율로 넓혀서 봄)"""
        rx, ry = self.radii()
        rx, ry = rx * scale, ry * scale
        if rx < 1 or ry < 1:
            return False
        return ((x - self.x) / rx) ** 2 + ((y - self.y) / ry) ** 2 <= 1

    def get_hit_bb(self):
        # 전기 공격이 닿는 곳: 타원 안쪽의 사각형
        rx, ry = self.radii()
        return (self.x - rx * 0.7, self.y - ry * 0.7, self.x + rx * 0.7, self.y + ry * 0.7)

    def is_electrified(self):
        return self.current_time > 0

    def electrify(self, duration):
        if self.has_water():
            self.current_time = max(self.current_time, duration)

    def on_electric_hit(self, damage):
        # 카이의 전기 공격 (electric.py가 game_world.electric_targets에서 찾아 부름)
        if self.has_water():
            self.electrify(PLAYER_SHOCK_TIME)
            self.charged = True

    def take_charge(self):
        charged, self.charged = self.charged, False
        return charged

    def update(self, frame_time):
        self.anim_time += frame_time
        self.current_time = max(0.0, self.current_time - frame_time)
        if self.filling:
            self.level = min(1.0, self.level + frame_time / PUDDLE_FILL_TIME)
        elif self.drying:
            self.level = max(0.0, self.level - frame_time / PUDDLE_DRY_TIME)

    def draw(self):
        rx, ry = self.radii()
        if rx < 1 or ry < 1:
            return
        current = self.is_electrified() and int(self.anim_time * 20) % 2 == 0
        color, alpha = (CURRENT_COLOR, CURRENT_ALPHA) if current else (WATER_COLOR, WATER_ALPHA)
        # 타원을 가로 줄로 나눠 칠함. 줄의 y를 정수 픽셀에 맞춰야 반투명한 줄끼리 겹쳐 진한 선이 생기지 않음
        # (draw_rectangle은 위아래 끝 줄을 모두 칠하므로 줄 높이에서 1px 뺌)
        y = int(self.y - ry)
        while y < self.y + ry:
            mid = y + PUDDLE_STRIP / 2 - self.y
            half = rx * math.sqrt(max(0.0, 1 - (mid / ry) ** 2))
            if half >= 1:
                draw_rectangle(self.x - half, y, self.x + half, y + PUDDLE_STRIP - 1, *color, alpha, filled=True)
            y += PUDDLE_STRIP
        # 물결: 짧고 밝은 줄이 천천히 흔들림
        for i, (fx, fy) in enumerate(self.ripples):
            shift = math.sin(self.anim_time * 2 + i) * 6
            x, y = self.x + fx * rx + shift, self.y + fy * ry
            draw_rectangle(x - 7, y, x + 7, y + 1, *RIPPLE_COLOR, 160, filled=True)
        if self.warning and int(self.anim_time * 12) % 2 == 0:
            angle = random.uniform(0, math.tau)
            Electric.spark(self.x + math.cos(angle) * rx, self.y + math.sin(angle) * ry, 0.45)
        if self.is_electrified():
            for _ in range(3):
                angle = random.uniform(0, math.tau)
                Electric.spark(self.x + math.cos(angle) * rx * 0.6, self.y + math.sin(angle) * ry * 0.6, 0.6)


class Shield:
    """AEGIS 코어를 감싼 보호막: 위성 포드가 하나라도 살아 있으면 켜져서 코어에 피해가 들어가지 않음"""

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.anim_time = 0.0
        self.block_time = 0.0
        self.break_time = None    # 깨지기 시작한 뒤 흐른 시간, None이면 아직 켜져 있음
        self.cracked = False

    def is_up(self):
        return self.break_time is None

    def block(self):
        # 공격이 보호막에 막힘: 물결이 일어남
        self.block_time = SHIELD_BLOCK_TIME

    def crack(self):
        self.cracked = True

    def shatter(self):
        if self.break_time is None:
            self.break_time = 0.0

    def is_gone(self):
        return self.break_time is not None and self.break_time * SHIELD_BREAK_FPS >= len(SHIELD_BREAK_COLS)

    def update(self, frame_time):
        self.anim_time += frame_time
        self.block_time = max(0.0, self.block_time - frame_time)
        if self.break_time is not None:
            self.break_time += frame_time

    def current_col(self):
        if self.break_time is not None:
            return SHIELD_BREAK_COLS[min(int(self.break_time * SHIELD_BREAK_FPS), len(SHIELD_BREAK_COLS) - 1)]
        if self.block_time > 0:
            return SHIELD_BLOCK_COLS[0 if self.block_time > SHIELD_BLOCK_TIME / 2 else 1]
        if self.cracked and int(self.anim_time * 3) % 2 == 0:
            return SHIELD_CRACK_COL
        return SHIELD_COLS[int(self.anim_time * SHIELD_FPS) % len(SHIELD_COLS)]

    def draw(self, y=None):
        if self.is_gone():
            return
        sheet().clip_draw(self.current_col() * FRAME_SIZE, SHEET_HEIGHT - (SHIELD_ROW + 1) * FRAME_SIZE,
                          FRAME_SIZE, FRAME_SIZE, self.x, self.y if y is None else y)
