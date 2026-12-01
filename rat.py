import math
import random

from pico2d import *

import notice
import sound
import steam
from collision import collide, collide_any

# rat_animation.png: 30열 x 8행(1920x512), 프레임 64x64
# 행(방향)은 카이 시트와 같은 순서, 0~6열 걷기 / 7~8열 물기 / 9열 맞음 / 10~11열 기절
# 12~17열 불 / 18~23열 물 / 24~29열 전기 속성을 띤 걷기 (전기는 아직 사용하지 않음)
FRAME_SIZE = 64
SHEET_HEIGHT = 512
WALK_FRAMES = 7
WALK_FPS = 12
RAT_SCALE = 1.0
RAT_SPEED = 70  # 초당 이동 픽셀
# 발(그림자) 부분만 충돌 박스로 사용
FOOT_OFFSET = 24      # 그림 중심에서 발 아래쪽 끝까지의 거리
FOOT_HALF_WIDTH = 12
FOOT_HEIGHT = 10

# 파이어볼에 맞는 몸통 박스: 그림 중심 기준. 파이어볼이 카이의 손 높이로 날아오므로 위쪽을 넉넉하게 잡음
HIT_HALF_WIDTH = 18
HIT_BOTTOM, HIT_TOP = -22, 22
# 파이어볼에 맞으면 날아온 방향으로 밀려남: 처음 속도에서 0까지 줄어들며 약 40px 이동
KNOCKBACK_SPEED = 320
KNOCKBACK_TIME = 0.25
HIT_COL = 9  # 맞았을 때 프레임

RAT_HP = 30
RAT_DAMAGE = 5  # 카이와 부딪혔을 때 카이에게 주는 피해
# HP가 0이 되면 밀려난 뒤 기절 프레임(10~11열)을 보여주다가 사라짐
DEATH_COLS = (10, 11)
DEATH_FPS = 4
DEATH_TIME = 1.2

# 파이어볼에 맞으면 '불타는' 상태: BURN_TIME 동안 HP가 조금씩 줄어 합쳐서 BURN_DAMAGE만큼 피해를 받고 빨간(불) 프레임으로 그림
# 불타는 중에 또 맞으면 파이어볼 피해만 받고, 남은 지속 피해는 버린 뒤 처음부터 다시 셈
BURN_TIME = 3.0
BURN_DAMAGE = 5
BURN_FIRST_COL = 12  # 불 걷기 프레임 12~17열
BURN_WALK_FRAMES = 6

# 물 공격에 맞으면 '젖음' 상태: WET_TIME 동안 이동 속도가 WET_SPEED_RATE배로 느려지고 파란(물) 프레임으로 그림
# 젖은 중에 또 맞으면 처음부터 다시 셈. 불이 붙으면 말라서 젖음 상태가 끝남
WET_TIME = 4.0
WET_SPEED_RATE = 0.5
WET_FIRST_COL = 18  # 물 걷기 프레임 18~23열
WET_WALK_FRAMES = 6

IDLE_TIME = (0.5, 2.0)  # 멈춰 있는 시간 범위(초)
WALK_TIME = (1.0, 3.0)  # 한 방향으로 걷는 시간 범위(초)

# 쥐의 발 중심에서 이 거리(px) 안에 카이의 발이 있으면 추적
CHASE_RANGE = 150
CHASE_SPEED = 110  # 추적할 때는 돌아다닐 때보다 빠르게

# (dir_x, dir_y) -> 시트의 행 번호 (위에서부터), 카이와 같음
DIRECTION_ROWS = {
    (0, -1): 0, (1, -1): 1, (1, 0): 2, (1, 1): 3,
    (0, 1): 4, (-1, 1): 5, (-1, 0): 6, (-1, -1): 7,
}
# 오른쪽부터 반시계 방향으로 45도씩의 8방향: 임의의 방향을 가장 가까운 8방향으로 맞출 때 사용
OCTANT_DIRECTIONS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


def bb_center(bb):
    left, bottom, right, top = bb
    return (left + right) / 2, (bottom + top) / 2


class Rat:
    HURT_SOUND = 'rat_hurt'      # 공격받을 때 찍찍
    ATTACK_SOUND = 'rat_attack'  # 물 때 찍찍거리며 물어뜯음
    """실험 쥐: 멈췄다가 무작위 방향으로 걷기를 반복하며 돌아다니고, 카이가 가까이 오면 추적"""
    # can_reach(rat, target): 이 쥐가 target에게 걸어갈 수 있는지 (예: 물길 건너편이면 False). None이면 언제나 갈 수 있음
    can_reach = None
    image = None
    # 크기, 속도, 피해: 장갑 쥐(armored_rat.py의 ArmoredRat)가 이어받아 값만 바꿈
    HP = RAT_HP
    DAMAGE = RAT_DAMAGE
    SPEED = RAT_SPEED
    CHASE_SPEED = CHASE_SPEED
    CHASE_RANGE = CHASE_RANGE
    FOOT_OFFSET = FOOT_OFFSET * RAT_SCALE
    FOOT_HALF_WIDTH = FOOT_HALF_WIDTH
    FOOT_HEIGHT = FOOT_HEIGHT
    HIT_HALF_WIDTH = HIT_HALF_WIDTH
    HIT_BOTTOM, HIT_TOP = HIT_BOTTOM, HIT_TOP
    BURN_DAMAGE = BURN_DAMAGE

    def __init__(self, x, y):
        if Rat.image is None:
            Rat.image = load_image('sprite_sheet/sprite_sheet_rat/rat_animation.png')
        self.x, self.y = x, y
        self.row = random.randint(0, 7)
        self.dir_x, self.dir_y = 0, 0
        self.anim_time = random.random()  # 쥐마다 걷는 박자가 어긋나도록
        self.knockback_dir = (0, 0)
        self.knockback_time = 0.0
        self.knockback_speed, self.knockback_duration = KNOCKBACK_SPEED, KNOCKBACK_TIME
        self.hp = self.HP
        self.death_time = 0.0
        self.alive = True  # False가 되면 play_mode가 목록에서 지움
        self.chasing = False
        self.burn_time = 0.0  # 불타는 상태가 남은 시간(초), 0이면 불타지 않음
        self.burn_damage_left = 0.0  # 이번 불타는 상태에서 아직 받지 않은 지속 피해
        self.wet_time = 0.0  # 젖음 상태가 남은 시간(초), 0이면 젖지 않음
        self.start_idle()

    def foot_y(self):
        return self.y - self.FOOT_OFFSET

    def get_bb(self):
        foot_y = self.foot_y()
        return (self.x - self.FOOT_HALF_WIDTH, foot_y,
                self.x + self.FOOT_HALF_WIDTH, foot_y + self.FOOT_HEIGHT)

    def get_hit_bb(self):
        return (self.x - self.HIT_HALF_WIDTH, self.y + self.HIT_BOTTOM,
                self.x + self.HIT_HALF_WIDTH, self.y + self.HIT_TOP)

    def knock_back(self, dir_x, dir_y, speed=KNOCKBACK_SPEED, duration=KNOCKBACK_TIME):
        # dir: 공격이 날아온 방향(길이 1). 맞은 반대편, 즉 공격의 진행 방향으로 밀려남
        self.knockback_dir = (dir_x, dir_y)
        self.knockback_speed, self.knockback_duration = speed, duration
        self.knockback_time = duration

    def steam_explode(self, dir_x, dir_y):
        # 증기 폭발: 보통보다 멀리 밀려나고 폭발 연출이 나옴 (상태를 푸는 것은 부른 쪽에서)
        self.knock_back(dir_x, dir_y, steam.KNOCKBACK_SPEED, steam.KNOCKBACK_TIME)
        steam.explode_at(self, dir_x, dir_y)

    def on_fireball_hit(self, dir_x, dir_y, damage):
        # 불 공격: 밀려나며 피해를 받고 불타는 상태가 됨. 젖어 있었으면 증기 폭발 (젖음만 풀리고 불은 붙지 않음)
        self.hp = max(0, self.hp - damage)
        if self.is_wet() and not self.is_dead():
            self.wet_time = 0.0
            self.steam_explode(dir_x, dir_y)
            return
        self.knock_back(dir_x, dir_y)
        if not self.is_dead():
            self.ignite()

    def on_water_hit(self, dir_x, dir_y, damage):
        # 물 공격: 밀려나며 피해를 받고 젖어서 느려짐. 불타고 있었으면 증기 폭발 (불만 꺼지고 젖지는 않음)
        self.hp = max(0, self.hp - damage)
        if self.is_burning() and not self.is_dead():
            self.extinguish()
            self.steam_explode(dir_x, dir_y)
            return
        self.knock_back(dir_x, dir_y)
        self.extinguish()
        if not self.is_dead():
            self.wet_time = WET_TIME

    def on_electric_hit(self, dir_x, dir_y, damage):
        # 전기 공격: 밀려나며 피해를 받음
        self.hp = max(0, self.hp - damage)
        self.knock_back(dir_x, dir_y)

    def extinguish(self):
        # 불타는 상태를 끝냄: 남은 지속 피해는 받지 않음
        self.burn_time = 0.0
        self.burn_damage_left = 0.0

    def ignite(self):
        """'불타는' 상태로 만듦. 이미 불타는 중이어도 이전 지속 피해는 버리고 3초를 처음부터 다시 셈"""
        notice.request_science('combustion')  # 처음 불붙은 적이면 과학 노트
        self.burn_time = BURN_TIME
        self.burn_damage_left = self.BURN_DAMAGE
        self.wet_time = 0.0  # 불이 붙으면 말라 버림

    def is_wet(self):
        return self.wet_time > 0

    def speed_rate(self):
        # 젖어 있으면 느려짐
        return WET_SPEED_RATE if self.is_wet() else 1.0

    def place_feet_at(self, x, y):
        # 발 충돌 박스의 중심이 (x, y)에 오도록 위치를 맞춤
        self.x = x
        self.y = y + self.FOOT_OFFSET - self.FOOT_HEIGHT / 2

    def is_dead(self):
        return self.hp <= 0

    def is_burning(self):
        return self.burn_time > 0

    def update_burn(self, frame_time):
        if not self.is_burning():
            return
        if self.is_dead():
            self.burn_time = 0.0
            return
        # 남은 시간 중 이번 프레임이 차지하는 비율만큼 남은 피해를 줌: 마지막 프레임에 남은 피해가 모두 들어가 합이 정확히 BURN_DAMAGE
        damage = self.burn_damage_left * min(frame_time, self.burn_time) / self.burn_time
        self.burn_damage_left -= damage
        self.burn_time -= frame_time
        self.hp -= damage
        if self.hp < 1e-6:  # 소수 계산 오차로 HP가 0에 아주 가깝게 남는 것을 막음
            self.hp = 0
        if self.burn_time <= 0 or self.is_dead():
            self.hp = round(self.hp, 6)  # 소수 오차 정리 (예: 14.9999999 -> 15)
            self.burn_time = 0.0

    def is_knocked_back(self):
        return self.knockback_time > 0

    def touch(self, target):
        """target(카이)과 발이 부딪혔으면 쥐 반대쪽으로 밀어내며 피해를 줌"""
        if self.is_dead() or self.is_knocked_back() or not collide(self.get_bb(), target.get_bb()):
            return
        x, y = bb_center(self.get_bb())
        tx, ty = bb_center(target.get_bb())
        length = math.hypot(tx - x, ty - y)
        if length == 0:
            dir_x, dir_y = 0, -1  # 정확히 겹쳐 있으면 아래로 밀어냄
        else:
            dir_x, dir_y = (tx - x) / length, (ty - y) / length
        if target.on_hit(dir_x, dir_y, self.DAMAGE):
            sound.play(self.ATTACK_SOUND)

    def start_idle(self):
        self.dir_x, self.dir_y = 0, 0
        self.state_time = random.uniform(*IDLE_TIME)

    def start_walk(self):
        self.dir_x, self.dir_y = random.choice(list(DIRECTION_ROWS))
        self.row = DIRECTION_ROWS[(self.dir_x, self.dir_y)]
        self.state_time = random.uniform(*WALK_TIME)

    def is_moving(self):
        return (self.dir_x, self.dir_y) != (0, 0)

    def update_knockback(self, frame_time, obstacles):
        # 남은 시간에 비례해 속도가 줄어듦. 벽에 막힌 축은 더 밀리지 않음
        speed = self.knockback_speed * self.knockback_time / self.knockback_duration
        dx, dy = self.knockback_dir
        old_x = self.x
        self.x += dx * speed * frame_time
        if collide_any(self.get_bb(), obstacles):
            self.x = old_x
        old_y = self.y
        self.y += dy * speed * frame_time
        if collide_any(self.get_bb(), obstacles):
            self.y = old_y
        self.knockback_time -= frame_time
        if not self.is_knocked_back():
            self.start_idle()

    def distance_to(self, target):
        x, y = bb_center(self.get_bb())
        tx, ty = bb_center(target.get_bb())
        return math.hypot(tx - x, ty - y)

    def chase(self, target, frame_time, obstacles):
        x, y = bb_center(self.get_bb())
        tx, ty = bb_center(target.get_bb())
        dx, dy = tx - x, ty - y
        # 카이 쪽에 가장 가까운 8방향을 바라봄
        octant = round(math.degrees(math.atan2(dy, dx)) / 45) % 8
        self.dir_x, self.dir_y = OCTANT_DIRECTIONS[octant]
        self.row = DIRECTION_ROWS[(self.dir_x, self.dir_y)]
        if collide(self.get_bb(), target.get_bb()):
            return  # 이미 붙어 있으면 제자리에서 바라보기만 함
        length = math.hypot(dx, dy)
        old_x = self.x
        speed = self.CHASE_SPEED * self.speed_rate()
        self.x += dx / length * speed * frame_time
        if collide_any(self.get_bb(), obstacles):
            self.x = old_x
        old_y = self.y
        self.y += dy / length * speed * frame_time
        if collide_any(self.get_bb(), obstacles):
            self.y = old_y

    def update(self, frame_time, obstacles, target=None):
        self.anim_time += frame_time
        self.update_burn(frame_time)
        self.wet_time = max(0.0, self.wet_time - frame_time)
        if self.is_knocked_back():
            self.update_knockback(frame_time, obstacles)
            return
        if self.is_dead():
            self.death_time += frame_time
            if self.death_time >= DEATH_TIME:
                self.alive = False
            return
        # 증기 안에 있으면 카이를 보지 못해 추적하지 못하고 돌아다니기만 함
        if (target and self.distance_to(target) <= self.CHASE_RANGE and not steam.in_steam(self)
                and (self.can_reach is None or self.can_reach(self, target))):
            self.chasing = True
            self.chase(target, frame_time, obstacles)
            return
        if self.chasing:
            # 놓치면 잠깐 멈췄다가 다시 돌아다님
            self.chasing = False
            self.start_idle()
        self.state_time -= frame_time
        if self.state_time <= 0:
            if self.is_moving():
                self.start_idle()
            else:
                self.start_walk()
        if not self.is_moving():
            return
        length = math.hypot(self.dir_x, self.dir_y)
        old_x, old_y = self.x, self.y
        speed = self.SPEED * self.speed_rate()
        self.x += self.dir_x / length * speed * frame_time
        self.y += self.dir_y / length * speed * frame_time
        if collide_any(self.get_bb(), obstacles):
            # 벽이나 물체에 부딪히면 제자리로 돌아가 다른 방향으로 걸음
            self.x, self.y = old_x, old_y
            self.start_walk()

    def draw(self):
        if self.is_knocked_back():
            col = HIT_COL
        elif self.is_dead():
            col = DEATH_COLS[int(self.death_time * DEATH_FPS) % len(DEATH_COLS)]
        elif self.is_burning():
            # 불타는 동안은 빨간 불 프레임: 멈춰 있으면 첫 프레임
            col = BURN_FIRST_COL
            if self.is_moving():
                col += int(self.anim_time * WALK_FPS) % BURN_WALK_FRAMES
        elif self.is_wet():
            # 젖어 있는 동안은 파란 물 프레임: 느려진 만큼 천천히 걷고, 멈춰 있으면 첫 프레임
            col = WET_FIRST_COL
            if self.is_moving():
                col += int(self.anim_time * WALK_FPS * WET_SPEED_RATE) % WET_WALK_FRAMES
        elif self.is_moving():
            col = int(self.anim_time * WALK_FPS) % WALK_FRAMES
        else:
            col = 0
        Rat.image.clip_draw(col * FRAME_SIZE, SHEET_HEIGHT - (self.row + 1) * FRAME_SIZE,
                            FRAME_SIZE, FRAME_SIZE, self.x, self.y,
                            FRAME_SIZE * RAT_SCALE, FRAME_SIZE * RAT_SCALE)

    def draw_chase_range(self):
        # 디버그용: 추적 범위를 발 중심 기준 원으로 표시 (추적 중이면 빨강, 아니면 노랑)
        x, y = bb_center(self.get_bb())
        color = (255, 0, 0) if self.chasing else (255, 220, 0)
        draw_circle(x, y, int(self.CHASE_RANGE), *color)


def spawn_rats(count, areas, obstacles, min_distance=60, max_tries=200):
    """areas(캔버스 좌표 (left, bottom, right, top) 목록) 안의 무작위 위치에 쥐를 count마리 만듦.
    장애물과 겹치거나 다른 쥐와 너무 가까운 자리는 피함"""
    rats = []
    weights = [(r - l) * (t - b) for l, b, r, t in areas]  # 넓은 구역일수록 많이 나오게
    for _ in range(max_tries):
        if len(rats) >= count:
            break
        left, bottom, right, top = random.choices(areas, weights)[0]
        rat = Rat(0, 0)
        rat.x = random.uniform(left, right)
        rat.y = random.uniform(bottom, top) + FOOT_OFFSET * RAT_SCALE  # 발이 구역 안에 오도록
        if collide_any(rat.get_bb(), obstacles):
            continue
        if any(math.hypot(rat.x - other.x, rat.y - other.y) < min_distance for other in rats):
            continue
        rats.append(rat)
    return rats
