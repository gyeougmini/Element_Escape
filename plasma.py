import math
import random

from pico2d import *

import game_world
import notice
import sound
from circuit_puzzle import Electric
from electric import LAUNCH_FRAMES
from fire import FireImpact

# 플라즈마 과부하: 불타는 적에게 전기를 맞히면 그 자리에서 일어나는 폭발. 기획서 기준 반경 192px
#   반경 안의 적은 PLASMA_DAMAGE를 받고 바깥쪽으로 밀려나며,
#   game_world.plasma_targets(예: 격리 실험실의 나무 상자 바리케이드)는 반경에 닿으면 한 번에 부서짐
RADIUS = 192
PLASMA_DAMAGE = 80          # 장갑 쥐(HP 80)를 한 번에 쓰러뜨림
KNOCKBACK_SPEED, KNOCKBACK_TIME = 520, 0.3

EXPAND_TIME = 0.3           # 충격파 고리가 반경 끝까지 퍼지는 시간
DURATION = 0.9              # 폭발 연출 전체 시간
FLASH_TIME = 0.15           # 처음에 하얗게 번쩍이는 시간
BOLT_COUNT = 10             # 가운데에서 사방으로 뻗는 번개 줄기
SPARK_COUNT = 12            # 고리를 따라 튀는 스파크
FIRE_COUNT = 5              # 가운데 주변에 터지는 불꽃
FLASH_FPS = 10

CORE_COLOR = (235, 210, 255)
RING_COLOR = (190, 120, 255)
GLOW_COLOR = (150, 90, 255)


def ease_out(t):
    return 1 - (1 - t) * (1 - t)


class PlasmaBlast:
    """(x, y)에서 터지는 플라즈마 폭발. 처음 update에서 한 번 피해를 주고, 남은 시간 동안 연출만 보여 줌"""

    def __init__(self, x, y):
        notice.request_science('plasma')  # 처음 일어난 플라즈마 과부하면 과학 노트
        sound.play('plasma')
        self.x, self.y = x, y
        self.time = 0.0
        self.applied = False
        self.alive = True
        self.bolt_angles = []
        for _ in range(FIRE_COUNT):
            angle = random.uniform(0, math.tau)
            distance = random.uniform(20, RADIUS * 0.45)
            game_world.add(FireImpact(x + math.cos(angle) * distance, y + math.sin(angle) * distance))

    def in_range(self, bb):
        # bb에서 폭발 가운데와 가장 가까운 점까지의 거리가 반경 안인지
        left, bottom, right, top = bb
        nx, ny = max(left, min(self.x, right)), max(bottom, min(self.y, top))
        return math.hypot(nx - self.x, ny - self.y) <= RADIUS

    def apply(self):
        for enemy in list(game_world.hittables):
            if enemy.is_dead() or not self.in_range(enemy.get_hit_bb()):
                continue
            left, bottom, right, top = enemy.get_hit_bb()
            dx, dy = (left + right) / 2 - self.x, (bottom + top) / 2 - self.y
            length = math.hypot(dx, dy)
            dir_x, dir_y = (dx / length, dy / length) if length else (0, -1)
            if hasattr(enemy, 'on_plasma_hit'):
                enemy.on_plasma_hit(dir_x, dir_y, PLASMA_DAMAGE)
            else:
                enemy.on_electric_hit(dir_x, dir_y, PLASMA_DAMAGE)
        for target in list(game_world.plasma_targets):
            if self.in_range(target.get_bb()):
                target.on_plasma_hit(self.x, self.y)

    def radius(self):
        return RADIUS * ease_out(min(1.0, self.time / EXPAND_TIME))

    def update(self, frame_time):
        if not self.applied:
            self.applied = True
            self.apply()
        self.time += frame_time
        if self.time >= DURATION:
            self.alive = False
        # 번개 줄기의 방향은 몇 프레임마다 바꿔서 지직거리게 보이게 함
        if not self.bolt_angles or random.random() < 0.35:
            self.bolt_angles = [random.uniform(0, math.tau) for _ in range(BOLT_COUNT)]

    def draw(self):
        fade = max(0.0, 1 - self.time / DURATION)
        radius = self.radius()
        # 폭발 범위를 채우는 보랏빛, 바깥쪽 충격파 고리
        draw_circle(int(self.x), int(self.y), int(radius), *GLOW_COLOR, int(70 * fade), filled=True)
        for offset in (0, 4, 8):
            if radius > offset:
                draw_circle(int(self.x), int(self.y), int(radius - offset), *RING_COLOR, int(255 * fade))
        # 가운데 하얀 섬광
        if self.time < FLASH_TIME:
            core = 40 + 80 * self.time / FLASH_TIME
            draw_circle(int(self.x), int(self.y), int(core), *CORE_COLOR, int(230 * (1 - self.time / FLASH_TIME)),
                        filled=True)
        # 사방으로 뻗는 번개와 고리를 따라 튀는 스파크 (연출 앞부분에만)
        if self.time < DURATION * 0.7:
            for angle in self.bolt_angles:
                Electric.bolt(self.x, self.y, self.x + math.cos(angle) * radius, self.y + math.sin(angle) * radius,
                              14)
            for i in range(SPARK_COUNT):
                angle = math.tau * i / SPARK_COUNT + self.time * 3
                Electric.spark(self.x + math.cos(angle) * radius, self.y + math.sin(angle) * radius, 0.5)
        frame = int(self.time * FLASH_FPS)
        if frame < LAUNCH_FRAMES:
            Electric.flash(self.x, self.y, frame, 2.5)


def explode_at(enemy):
    """enemy의 몸 가운데에서 플라즈마 폭발을 일으킴"""
    left, bottom, right, top = enemy.get_hit_bb()
    game_world.add(PlasmaBlast((left + right) / 2, (bottom + top) / 2))
