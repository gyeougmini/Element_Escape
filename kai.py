import math

from pico2d import *

import game_world
import sound
from collision import collide_any
from electric import (ElectricBall, ElectricLaunch, ELECTRIC_IMAGE, LAUNCH_CLIP_BOTTOM as ELECTRIC_GLOW_CLIP_BOTTOM,
                      LAUNCH_SIZE as ELECTRIC_GLOW_SIZE)
from fire import Fireball, FireLaunch
from water import WaterBall, WATER_IMAGE

# 두 시트 모두 프레임 64x64, 8행(방향)이며 높이 512
# kai_animation_sheet.png: 9열 (0~5열 걷기), kai_idle.png: 2열
FRAME_SIZE = 64
SHEET_HEIGHT = 512
WALK_FRAMES = 6
IDLE_FRAMES = 2
WALK_FPS = 10  # 걷기 애니메이션 초당 프레임 수
# 발소리: 걷기 프레임 중 발이 바닥에 닿는 프레임에서 왼발/오른발 소리를 번갈아 냄
STEP_FRAMES = (2, 5)
STEP_SOUNDS = ('footstep_1', 'footstep_2')
IDLE_FPS = 2   # idle 애니메이션 초당 프레임 수
KAI_SCALE = 1.5
KAI_SPEED = 200  # 초당 이동 픽셀
# 탑뷰이므로 몸 전체가 아니라 발 부분만 충돌 박스로 사용
# 기절: HP가 0이 되면 kai_faint_sheet.png(128x128, 4프레임)를 차례로 보여 주고 마지막 프레임(쓰러져 연기)에서 멈춤
#   0 맞아서 번쩍 / 1 무릎을 꿇음 / 2 쓰러짐 / 3 쓰러진 채 연기 (kai_death_sheet.png의 배경을 투명하게 뺀 그림)
FAINT_IMAGE = 'sprite_sheet/sprite_sheet_kai/kai_faint_sheet.png'
FAINT_FRAME_SIZE = 128
FAINT_SCALE = 0.72         # 걷기 그림(64px x 1.5배)과 카이 크기가 같아지도록
FAINT_FRAME_TIMES = (0.3, 0.35, 0.4)  # 0~2번 프레임을 보여 주는 시간, 그 뒤로는 3번 프레임
FAINT_FOOT_MARGIN = 2      # 프레임 아래쪽 끝에서 그림자 아래쪽 끝까지 (원래 크기 기준)
FOOT_HALF_WIDTH = 15
FOOT_HEIGHT = 12

# fire_attack: kai_animation_sheet.png의 6~7열을 재생하고, 7열로 넘어갈 때 파이어볼 발사
ATTACK_COLS = (6, 7)
ATTACK_FRAME_TIME = 0.12  # 공격 프레임 하나의 시간(초)
ATTACK_DURATION = 0.3     # 공격 상태 전체 시간(초)
# 6~7열은 손에 불꽃이 그려져 있으므로, 불 없이(물/전기만) 쏠 때는 대신 kai_idle.png의 이 열(불꽃 없는 모습)을 쓰고
# 손의 물방울이 발사 순간까지 커지다가 발사되면 사라지게 함
WATER_ATTACK_IDLE_COL = 0
WATER_CHARGE_SCALE = 1.6  # 발사 직전 손의 물방울 크기 배율
FIRE_HEIGHT = 36          # 발에서 손까지의 높이: 파이어볼이 손 높이에서 나감
FIRE_SPAWN_DISTANCE = 30  # 몸 중심에서 파이어볼이 생기는 거리
READY_GLOW_SIZE = 64      # fire_ready 표시: fire_launch.png 첫 프레임을 손에 띄움
WATER_GLOW_SCALE = 0.6    # water_ready 표시: water.png에서 바라보는 방향의 물방울을 작게 손에 띄움
WATER_SHEET_HEIGHT = 512
ELECTRIC_GLOW_SCALE = 0.7  # electric_ready 표시: electric.png의 발사 섬광 첫 프레임(작은 스파크)을 손에 띄움
READY_GLOW_DISTANCE = 20  # 몸 중심에서 표시가 떨어진 거리

KAI_HP = 100
KAI_ENERGY = 100
FIRE_ENERGY_COST = 5  # 파이어볼 한 발에 쓰는 에너지
WATER_ENERGY_COST = 5  # 물 공격 한 발에 쓰는 에너지
ELECTRIC_ENERGY_COST = 5  # 전기 공격 한 발에 쓰는 에너지
ENERGY_REGEN = 3.5     # 초당 에너지 충전량
# 쥐에게 부딪히면 반대 방향으로 밀려남: 처음 속도에서 0까지 줄어들며 약 60px 이동
KNOCKBACK_SPEED = 480
KNOCKBACK_TIME = 0.25
# 맞은 뒤 이 시간(초) 동안은 다시 맞지 않음 (붙어 있는 동안 매 프레임 피해를 받지 않도록), 그동안 깜빡임
INVINCIBLE_TIME = 1.0
BLINK_FPS = 10

# (dir_x, dir_y) -> 시트의 행 번호 (위에서부터)
DIRECTION_ROWS = {
    (0, -1): 0,   # 정면
    (1, -1): 1,   # 오른쪽 아래
    (1, 0): 2,    # 오른쪽
    (1, 1): 3,    # 오른쪽 위
    (0, 1): 4,    # 뒤
    (-1, 1): 5,   # 왼쪽 위
    (-1, 0): 6,   # 왼쪽
    (-1, -1): 7,  # 왼쪽 아래
}
ROW_DIRECTIONS = {row: direction for direction, row in DIRECTION_ROWS.items()}
# 오른쪽부터 반시계 방향으로 45도씩의 8방향: 임의의 방향을 가장 가까운 8방향으로 맞출 때 사용
OCTANT_DIRECTIONS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]

# 키 -> (dir_x, dir_y) 변화량
KEY_DIRECTIONS = {
    SDLK_d: (1, 0),
    SDLK_a: (-1, 0),
    SDLK_w: (0, 1),
    SDLK_s: (0, -1),
}


class Kai:
    def __init__(self, x, y):
        self.walk_image = load_image('sprite_sheet/sprite_sheet_kai/kai_animation_sheet.png')
        self.idle_image = load_image('sprite_sheet/sprite_sheet_kai/kai_idle.png')
        self.ready_image = load_image('sprite_sheet/sprite_sheet_fire/fire_launch.png')
        self.water_ready_image = load_image(WATER_IMAGE)
        self.electric_ready_image = load_image(ELECTRIC_IMAGE)
        self.faint_image = load_image(FAINT_IMAGE)
        self.faint_time = 0.0  # HP가 0이 된 뒤 흐른 시간
        self.x, self.y = x, y
        self.dir_x, self.dir_y = 0, 0
        # 눌려 있는 방향키: 눌림을 못 받은 키의 뗌 신호가 와도 방향이 틀어지지 않도록 직접 기록
        self.pressed_keys = set()
        self.row = 0
        self.anim_time = 0.0
        self.state = 'idle'  # 'idle', 'walk', 'fire_attack'
        self.step_frame = None  # 발소리를 마지막으로 낸 걷기 프레임 (같은 프레임에서 두 번 내지 않도록)
        self.attack_time = 0.0
        self.fired = False
        # Q로 켜는 발사 준비 상태: 준비 중에도 걷거나 멈춰 있을 수 있으므로 state와 따로 관리
        self.fire_ready = False
        self.fire_dir = (0, -1)  # 파이어볼이 날아갈 방향 (길이 1)
        # E/R로 켜는 물/전기 준비 상태 (아직 공격은 없고 HUD 표시만)
        self.water_ready = False
        self.water_unlocked = False  # 물의 초능력 알약을 먹었는지
        self.electric_ready = False
        self.electric_unlocked = False  # 전기의 초능력 알약을 먹었는지
        self.max_hp = self.hp = KAI_HP
        self.max_energy = self.energy = KAI_ENERGY
        self.knockback_dir = (0, 0)
        self.knockback_time = 0.0
        self.invincible_time = 0.0

    def foot_y(self):
        # 프레임 아래쪽 끝을 발 위치로 사용
        return self.y - FRAME_SIZE * KAI_SCALE / 2

    def place_feet_at(self, x, y):
        # 발 충돌 박스의 중심이 (x, y)에 오도록 위치를 맞춤
        self.x = x
        self.y = y + FRAME_SIZE * KAI_SCALE / 2 - FOOT_HEIGHT / 2

    def get_bb(self):
        foot_y = self.foot_y()
        return (self.x - FOOT_HALF_WIDTH, foot_y,
                self.x + FOOT_HALF_WIDTH, foot_y + FOOT_HEIGHT)

    def hand_y(self):
        # 파이어볼이 나가는 손의 화면상 높이
        return self.foot_y() + FOOT_HEIGHT / 2 + FIRE_HEIGHT

    def stop(self):
        # 대화 등으로 조작을 막을 때: 눌려 있던 방향키를 잊고 멈춤
        self.pressed_keys.clear()
        self.dir_x, self.dir_y = 0, 0

    def is_moving(self):
        return (self.dir_x, self.dir_y) != (0, 0)

    def active_elements(self):
        # HUD에 켜서 보여줄 속성들
        ready = {'fire': self.fire_ready, 'water': self.water_ready, 'electric': self.electric_ready}
        return {name for name, on in ready.items() if on}

    def is_invincible(self):
        return self.invincible_time > 0

    def on_hit(self, dir_x, dir_y, damage):
        """부딪혀서 피해를 받음. dir: 밀려날 방향(길이 1). 무적 시간 중이면 무시하고 False"""
        if self.is_invincible():
            return False
        self.hp = max(0, self.hp - damage)
        self.knockback_dir = (dir_x, dir_y)
        self.knockback_time = KNOCKBACK_TIME
        self.invincible_time = INVINCIBLE_TIME
        sound.play('kai_hurt')
        return True

    def move(self, dx, dy, obstacles):
        # x, y를 따로 움직이고 부딪힌 축만 되돌려서 벽을 따라 미끄러지듯 이동
        old_x = self.x
        self.x += dx
        if collide_any(self.get_bb(), obstacles):
            self.x = old_x
        old_y = self.y
        self.y += dy
        if collide_any(self.get_bb(), obstacles):
            self.y = old_y

    def is_fainted(self):
        return self.hp <= 0

    def handle_event(self, event):
        if self.is_fainted():
            return  # 기절하면 조작할 수 없음
        if event.type == SDL_KEYDOWN and event.key == SDLK_q:
            # 발사 준비 토글: 한 번 더 누르면 취소
            if self.state != 'fire_attack':
                self.fire_ready = not self.fire_ready
            return
        if event.type == SDL_KEYDOWN and event.key == SDLK_e:
            # 물의 초능력 알약을 먹은 뒤에만 물 공격을 준비할 수 있음 (한 번 더 누르면 취소)
            if self.water_unlocked and self.state != 'fire_attack':
                self.water_ready = not self.water_ready
            return
        if event.type == SDL_KEYDOWN and event.key == SDLK_r:
            # 전기의 초능력 알약을 먹은 뒤에만 전기 공격을 준비할 수 있음 (한 번 더 누르면 취소)
            if self.electric_unlocked:
                self.electric_ready = not self.electric_ready
            return
        if event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
            if self.fire_ready or self.water_ready or self.electric_ready:
                # SDL 마우스 좌표는 위에서부터이므로 pico2d 좌표로 뒤집음
                self.aim_at(event.x, get_canvas_height() - 1 - event.y)
            return
        if event.type not in (SDL_KEYDOWN, SDL_KEYUP) or event.key not in KEY_DIRECTIONS:
            return
        if event.type == SDL_KEYDOWN:
            self.pressed_keys.add(event.key)
        else:
            self.pressed_keys.discard(event.key)
        self.dir_x = sum(KEY_DIRECTIONS[key][0] for key in self.pressed_keys)
        self.dir_y = sum(KEY_DIRECTIONS[key][1] for key in self.pressed_keys)

    def attack_cost(self):
        # 준비된 속성마다 한 발씩 쏘므로 그만큼 에너지를 씀
        return (FIRE_ENERGY_COST * self.fire_ready + WATER_ENERGY_COST * self.water_ready
                + ELECTRIC_ENERGY_COST * self.electric_ready)

    def aim_at(self, target_x, target_y):
        # 공격 중이거나 에너지가 모자라면 쏘지 않음
        if self.state == 'fire_attack' or self.energy < self.attack_cost():
            return
        dx, dy = target_x - self.x, target_y - self.hand_y()
        length = math.hypot(dx, dy)
        if length == 0:
            return
        self.energy -= self.attack_cost()
        self.fire_dir = (dx / length, dy / length)
        # 클릭한 쪽에 가장 가까운 8방향을 바라보게 함
        octant = round(math.degrees(math.atan2(dy, dx)) / 45) % 8
        self.row = DIRECTION_ROWS[OCTANT_DIRECTIONS[octant]]
        self.start_fire_attack()

    def start_fire_attack(self):
        self.state = 'fire_attack'
        self.attack_time = 0.0
        self.fired = False

    def launch_fireball(self):
        # 클릭한 방향(fire_dir)으로 준비된 속성의 공격을 발사 (여러 속성이 준비되어 있으면 모두)
        dir_x, dir_y = self.fire_dir
        spawn_x = self.x + dir_x * FIRE_SPAWN_DISTANCE
        spawn_y = self.hand_y() + dir_y * FIRE_SPAWN_DISTANCE
        if self.fire_ready:
            game_world.add(Fireball(spawn_x, spawn_y, dir_x, dir_y))
            game_world.add(FireLaunch(spawn_x, spawn_y))
            sound.play('fire_shot')
        if self.water_ready:
            game_world.add(WaterBall(spawn_x, spawn_y, dir_x, dir_y))
            sound.play('water_shot')
        if self.electric_ready:
            game_world.add(ElectricBall(spawn_x, spawn_y, dir_x, dir_y))
            game_world.add(ElectricLaunch(spawn_x, spawn_y))
            sound.play('electric_shot')

    def update(self, frame_time, obstacles):
        self.anim_time += frame_time
        if self.is_fainted():
            self.update_faint(frame_time)
            return
        self.invincible_time = max(0.0, self.invincible_time - frame_time)
        self.energy = min(self.max_energy, self.energy + ENERGY_REGEN * frame_time)
        if self.state == 'fire_attack':
            self.attack_time += frame_time
            if not self.fired and self.attack_time >= ATTACK_FRAME_TIME:
                self.launch_fireball()
                self.fired = True
        if self.state != 'fire_attack' or self.attack_time >= ATTACK_DURATION:
            self.state = 'walk' if self.is_moving() else 'idle'
        if self.knockback_time > 0:
            # 밀려나는 동안은 키 입력으로 움직이지 않음. 남은 시간에 비례해 속도가 줄어듦
            speed = KNOCKBACK_SPEED * self.knockback_time / KNOCKBACK_TIME
            dx, dy = self.knockback_dir
            self.move(dx * speed * frame_time, dy * speed * frame_time, obstacles)
            self.knockback_time -= frame_time
        elif self.is_moving():
            # 공격 중에는 이동만 하고, 바라보는 방향은 공격 방향으로 유지
            if self.state != 'fire_attack':
                self.row = DIRECTION_ROWS[(self.dir_x, self.dir_y)]
            self.move(self.dir_x * KAI_SPEED * frame_time, self.dir_y * KAI_SPEED * frame_time, obstacles)
            self.update_footsteps()

    def update_footsteps(self):
        # 걷기 애니메이션에서 발이 닿는 프레임이 되면 발소리 (공격하며 걸을 때도 같은 박자로)
        frame = int(self.anim_time * WALK_FPS) % WALK_FRAMES
        if frame in STEP_FRAMES and frame != self.step_frame:
            sound.play(STEP_SOUNDS[STEP_FRAMES.index(frame)])
        self.step_frame = frame

    def is_water_only_attack(self):
        # 물만 준비된 상태로 공격 중인지 (불꽃이 그려진 공격 프레임을 쓰지 않음)
        return self.state == 'fire_attack' and self.water_ready and not self.fire_ready

    def is_fireless_attack(self):
        # 불 없이(물/전기만) 공격 중인지: 손에 불꽃이 그려진 공격 프레임을 쓰지 않음
        return self.state == 'fire_attack' and not self.fire_ready

    def update_faint(self, frame_time):
        self.faint_time += frame_time
        self.dir_x, self.dir_y = 0, 0
        self.fire_ready = self.water_ready = self.electric_ready = False

    def faint_col(self):
        t = self.faint_time
        for col, duration in enumerate(FAINT_FRAME_TIMES):
            if t < duration:
                return col
            t -= duration
        return len(FAINT_FRAME_TIMES)

    def draw_faint(self):
        size = FAINT_FRAME_SIZE * FAINT_SCALE
        center_y = self.foot_y() + size / 2 - FAINT_FOOT_MARGIN * FAINT_SCALE
        self.faint_image.clip_draw(self.faint_col() * FAINT_FRAME_SIZE, 0, FAINT_FRAME_SIZE, FAINT_FRAME_SIZE,
                                   self.x, center_y, size, size)

    def draw(self):
        if self.is_fainted():
            self.draw_faint()
            return
        if self.is_fireless_attack():
            image, col = self.idle_image, WATER_ATTACK_IDLE_COL
        elif self.state == 'fire_attack':
            attack_frame = min(int(self.attack_time / ATTACK_FRAME_TIME), len(ATTACK_COLS) - 1)
            image, col = self.walk_image, ATTACK_COLS[attack_frame]
        elif self.state == 'walk':
            image, col = self.walk_image, int(self.anim_time * WALK_FPS) % WALK_FRAMES
        else:
            image, col = self.idle_image, int(self.anim_time * IDLE_FPS) % IDLE_FRAMES
        # 뒤쪽(위)을 보고 있으면 손이 몸에 가려지므로 준비 표시를 카이보다 먼저 그림
        facing_back = ROW_DIRECTIONS[self.row][1] > 0
        if facing_back:
            self.draw_ready_glow()
        # 무적 시간 중에는 깜빡임
        blink_off = self.is_invincible() and int(self.invincible_time * BLINK_FPS) % 2 == 1
        if not blink_off:
            # pico2d는 좌하단이 원점이므로 위에서부터의 행 번호를 뒤집어서 계산
            image.clip_draw(col * FRAME_SIZE, SHEET_HEIGHT - (self.row + 1) * FRAME_SIZE,
                            FRAME_SIZE, FRAME_SIZE,
                            self.x, self.y, FRAME_SIZE * KAI_SCALE, FRAME_SIZE * KAI_SCALE)
        if not facing_back:
            self.draw_ready_glow()

    def draw_ready_glow(self):
        # 바라보는 쪽 손 위치에 불꽃/물방울/스파크를 띄워 발사 준비 중임을 표시
        dir_x, dir_y = ROW_DIRECTIONS[self.row]
        length = math.hypot(dir_x, dir_y)
        x = self.x + dir_x / length * READY_GLOW_DISTANCE
        y = self.hand_y() + dir_y / length * READY_GLOW_DISTANCE
        if self.water_ready and not (self.is_water_only_attack() and self.fired):
            # water.png 행은 오른쪽부터 반시계 방향: 바라보는 방향의 물방울(꼬리가 몸 쪽)을 씀
            water_row = round(math.degrees(math.atan2(dir_y, dir_x)) / 45) % 8
            col = int(self.anim_time * 12) % 4
            size = READY_GLOW_SIZE * WATER_GLOW_SCALE
            if self.is_water_only_attack():
                # 발사 순간까지 물방울이 점점 커짐
                charge = min(1.0, self.attack_time / ATTACK_FRAME_TIME)
                size *= 1 + (WATER_CHARGE_SCALE - 1) * charge
            self.water_ready_image.clip_draw(col * READY_GLOW_SIZE, WATER_SHEET_HEIGHT - (water_row + 1) * READY_GLOW_SIZE,
                                             READY_GLOW_SIZE, READY_GLOW_SIZE, x, y, size, size)
        if self.electric_ready:
            size = ELECTRIC_GLOW_SIZE * ELECTRIC_GLOW_SCALE
            self.electric_ready_image.clip_draw(0, ELECTRIC_GLOW_CLIP_BOTTOM, ELECTRIC_GLOW_SIZE, ELECTRIC_GLOW_SIZE,
                                                x, y, size, size)
        if self.fire_ready:
            self.ready_image.clip_draw(0, 0, READY_GLOW_SIZE, READY_GLOW_SIZE, x, y)
