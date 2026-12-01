import math
import random

from pico2d import *

import game_world
import sound
import steam
from circuit_puzzle import Electric
from plasma import PlasmaBlast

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

# 페이즈가 바뀔 때: 하얗게 번쩍이며 다음 페이즈 색으로 바뀜. 그동안은 무적이고 하던 패턴이 끊김
PHASE_CHANGE_COLS = {2: (6, 7), 3: (10, 11)}   # 3행
PHASE_CHANGE_TIME = 1.4

# 페이즈 2: 바닥 배수구 4곳에서 물이 흘러나와 웅덩이가 생김. 물을 내보내는 신호(3행 8~9열)를 보낸 뒤 흘러나옴
FLOOD_COLS = (8, 9)
FLOOD_TIME = 1.2

# 페이즈 2 패턴: 바닥 전기. 충전하는 동안(3행 0~2열) 웅덩이 가장자리에 스파크가 튀며 예고하고,
#   방출할 때(3행 3~5열) 모든 웅덩이에 전기가 흐름. 웅덩이 안에 서 있으면 피해 (젖지 않은 바닥으로 피해야 함)
FLOOR_CHARGE_COLS = (0, 1, 2)
FLOOR_SHOCK_COLS = (3, 4, 5)
FLOOR_CHARGE_TIME = 1.3
FLOOR_SHOCK_TIME = 0.8
FLOOR_SHOCK_DAMAGE = 20

# 페이즈 3: 코어가 과열되어 ION_CYCLE마다 ION_WINDOW 동안 '이온화' 상태가 됨 (패턴과 상관없이 계속 돎)
#   이온화되기 직전 ION_WARN_TIME 동안은 주황 고리(3행 12~13열)로 예고, 이온화 상태는 3행 14~17열
#   페이즈 3이 시작되면 코어의 열로 바닥의 물웅덩이가 말라 없어짐
ION_CYCLE = 3.0
ION_WINDOW = 1.0
ION_WARN_TIME = 0.6
OVERHEAT_COLS = (12, 13)
ION_COLS = (14, 15, 16, 17)
ION_FPS = 10
# 이온화된 순간 불을 맞히면 플라즈마 과부하: 피해 90 x 보스 약점 1.5배. 과열 주기는 처음부터 다시 셈
#   코어에서 플라즈마 폭발(plasma.py)이 일어나 주변의 드론과 실험쥐도 휩쓸림
PLASMA_OVERLOAD_DAMAGE = 90
PLASMA_WEAKNESS = 1.5
PLASMA_ROW = 5
PLASMA_COLS = (0, 1, 2, 3, 4, 5)   # 5행: 보랏빛 플라즈마가 터져 퍼짐
PLASMA_FPS = 12
PLASMA_TIME = len(PLASMA_COLS) / PLASMA_FPS

# 패턴 사이에 쉬는 시간(초): 페이즈가 올라갈수록 짧아짐
PATTERN_INTERVAL = {1: (2.6, 3.6), 2: (2.2, 3.0), 3: (1.6, 2.4)}
FIRST_PATTERN_DELAY = 2.0

# 공통 패턴: 레이저 360도 회전. 충전하는 동안 레이저가 나갈 자리와 사거리를 보여 주고, 2초 동안 한 바퀴 돎
#   레이저는 사거리(LASER_LENGTH)까지만 닿으므로 방 가장자리(왼쪽, 오른쪽)로 피하면 맞지 않음
LASER_CHARGE_TIME = 1.0
LASER_TIME = 2.0            # 한 바퀴 도는 시간
LASER_RECOVER_TIME = 0.4
LASER_COUNT = {1: 2, 2: 3, 3: 4}  # 페이즈별 레이저 줄기 수 (고르게 벌어짐)
LASER_LENGTH = 340          # 코어 가운데에서 레이저 끝까지
LASER_START = 40            # 코어 가운데에서 레이저가 시작되는 거리 (구체 표면)
LASER_DAMAGE = 15
LASER_HIT_WIDTH = 18        # 카이 몸 가운데가 레이저 선에서 이 거리 안이면 맞음
LASER_ORIGIN_DY = -10       # 레이저가 나가는 높이 (코어 그림 가운데 기준)
KAI_BODY_HEIGHT = 30        # 카이 발에서 몸 가운데까지 (레이저에 맞는 자리)
# 5행 작은 프레임: 둘째 줄(y 1024~1087) 0~3열 발사 섬광 / 4~7열 바닥에 닿은 자리
#                  셋째 줄(y 1088~1103) 64x16: 0~3열 레이저 줄기 / 4~5열 예고 점선
SMALL_SIZE = 64
SMALL_LEFT = 1152
MUZZLE_CLIP_BOTTOM = SHEET_HEIGHT - 1088
BEAM_CLIP_BOTTOM, BEAM_HEIGHT = SHEET_HEIGHT - 1104, 16
BEAM_FRAMES, WARN_FIRST_COL = 4, 4
LASER_FPS = 16
BEAM_THICKNESS = 22

# 공통 패턴: 경비 드론 소환. 신호를 보낸 뒤 방 위쪽 양 끝에서 드론이 날아옴 (core_mode가 take_summons로 가져가 만듦)
SUMMON_TIME = 1.2
SUMMON_FPS = 6
MAX_DRONES = {1: 2, 2: 2, 3: 3}   # 페이즈별로 방에 있을 수 있는 드론 수 (이보다 적을 때만 소환)
MAX_RATS = {1: 0, 2: 4, 3: 2}     # 페이즈 2부터는 배수구에서 실험쥐도 기어 나옴


def segment_distance(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy
    t = 0.0 if length_sq == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def target_body(target):
    """카이 몸 가운데 (레이저에 맞는 자리)"""
    left, bottom, right, top = target.get_bb()
    return (left + right) / 2, bottom + KAI_BODY_HEIGHT


class Aegis:
    HURT_SOUND = 'aegis_hurt'  # 지지직 깨지는 디지털 잡음
    image = None

    def __init__(self, x, y, pod_positions, drain_positions, room_bounds):
        # (x, y): 코어 그림의 가운데 (받침대 위에 떠 있음). pod_positions: 위성 포드가 떠 있는 바닥 원판 가운데 4곳
        # drain_positions: 페이즈 2에 물이 흘러나오는 바닥 배수구 가운데 4곳
        # room_bounds: 방 안쪽 (left, bottom, right, top). 레이저는 벽에서 멈춤
        from aegis_parts import SatellitePod, Shield, Puddle  # aegis_parts가 이 모듈의 그림 정보를 쓰므로 여기서 불러옴
        if Aegis.image is None:
            Aegis.image = load_image(AEGIS_IMAGE)
        self.x, self.y = x, y
        self.room_bounds = room_bounds
        self.pods = []
        for px, py in pod_positions:
            self.pods.append(SatellitePod(px, py, self.pods))
        self.shield = Shield(x, y)
        self.puddles = [Puddle(px, py) for px, py in drain_positions]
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
        self.next_pattern_time = FIRST_PATTERN_DELAY
        self.laser_angle = 0.0      # 첫째 레이저 줄기의 각도 (라디안)
        self.laser_spin = 1         # 1: 반시계, -1: 시계 방향
        self.drone_count = 0        # 방에 있는 드론 수 (core_mode가 매 프레임 알려 줌)
        self.summons = 0            # 아직 core_mode가 가져가지 않은 소환 요청 수
        self.rat_count = 0          # 방에 있는 실험쥐 수 (core_mode가 매 프레임 알려 줌)
        self.rat_summons = 0
        self.new_phase = None       # 막 시작된 페이즈 (core_mode가 take_new_phase로 가져가 안내를 띄움)
        self.ion_clock = 0.0        # 페이즈 3의 과열 주기 시계 (0 ~ ION_CYCLE)
        self.plasma_time = None     # 플라즈마 과부하가 터진 뒤 흐른 시간 (터지는 그림), None이면 없음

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
        return self.is_dead() or self.state == 'phase_change'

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

    def is_ionized(self):
        return self.phase == 3 and self.state != 'phase_change' and self.ion_clock >= ION_CYCLE - ION_WINDOW

    def is_overheating(self):
        # 이온화되기 직전의 예고
        start = ION_CYCLE - ION_WINDOW - ION_WARN_TIME
        return self.phase == 3 and self.state != 'phase_change' and start <= self.ion_clock < ION_CYCLE - ION_WINDOW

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
            self.plasma_time = None
            for puddle in self.puddles:
                puddle.warning = False
                puddle.dry()  # 냉각수 공급이 끊겨 웅덩이가 빠짐
            self.set_state('dead')

    def steam_explode(self, dir_x, dir_y):
        self.take_damage(STEAM_DAMAGE)
        steam.explode_at(self, dir_x, dir_y)

    def plasma_overload(self):
        # 이온화된 코어에 불: 플라즈마 과부하
        self.ion_clock = 0.0
        self.burn_time = self.burn_damage_left = self.wet_time = 0.0
        self.plasma_time = 0.0
        game_world.add(PlasmaBlast(self.x, self.y))
        self.take_damage(PLASMA_OVERLOAD_DAMAGE * PLASMA_WEAKNESS)

    def on_plasma_hit(self, dir_x, dir_y, damage):
        pass  # 플라즈마 폭발은 이 코어에서 일어나므로 그 피해는 plasma_overload에서 이미 받음

    def on_fireball_hit(self, dir_x, dir_y, damage):
        if self.is_invulnerable() or self.blocked_by_shield():
            return
        self.take_damage(damage)
        if self.is_dead():
            return
        if self.is_ionized():
            self.plasma_overload()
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
        for puddle in self.puddles:
            puddle.update(frame_time)
        self.update_shield(frame_time)
        if self.plasma_time is not None:
            self.plasma_time += frame_time
            if self.plasma_time >= PLASMA_TIME:
                self.plasma_time = None
        if self.is_dead():
            self.death_time += frame_time
            return
        self.update_burn(frame_time)
        if self.is_dead():
            return
        for name in ('flash_time', 'wet_time', 'shock_time'):
            setattr(self, name, max(0.0, getattr(self, name) - frame_time))
        if self.target_phase() > self.phase and self.state != 'phase_change':
            self.start_phase_change()
        if self.phase == 3 and self.state != 'phase_change':
            self.ion_clock = (self.ion_clock + frame_time) % ION_CYCLE
        getattr(self, 'update_' + self.state)(frame_time, target)

    # ---- 페이즈 전환 ----
    def start_phase_change(self):
        # HP가 한 번에 크게 줄어 페이즈를 건너뛰어도 한 단계씩 바뀜
        self.phase += 1
        for puddle in self.puddles:
            puddle.warning = False
            if self.phase == 3:
                puddle.dry()  # 과열된 코어의 열로 물웅덩이가 마름
        self.burn_time = self.burn_damage_left = self.wet_time = self.shock_time = 0.0
        self.set_state('phase_change')

    def update_phase_change(self, frame_time, target):
        if self.state_time >= PHASE_CHANGE_TIME:
            self.new_phase = self.phase
            self.next_pattern_time = FIRST_PATTERN_DELAY
            # 페이즈 2가 시작되면 먼저 배수구로 물을 내보냄
            self.set_state('flood' if self.phase == 2 else 'idle')

    def update_flood(self, frame_time, target):
        if self.state_time >= FLOOD_TIME:
            for puddle in self.puddles:
                puddle.fill()
            self.rat_summons += MAX_RATS[self.phase] - self.rat_count  # 물과 함께 실험쥐가 쏟아져 나옴
            self.set_state('idle')

    def take_new_phase(self):
        """막 시작된 페이즈 번호를 가져감 (없으면 None)"""
        phase, self.new_phase = self.new_phase, None
        return phase

    # ---- 패턴 ----
    def patterns(self):
        """지금 페이즈에서 쓸 수 있는 패턴"""
        patterns = ['laser']
        if self.drone_count < MAX_DRONES[self.phase] or self.rat_count < MAX_RATS[self.phase]:
            patterns.append('summon')
        if self.phase == 2 and any(puddle.has_water() for puddle in self.puddles):
            patterns += ['floor_shock', 'floor_shock']  # 페이즈 2의 주 패턴이라 더 자주 고름
        return patterns

    def update_idle(self, frame_time, target):
        self.next_pattern_time -= frame_time
        if self.next_pattern_time <= 0:
            self.start_pattern(random.choice(self.patterns()), target)

    def start_pattern(self, pattern, target):
        self.next_pattern_time = random.uniform(*PATTERN_INTERVAL[self.phase])
        getattr(self, 'start_' + pattern)(target)

    def update_dead(self, frame_time, target):
        pass

    # 공통 패턴: 경비 드론 소환
    def start_summon(self, target):
        self.set_state('summon')

    def update_summon(self, frame_time, target):
        if self.state_time >= SUMMON_TIME:
            self.summons += max(0, MAX_DRONES[self.phase] - self.drone_count)
            self.rat_summons += max(0, MAX_RATS[self.phase] - self.rat_count)
            self.set_state('idle')

    # 페이즈 2 패턴: 바닥 전기
    def start_floor_shock(self, target):
        for puddle in self.puddles:
            puddle.warning = puddle.has_water()
        self.set_state('floor_charge')

    def update_floor_charge(self, frame_time, target):
        if self.state_time >= FLOOR_CHARGE_TIME:
            for puddle in self.puddles:
                puddle.warning = False
                puddle.electrify(FLOOR_SHOCK_TIME)
            self.set_state('floor_shock')
            sound.play('ion_shock')

    def update_floor_shock(self, frame_time, target):
        # 전기가 흐르는 동안 웅덩이 안에 발이 있으면 맞음 (무적 시간이 있어 한 번만)
        left, bottom, right, top = target.get_bb()
        fx, fy = (left + right) / 2, (bottom + top) / 2
        for puddle in self.puddles:
            if puddle.is_electrified() and puddle.contains(fx, fy):
                target.on_hit(0, 0, FLOOR_SHOCK_DAMAGE)
                break
        if self.state_time >= FLOOR_SHOCK_TIME:
            self.set_state('idle')

    def take_summons(self):
        """소환할 드론 수를 가져감 (가져가면 0이 됨)"""
        summons, self.summons = self.summons, 0
        return summons

    def take_rat_summons(self):
        """배수구에서 나올 실험쥐 수를 가져감 (가져가면 0이 됨)"""
        summons, self.rat_summons = self.rat_summons, 0
        return summons

    # 공통 패턴: 레이저 360도 회전
    def laser_origin(self):
        return self.x, self.y + LASER_ORIGIN_DY

    def laser_length(self, angle):
        """angle 방향 레이저의 길이: 사거리와 벽까지의 거리 중 짧은 쪽"""
        ox, oy = self.laser_origin()
        dx, dy = math.cos(angle), math.sin(angle)
        left, bottom, right, top = self.room_bounds
        length = LASER_LENGTH
        if dx > 1e-6:
            length = min(length, (right - ox) / dx)
        elif dx < -1e-6:
            length = min(length, (left - ox) / dx)
        if dy > 1e-6:
            length = min(length, (top - oy) / dy)
        elif dy < -1e-6:
            length = min(length, (bottom - oy) / dy)
        return max(LASER_START, length)

    def laser_angles(self):
        count = LASER_COUNT[self.phase]
        return [self.laser_angle + math.tau * i / count for i in range(count)]

    def start_laser(self, target):
        # 카이가 있는 쪽에서 조금 비켜난 각도에서 시작해서 돌아오며 쓸고 지나감
        ox, oy = self.laser_origin()
        tx, ty = target_body(target)
        self.laser_spin = random.choice((1, -1))
        self.laser_angle = math.atan2(ty - oy, tx - ox) - self.laser_spin * math.radians(60)
        self.set_state('laser_charge')

    def update_laser_charge(self, frame_time, target):
        if self.state_time >= LASER_CHARGE_TIME:
            self.set_state('laser')
            sound.play('laser')

    def update_laser(self, frame_time, target):
        self.laser_angle += self.laser_spin * math.tau * frame_time / LASER_TIME
        ox, oy = self.laser_origin()
        tx, ty = target_body(target)
        for angle in self.laser_angles():
            dx, dy = math.cos(angle), math.sin(angle)
            x1, y1 = ox + dx * LASER_START, oy + dy * LASER_START
            length = self.laser_length(angle)
            x2, y2 = ox + dx * length, oy + dy * length
            if segment_distance(tx, ty, x1, y1, x2, y2) <= LASER_HIT_WIDTH:
                # 레이저가 돌아가는 쪽으로 밀어냄 (무적 시간이 있어 한 번 맞으면 1초 동안 다시 맞지 않음)
                target.on_hit(-dy * self.laser_spin, dx * self.laser_spin, LASER_DAMAGE)
                break
        if self.state_time >= LASER_TIME:
            self.set_state('laser_recover')

    def update_laser_recover(self, frame_time, target):
        if self.state_time >= LASER_RECOVER_TIME:
            self.set_state('idle')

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
        if self.state == 'phase_change':
            # 앞쪽 절반은 번쩍임, 뒤쪽 절반은 다음 페이즈 색으로 바뀌는 중 (깜빡이며 새 페이즈의 모습과 번갈아)
            first, second = PHASE_CHANGE_COLS[self.phase]
            if self.state_time < PHASE_CHANGE_TIME / 2:
                return STATUS_ROW, first
            if int(self.state_time * 10) % 2 == 0:
                return STATUS_ROW, second
            return row, IDLE_COLS[0]
        if self.is_ionized():
            return STATUS_ROW, ION_COLS[int(self.anim_time * ION_FPS) % len(ION_COLS)]
        if self.is_overheating():
            return STATUS_ROW, OVERHEAT_COLS[int(self.anim_time * STATUS_FPS) % 2]
        if self.flash_time > 0:
            return row, HIT_COLS[0 if self.flash_time > FLASH_TIME / 2 else 1]
        if self.shock_time > 0:
            return row, SHOCK_COLS[status % 2]
        if self.is_burning():
            return row, BURN_COLS[status % 2]
        if self.is_wet():
            return row, WET_COLS[status % 2]
        if self.state == 'laser_charge':
            return row, LASER_CHARGE_COLS[min(int(self.state_time / (LASER_CHARGE_TIME / 2)), 1)]
        if self.state == 'laser':
            return row, LASER_FIRE_COLS[int(self.anim_time * IDLE_FPS * 2) % 2]
        if self.state == 'summon':
            return row, SUMMON_COLS[int(self.state_time * SUMMON_FPS) % len(SUMMON_COLS)]
        if self.state == 'flood':
            return STATUS_ROW, FLOOD_COLS[int(self.state_time * STATUS_FPS) % 2]
        if self.state == 'floor_charge':
            step = int(self.state_time / FLOOR_CHARGE_TIME * len(FLOOR_CHARGE_COLS))
            return STATUS_ROW, FLOOR_CHARGE_COLS[min(step, len(FLOOR_CHARGE_COLS) - 1)]
        if self.state == 'floor_shock':
            return STATUS_ROW, FLOOR_SHOCK_COLS[int(self.state_time * STATUS_FPS * 2) % len(FLOOR_SHOCK_COLS)]
        return row, IDLE_COLS[int(self.anim_time * IDLE_FPS) % len(IDLE_COLS)]

    def draw_y(self):
        if self.is_dead():
            return self.y
        return self.y + math.sin(self.anim_time * 2 * math.pi / BOB_PERIOD) * BOB_AMPLITUDE

    def draw_floor(self):
        """바닥에 깔리는 물웅덩이 (core_mode가 캐릭터들보다 먼저 그림)"""
        for puddle in self.puddles:
            puddle.draw()

    def draw(self):
        row, col = self.frame()
        y = self.draw_y()
        Aegis.image.clip_draw(col * FRAME_SIZE, SHEET_HEIGHT - (row + 1) * FRAME_SIZE, FRAME_SIZE, FRAME_SIZE,
                              self.x, y)
        if not self.is_dead():
            self.shield.draw(y)
        if self.plasma_time is not None:
            step = min(int(self.plasma_time * PLASMA_FPS), len(PLASMA_COLS) - 1)
            Aegis.image.clip_draw(PLASMA_COLS[step] * FRAME_SIZE, SHEET_HEIGHT - (PLASMA_ROW + 1) * FRAME_SIZE,
                                  FRAME_SIZE, FRAME_SIZE, self.x, y, FRAME_SIZE * 1.3, FRAME_SIZE * 1.3)

    def draw_attacks(self):
        """레이저처럼 캐릭터들 위에 그려야 하는 공격 (core_mode가 캐릭터를 모두 그린 뒤에 부름)"""
        if self.state == 'laser_charge':
            self.draw_laser_warning()
        elif self.state == 'laser':
            self.draw_lasers()
        elif self.state == 'floor_shock':
            # 받침대 아래로 흘러간 전기가 바닥 전선을 따라 웅덩이로 퍼지는 모습
            for puddle in self.puddles:
                if puddle.is_electrified():
                    Electric.bolt(self.x, self.ground_y(), puddle.x, puddle.y, 14)

    def draw_laser_warning(self):
        # 레이저가 나갈 자리를 깜빡이는 점선으로, 사거리를 원으로 보여 줌
        ox, oy = self.laser_origin()
        blink = 0.45 + 0.55 * (int(self.state_time * 8) % 2)
        draw_circle(int(ox), int(oy), LASER_LENGTH, 255, 70, 90, int(150 * blink))
        Aegis.image.opacify(blink)
        for angle in self.laser_angles():
            self.draw_beam_strip(ox, oy, angle, SMALL_LEFT + WARN_FIRST_COL * SMALL_SIZE, BEAM_HEIGHT * 1.5)
        Aegis.image.opacify(1)

    def draw_lasers(self):
        ox, oy = self.laser_origin()
        frame = int(self.anim_time * LASER_FPS)
        beam_left = SMALL_LEFT + (frame % BEAM_FRAMES) * SMALL_SIZE
        for angle in self.laser_angles():
            self.draw_beam_strip(ox, oy, angle, beam_left, BEAM_THICKNESS)
            dx, dy = math.cos(angle), math.sin(angle)
            length = self.laser_length(angle)
            # 코어에서 나가는 섬광과 레이저 끝이 바닥(벽)에 닿은 자리
            Aegis.image.clip_draw(SMALL_LEFT + (frame % 4) * SMALL_SIZE, MUZZLE_CLIP_BOTTOM, SMALL_SIZE, SMALL_SIZE,
                                  ox + dx * LASER_START, oy + dy * LASER_START)
            Aegis.image.clip_draw(SMALL_LEFT + (4 + frame % 4) * SMALL_SIZE, MUZZLE_CLIP_BOTTOM,
                                  SMALL_SIZE, SMALL_SIZE, ox + dx * length, oy + dy * length)

    def draw_beam_strip(self, ox, oy, angle, clip_left, thickness):
        # 64x16 조각을 레이저 방향으로 돌려서 시작점부터 끝까지 이어 붙임
        dx, dy = math.cos(angle), math.sin(angle)
        length = self.laser_length(angle)
        distance = LASER_START
        while distance < length:
            piece = min(SMALL_SIZE, length - distance)
            cx, cy = ox + dx * (distance + piece / 2), oy + dy * (distance + piece / 2)
            Aegis.image.clip_composite_draw(clip_left, BEAM_CLIP_BOTTOM, max(1, int(piece)), BEAM_HEIGHT, angle, '',
                                            cx, cy, piece, thickness)
            distance += piece
