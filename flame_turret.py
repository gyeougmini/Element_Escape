import math

from pico2d import *

import game_world
import sound
from collision import collide
from fire import FireImpact, FIREBALL_SIZE, FIREBALL_SHEET_HEIGHT, FIREBALL_FRAMES

# 화염 포탑 (Flame Turret): 제자리에서 카이 쪽으로 돌아가며 사거리 안에 보이면 화염탄을 쏨. 기획서 8.1 기준
#   HP 60, 1.5초마다 화염탄 10. 불 면역. 젖으면 4초 동안 꺼졌다가 다시 켜짐. 전기에 맞으면 1.5초 동안 멈춤
#
# fire_tower.png: 배경이 투명한 시트, 19열 x 8행(2432x1024), 프레임 128x128. 행(포구 방향)은 카이 시트와 같은 순서
# 0~1열 대기 / 2열 충전 / 3열 발사 / 4~5열 발사 뒤 / 6열 맞음 / 7열 불 면역 / 8~11열 젖어서 꺼짐
# 12~13열 다시 켜짐 / 14열 감전 / 15~18열 감전 뒤 지직거림
TURRET_IMAGE = 'sprite_sheet/sprite_sheet_fire_tower/fire_tower.png'
FRAME_SIZE = 128
SHEET_HEIGHT = 1024
SCALE = 0.75
GROUND_MARGIN = 28  # 프레임 아래쪽 끝에서 받침대 아래쪽 끝까지 (원래 크기 기준)

IDLE_COLS, IDLE_FPS = (0, 1), 2
CHARGE_COL, FIRE_COL, AFTER_COLS = 2, 3, (4, 5)
HIT_COL, IMMUNE_COL = 6, 7
WET_COLS, RELIGHT_COLS, STATUS_FPS = (8, 9, 10, 11), (12, 13), 8
SHOCK_COL, STUN_COLS = 14, (15, 16, 17, 18)

TURRET_HP = 60
ATTACK_RANGE = 300      # 받침대 가운데에서 이 거리 안에 카이가 보이면 쏨
ATTACK_COOLDOWN = 1.5   # 쏘고 나서 다음 충전까지
CHARGE_TIME = 0.4
FIRE_TIME = 0.15
AFTER_TIME = 0.3
HIT_FLASH_TIME = 0.12
IMMUNE_TIME = 0.4       # 불에 맞으면 '면역' 모습을 보여주는 시간
WET_TIME = 4.0          # 젖어서 꺼져 있는 시간
RELIGHT_TIME = 0.5
SHOCK_FLASH_TIME = 0.15
STUN_TIME = 1.5

# 받침대(지나갈 수 없는 부분)와 공격에 맞는 몸통 박스 (받침대 아래쪽 가운데 기준)
BASE_HALF_WIDTH, BASE_HEIGHT = 22, 16
HIT_HALF_WIDTH, HIT_TOP = 24, 56
MUZZLE_HEIGHT = 30      # 화염탄이 나가는 높이 (바닥에서)
MUZZLE_DISTANCE = 26    # 받침대 가운데에서 화염탄이 생기는 거리

SHOT_SPEED = 260
SHOT_DAMAGE = 10
SHOT_RANGE = 420
SHOT_SCALE = 0.8
SHOT_HALF_SIZE = 8
# 카이의 몸통: 발 박스에서 위로 이만큼 (화염탄은 바닥보다 높이 날아오므로 몸통에 맞아야 함)
KAI_BODY_HEIGHT = 56

DIRECTION_ROWS = {
    (0, -1): 0, (1, -1): 1, (1, 0): 2, (1, 1): 3,
    (0, 1): 4, (-1, 1): 5, (-1, 0): 6, (-1, -1): 7,
}
OCTANT_DIRECTIONS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


def kai_body_bb(kai):
    left, bottom, right, _ = kai.get_bb()
    return left, bottom, right, bottom + KAI_BODY_HEIGHT


class TurretShot:
    """포탑의 화염탄: 쏜 순간의 카이 쪽으로 날아가 카이의 몸통이나 벽에 맞으면 터짐 (적에게는 맞지 않음)"""
    image = None

    def __init__(self, x, y, dir_x, dir_y, target, ignore_bb):
        if TurretShot.image is None:
            TurretShot.image = load_image('sprite_sheet/sprite_sheet_fire/fireball_sheet.png')
        self.x, self.y = x, y
        self.dir_x, self.dir_y = dir_x, dir_y
        self.row = round(math.degrees(math.atan2(dir_y, dir_x)) / 45) % 8  # fireball_sheet.png 행: 오른쪽부터 반시계
        self.target = target
        self.ignore_bb = ignore_bb  # 쏜 포탑의 받침대
        self.travel = 0.0
        self.anim_time = 0.0
        self.alive = True

    def get_bb(self):
        return (self.x - SHOT_HALF_SIZE, self.y - SHOT_HALF_SIZE, self.x + SHOT_HALF_SIZE, self.y + SHOT_HALF_SIZE)

    def explode(self):
        self.alive = False
        game_world.add(FireImpact(self.x, self.y))

    def update(self, frame_time):
        self.anim_time += frame_time
        step = SHOT_SPEED * frame_time
        self.x += self.dir_x * step
        self.y += self.dir_y * step
        self.travel += step
        bb = self.get_bb()
        if collide(bb, kai_body_bb(self.target)):
            self.target.on_hit(self.dir_x, self.dir_y, SHOT_DAMAGE)
            self.explode()
        elif any(collide(bb, o) for o, _, _ in game_world.obstacles if o != self.ignore_bb):
            self.explode()
        elif self.travel >= SHOT_RANGE:
            self.alive = False

    def draw(self):
        col = int(self.anim_time * 12) % FIREBALL_FRAMES
        size = FIREBALL_SIZE * SHOT_SCALE
        TurretShot.image.clip_draw(col * FIREBALL_SIZE, FIREBALL_SHEET_HEIGHT - (self.row + 1) * FIREBALL_SIZE,
                                   FIREBALL_SIZE, FIREBALL_SIZE, self.x, self.y, size, size)


class FlameTurret:
    HURT_SOUND = 'turret_hurt'  # 묵직한 쇳소리
    image = None

    def __init__(self, x, ground_y):
        # (x, ground_y): 받침대 아래쪽 가운데 (캔버스 좌표)
        if FlameTurret.image is None:
            FlameTurret.image = load_image(TURRET_IMAGE)
        self.x, self.ground_y = x, ground_y
        self.hp = TURRET_HP
        self.row = 0
        self.anim_time = 0.0
        self.attack = None        # None, 'charge', 'fire', 'after'
        self.attack_time = 0.0
        self.cooldown = ATTACK_COOLDOWN / 2
        self.aim = (0.0, -1.0)
        self.flash_time = 0.0     # 맞은 모습
        self.immune_time = 0.0    # 불 면역 모습
        self.wet_time = 0.0       # 젖어서 꺼져 있는 시간
        self.relight_time = 0.0   # 다시 켜지는 중
        self.shock_time = 0.0     # 감전 순간
        self.stun_time = 0.0      # 감전 뒤 멈춰 있는 시간
        self.alive = True         # 부서져도 그 자리에 남음 (지나갈 수 없음)

    # ---- 상태와 박스 ----
    def is_dead(self):
        return self.hp <= 0

    def is_disabled(self):
        # 쏘지 못하는 상태: 부서짐, 젖어서 꺼짐, 다시 켜지는 중, 감전
        return self.is_dead() or self.wet_time > 0 or self.relight_time > 0 or self.shock_time > 0 or self.stun_time > 0

    def foot_y(self):
        return self.ground_y

    def get_base_bb(self):
        return (self.x - BASE_HALF_WIDTH, self.ground_y, self.x + BASE_HALF_WIDTH, self.ground_y + BASE_HEIGHT)

    def get_bb(self):
        return self.get_base_bb()

    def get_obstacle(self):
        return self.get_base_bb(), False, None

    def get_hit_bb(self):
        return (self.x - HIT_HALF_WIDTH, self.ground_y, self.x + HIT_HALF_WIDTH, self.ground_y + HIT_TOP)

    def muzzle(self):
        return self.x + self.aim[0] * MUZZLE_DISTANCE, self.ground_y + MUZZLE_HEIGHT + self.aim[1] * MUZZLE_DISTANCE

    # ---- 공격에 맞음 ----
    def take_damage(self, damage):
        self.hp = max(0, self.hp - damage)
        self.flash_time = HIT_FLASH_TIME
        if self.is_dead():
            self.attack = None

    def on_fireball_hit(self, dir_x, dir_y, damage):
        # 불 면역: 피해 없이 면역 모습만
        if not self.is_dead():
            self.immune_time = IMMUNE_TIME

    def on_water_hit(self, dir_x, dir_y, damage):
        # 물: 피해를 받고 젖어서 꺼짐 (쏘던 공격은 끊김)
        self.take_damage(damage)
        if not self.is_dead():
            self.wet_time = WET_TIME
            self.relight_time = 0.0
            self.attack = None

    def on_electric_hit(self, dir_x, dir_y, damage):
        # 전기: 피해를 받고 감전되어 잠깐 멈춤
        self.take_damage(damage)
        if not self.is_dead():
            self.shock_time = SHOCK_FLASH_TIME
            self.stun_time = STUN_TIME
            self.attack = None

    # ---- 움직임 ----
    def can_see(self, target):
        """target의 몸통이 사거리 안에 있고, 그 사이를 벽이나 물체가 가리지 않는지"""
        tx, ty = (target.get_bb()[0] + target.get_bb()[2]) / 2, target.get_bb()[1] + KAI_BODY_HEIGHT / 2
        mx, my = self.x, self.ground_y + MUZZLE_HEIGHT
        distance = math.hypot(tx - mx, ty - my)
        if distance > ATTACK_RANGE:
            return False
        base = self.get_base_bb()
        steps = int(distance // 8)
        for i in range(1, steps):
            x, y = mx + (tx - mx) * i / steps, my + (ty - my) * i / steps
            point = (x - 2, y - 2, x + 2, y + 2)
            if any(collide(point, o) for o, _, _ in game_world.obstacles if o != base):
                return False
        return True

    def face(self, target):
        tx, ty = (target.get_bb()[0] + target.get_bb()[2]) / 2, target.get_bb()[1] + KAI_BODY_HEIGHT / 2
        dx, dy = tx - self.x, ty - (self.ground_y + MUZZLE_HEIGHT)
        length = math.hypot(dx, dy)
        if length == 0:
            return
        self.aim = (dx / length, dy / length)
        octant = round(math.degrees(math.atan2(dy, dx)) / 45) % 8
        self.row = DIRECTION_ROWS[OCTANT_DIRECTIONS[octant]]

    def update(self, frame_time, target):
        self.anim_time += frame_time
        for name in ('flash_time', 'immune_time', 'shock_time', 'stun_time'):
            setattr(self, name, max(0.0, getattr(self, name) - frame_time))
        if self.wet_time > 0:
            self.wet_time = max(0.0, self.wet_time - frame_time)
            if self.wet_time == 0 and not self.is_dead():
                self.relight_time = RELIGHT_TIME  # 말라서 다시 불이 켜짐
        else:
            self.relight_time = max(0.0, self.relight_time - frame_time)
        if self.is_disabled():
            return
        if self.attack:
            self.update_attack(frame_time, target)
            return
        self.cooldown = max(0.0, self.cooldown - frame_time)
        if self.can_see(target):
            self.face(target)
            if self.cooldown == 0:
                self.attack, self.attack_time = 'charge', 0.0

    def update_attack(self, frame_time, target):
        self.attack_time += frame_time
        if self.attack == 'charge':
            self.face(target)  # 충전하는 동안 카이 쪽으로 조준을 맞춤
            if self.attack_time >= CHARGE_TIME:
                self.attack, self.attack_time = 'fire', 0.0
                x, y = self.muzzle()
                game_world.add(TurretShot(x, y, *self.aim, target, self.get_base_bb()))
                sound.play('turret_fire')  # 화염탄이 퍽 하고 나감
        elif self.attack == 'fire' and self.attack_time >= FIRE_TIME:
            self.attack, self.attack_time = 'after', 0.0
        elif self.attack == 'after' and self.attack_time >= AFTER_TIME:
            self.attack = None
            self.cooldown = ATTACK_COOLDOWN

    # ---- 그리기 ----
    def current_col(self):
        if self.is_dead():
            return WET_COLS[0]  # 부서져서 꺼진 모습
        if self.shock_time > 0:
            return SHOCK_COL
        if self.stun_time > 0:
            return STUN_COLS[int(self.anim_time * STATUS_FPS) % len(STUN_COLS)]
        if self.wet_time > 0:
            return WET_COLS[int(self.anim_time * STATUS_FPS) % len(WET_COLS)]
        if self.relight_time > 0:
            return RELIGHT_COLS[0 if self.relight_time > RELIGHT_TIME / 2 else 1]
        if self.flash_time > 0:
            return HIT_COL
        if self.immune_time > 0:
            return IMMUNE_COL
        if self.attack == 'charge':
            return CHARGE_COL
        if self.attack == 'fire':
            return FIRE_COL
        if self.attack == 'after':
            return AFTER_COLS[0 if self.attack_time < AFTER_TIME / 2 else 1]
        return IDLE_COLS[int(self.anim_time * IDLE_FPS) % len(IDLE_COLS)]

    def draw(self):
        size = FRAME_SIZE * SCALE
        center_y = self.ground_y + (FRAME_SIZE / 2 - GROUND_MARGIN) * SCALE
        FlameTurret.image.clip_draw(self.current_col() * FRAME_SIZE, SHEET_HEIGHT - (self.row + 1) * FRAME_SIZE,
                                    FRAME_SIZE, FRAME_SIZE, self.x, center_y, size, size)

    def draw_range(self):
        # 디버그용: 사거리를 받침대 가운데 기준 원으로 표시 (쏘는 중이면 빨강)
        color = (255, 0, 0) if self.attack else (255, 140, 0)
        draw_circle(int(self.x), int(self.ground_y + BASE_HEIGHT / 2), ATTACK_RANGE, *color)
