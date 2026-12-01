import math

from pico2d import *

import steam

# AEGIS: 스테이지 3 최종 보스, 연구소 중앙 방어 AI (HP 1000, 크기 192x192, 중앙 고정 코어 + 위성 포드 4개)
#   페이즈 1 (HP 100~70%): 보호막 ON. 위성 포드 4개를 먼저 부숴야 코어에 피해가 들어감
#   페이즈 2 (HP 70~35%): 바닥 배수구 4곳에서 물이 흘러나와 웅덩이가 생기고, 주기적으로 바닥에 전기를 흘림
#   페이즈 3 (HP 35~0%): 코어가 과열되어 3초마다 '이온화' 상태. 이온화된 순간 불을 맞히면 플라즈마 과부하
#   공통 패턴: 레이저 360도 회전, 경비 드론 소환
#
# aegis_all.png: 배경이 투명한 시트 3840x1152, 큰 프레임 192x192 (20열 x 6행)
#   0~2행: 페이즈 1(청록) / 2(노랑) / 3(주황) 코어. 각 행의 열 배치는 같음
#     0~3열 대기 / 4열 맞음(번쩍) / 5열 맞음(스파크) / 6~7열 레이저 충전 / 8~9열 레이저 발사
#     10~13열 드론 소환 신호 / 14~15열 젖음 / 16~17열 불타는 상태 / 18~19열 감전
#   3행: 0~2열 바닥 전기 충전 / 3~5열 바닥 전기 방출 / 6~7열 페이즈 2로 바뀜 / 8~9열 물 방출 신호
#        10~11열 페이즈 3으로 바뀜 / 12~13열 과열(이온화 예고) / 14~17열 이온화 상태
#   4행: 0~8열 쓰러짐 (마지막 열은 부서진 잔해) / 9~19열 보호막 (aegis_parts.py)
#   5행: 0~5열 플라즈마 과부하 / 6열부터 작은 프레임 64x64: 위성 포드, 레이저 (aegis_parts.py)
AEGIS_IMAGE = 'sprite_sheet/sprite_sheet_boss/aegis_all.png'
FRAME_SIZE = 192
SHEET_HEIGHT = 1152
IDLE_COLS = (0, 1, 2, 3)
HIT_COLS = (4, 5)
LASER_CHARGE_COLS = (6, 7)
LASER_FIRE_COLS = (8, 9)
SUMMON_COLS = (10, 11, 12, 13)
WET_COLS = (14, 15)
BURN_COLS = (16, 17)
SHOCK_COLS = (18, 19)
STATUS_ROW = 3
DEATH_ROW = 4
DEATH_COLS = tuple(range(9))
IDLE_FPS = 6
STATUS_FPS = 6
DEATH_FPS = 5
BOB_AMPLITUDE = 3    # 코어가 위아래로 떠 있는 폭(px)
BOB_PERIOD = 1.6

# 공격에 맞는 코어 박스 (그림 가운데 기준). 받침대 위에 떠 있는 구체 부분
HIT_HALF_WIDTH = 64
HIT_BOTTOM, HIT_TOP = -85, 64
# 바닥(받침대) 자리: 그리는 순서와 증기 폭발 자리에 씀 (그림 가운데에서 받침대 가운데까지)
GROUND_OFFSET = 90

AEGIS_HP = 1000
PHASE_2_RATIO = 0.70
PHASE_3_RATIO = 0.35
FLASH_TIME = 0.15

# 원소 반응 (보스는 움직이지 않으므로 밀려나지 않음)
BURN_TIME = 3.0
BURN_DAMAGE = 15        # 불타는 동안 합쳐서 받는 지속 피해
WET_TIME = 3.0
SHOCK_LOOK_TIME = 0.5   # 전기에 맞으면 잠깐 감전 모습
STEAM_DAMAGE = 40       # 젖은 채 불, 불타는 채 물에 맞으면 증기 폭발
SHOCK_DAMAGE = 40       # 젖은 채 전기에 맞으면 감전
DEATH_TIME = len(DEATH_COLS) / DEATH_FPS


class Aegis:
    image = None

    def __init__(self, x, y, pod_positions):
        # (x, y): 코어 그림의 가운데 (받침대 위에 떠 있음). pod_positions: 위성 포드가 떠 있는 바닥 원판 가운데 4곳
        from aegis_parts import SatellitePod, Shield  # aegis_parts가 이 모듈의 그림 정보를 쓰므로 여기서 불러옴
        if Aegis.image is None:
            Aegis.image = load_image(AEGIS_IMAGE)
        self.x, self.y = x, y
        self.pods = []
        for px, py in pod_positions:
            self.pods.append(SatellitePod(px, py, self.pods))
        self.shield = Shield(x, y)
        self.hp = self.max_hp = AEGIS_HP
        self.phase = 1
        self.state = 'idle'
        self.state_time = 0.0
        self.anim_time = 0.0
        self.flash_time = 0.0
        self.burn_time = 0.0
        self.burn_damage_left = 0.0
        self.wet_time = 0.0
        self.shock_time = 0.0
        self.death_time = 0.0

    # ---- 상태 ----
    def is_dead(self):
        return self.hp <= 0

    def is_death_done(self):
        return self.is_dead() and self.death_time >= DEATH_TIME

    def is_burning(self):
        return self.burn_time > 0

    def is_wet(self):
        return self.wet_time > 0

    def is_invulnerable(self):
        return self.is_dead()

    def is_shielded(self):
        return self.shield.is_up()

    def alive_pods(self):
        return [pod for pod in self.pods if not pod.is_destroyed()]

    def blocked_by_shield(self):
        """보호막이 켜져 있으면 공격을 막고(물결) True"""
        if self.is_shielded():
            self.shield.block()
            return True
        return False

    def hp_ratio(self):
        return self.hp / self.max_hp

    def target_phase(self):
        # 남은 HP로 정해지는 페이즈
        ratio = self.hp_ratio()
        if ratio > PHASE_2_RATIO:
            return 1
        if ratio > PHASE_3_RATIO:
            return 2
        return 3

    # ---- 위치와 충돌 박스 ----
    def ground_y(self):
        return self.y - GROUND_OFFSET

    def foot_y(self):
        return self.ground_y()

    def get_bb(self):
        # 받침대 가운데의 작은 박스 (증기 폭발 구름이 생기는 바닥 자리)
        gy = self.ground_y()
        return (self.x - 30, gy - 10, self.x + 30, gy + 10)

    def get_hit_bb(self):
        return (self.x - HIT_HALF_WIDTH, self.y + HIT_BOTTOM, self.x + HIT_HALF_WIDTH, self.y + HIT_TOP)

    # ---- 공격에 맞음 ----
    def take_damage(self, damage):
        if self.is_dead():
            return
        self.hp = max(0, self.hp - damage)
        if self.hp < 1e-6:
            self.hp = 0
        self.flash_time = FLASH_TIME
        if self.is_dead():
            self.burn_time = self.wet_time = self.shock_time = 0.0
            self.set_state('dead')

    def steam_explode(self, dir_x, dir_y):
        self.take_damage(STEAM_DAMAGE)
        steam.explode_at(self, dir_x, dir_y)

    def on_fireball_hit(self, dir_x, dir_y, damage):
        if self.is_invulnerable() or self.blocked_by_shield():
            return
        self.take_damage(damage)
        if self.is_dead():
            return
        if self.is_wet():
            # 젖은 코어에 불: 증기 폭발
            self.wet_time = 0.0
            self.steam_explode(dir_x, dir_y)
            return
        self.burn_time = BURN_TIME
        self.burn_damage_left = BURN_DAMAGE

    def on_water_hit(self, dir_x, dir_y, damage):
        if self.is_invulnerable() or self.blocked_by_shield():
            return
        self.take_damage(damage)
        if self.is_dead():
            return
        if self.is_burning():
            # 불타는 코어에 물: 증기 폭발 (불은 꺼짐)
            self.burn_time = self.burn_damage_left = 0.0
            self.steam_explode(dir_x, dir_y)
            return
        self.wet_time = WET_TIME

    def on_electric_hit(self, dir_x, dir_y, damage):
        if self.is_invulnerable() or self.blocked_by_shield():
            return
        self.shock_time = SHOCK_LOOK_TIME
        if self.is_wet():
            # 젖은 코어에 전기: 감전 (젖음은 풀림)
            self.wet_time = 0.0
            self.take_damage(SHOCK_DAMAGE)
            return
        self.take_damage(damage)

    def update_burn(self, frame_time):
        if not self.is_burning():
            return
        damage = self.burn_damage_left * min(frame_time, self.burn_time) / self.burn_time
        self.burn_damage_left -= damage
        self.burn_time -= frame_time
        self.take_damage(damage)
        self.flash_time = 0.0  # 지속 피해로는 번쩍이지 않음
        if self.burn_time <= 0:
            self.hp = round(self.hp, 6)
            self.burn_time = 0.0

    # ---- 움직임 ----
    def set_state(self, state):
        self.state = state
        self.state_time = 0.0

    def update(self, frame_time, target):
        self.anim_time += frame_time
        self.state_time += frame_time
        for pod in self.pods:
            pod.update(frame_time)
        self.update_shield(frame_time)
        if self.is_dead():
            self.death_time += frame_time
            return
        self.update_burn(frame_time)
        if self.is_dead():
            return
        for name in ('flash_time', 'wet_time', 'shock_time'):
            setattr(self, name, max(0.0, getattr(self, name) - frame_time))
        self.phase = self.target_phase()

    def update_shield(self, frame_time):
        # 포드가 하나 남으면 보호막에 금이 가고, 모두 부서지면 깨짐
        alive = len(self.alive_pods())
        if alive <= 1:
            self.shield.crack()
        if alive == 0:
            self.shield.shatter()
        self.shield.update(frame_time)

    # ---- 그리기 ----
    def frame(self):
        """(행, 열): 지금 그릴 큰 프레임"""
        if self.is_dead():
            return DEATH_ROW, DEATH_COLS[min(int(self.death_time * DEATH_FPS), len(DEATH_COLS) - 1)]
        row = self.phase - 1
        status = int(self.anim_time * STATUS_FPS)
        if self.flash_time > 0:
            return row, HIT_COLS[0 if self.flash_time > FLASH_TIME / 2 else 1]
        if self.shock_time > 0:
            return row, SHOCK_COLS[status % 2]
        if self.is_burning():
            return row, BURN_COLS[status % 2]
        if self.is_wet():
            return row, WET_COLS[status % 2]
        return row, IDLE_COLS[int(self.anim_time * IDLE_FPS) % len(IDLE_COLS)]

    def draw_y(self):
        if self.is_dead():
            return self.y
        return self.y + math.sin(self.anim_time * 2 * math.pi / BOB_PERIOD) * BOB_AMPLITUDE

    def draw(self):
        row, col = self.frame()
        y = self.draw_y()
        Aegis.image.clip_draw(col * FRAME_SIZE, SHEET_HEIGHT - (row + 1) * FRAME_SIZE, FRAME_SIZE, FRAME_SIZE,
                              self.x, y)
        if not self.is_dead():
            self.shield.draw(y)
