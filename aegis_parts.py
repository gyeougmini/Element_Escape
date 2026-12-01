import math

from pico2d import *

from aegis import AEGIS_IMAGE, FRAME_SIZE, SHEET_HEIGHT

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
POD_SHOCK_TIME = 0.35       # 감전으로 지직거린 뒤 폭발

_sheet = None


def sheet():
    """aegis_all.png를 한 번만 불러와서 함께 씀"""
    global _sheet
    if _sheet is None:
        _sheet = load_image(AEGIS_IMAGE)
    return _sheet


class SatellitePod:
    """AEGIS의 위성 포드 (HP 60): 살아 있는 동안 코어의 보호막을 유지함. 물에 맞으면 젖어서 합선됨"""
    def __init__(self, x, y, group):
        # (x, y): 포드가 떠 있는 바닥 원판 가운데. group: 같은 보스의 포드 목록 (연쇄 감전에 씀)
        self.x, self.ground_y = x, y
        self.y = y + POD_FLOAT
        self.group = group
        self.hp = POD_HP
        self.anim_time = len(group) * 0.3  # 포드마다 떠 있는 박자가 어긋나도록
        self.flash_time = 0.0
        self.wet_time = 0.0
        self.shock_time = 0.0       # 감전으로 지직거리는 중 (끝나면 폭발)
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
