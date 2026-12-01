from pico2d import *

import notice
import plasma
import rat
import sound
from rat import Rat

# 장갑 쥐 (Armored Rat): 실험 쥐처럼 돌아다니다 카이를 추적하고 부딪히면 피해를 줌. 기획서 8.1 기준
#   HP 80, 이동 속도 140 / 접촉 15 (실험 쥐 160 / 10과의 비율로 이 게임의 실험 쥐 값에 맞춤)
#   단일 원소(불/물/전기) 피해는 50% 감소. 젖은 상태에서 전기에 맞으면 '감전' 반응: 피해 200%에 1.5초 동안 기절
#   불타는 상태에서 전기에 맞으면 '플라즈마 과부하' 반응: 몸에서 폭발이 일어나 주변 적과 나무 상자를 날림 (plasma.py)
#
# elec_rat.png: 배경이 투명한 시트, 34열 x 8행(4352x1024), 프레임 128x128. 행(방향)은 카이 시트와 같은 순서
# 0~6열 걷기 / 7~8열 공격 / 9열 맞음 / 10열 방어(아직 사용하지 않음) / 11~12열 기절 / 13~15열 감전
# 16~21열 불타는 상태 / 22~27열 젖음 상태 / 28~33열 이온화 상태(아직 사용하지 않음)
ARMORED_RAT_IMAGE = 'sprite_sheet/sprite_sheet_elec_rat/elec_rat.png'
FRAME_SIZE = 128
SHEET_HEIGHT = 1024
SCALE = 0.6
GROUND_MARGIN = 9  # 프레임 아래쪽 끝에서 발(그림자 아래쪽)까지 (원래 크기 기준)

WALK_FRAMES, WALK_FPS = 7, 10
HIT_COL = 9
DEATH_COLS, DEATH_FPS = (11, 12), 4
SHOCK_COLS, SHOCK_FPS = (13, 14, 15), 12
BURN_FIRST_COL, WET_FIRST_COL, STATUS_WALK_FRAMES = 16, 22, 6

ELEMENT_RESIST = 0.5   # 단일 원소 피해 배율
SHOCK_MULTIPLIER = 2.0  # 감전 반응 피해 배율
SHOCK_TIME = 1.5       # 감전 반응으로 기절하는 시간(초)


class ArmoredRat(Rat):
    HURT_SOUND = 'armored_rat_hurt'      # 찍찍 + 장갑에 맞는 쇳소리
    ATTACK_SOUND = 'armored_rat_attack'  # 낮게 끽 하며 물어뜯음
    image = None
    HP = 80
    DAMAGE = 8
    SPEED = rat.RAT_SPEED * 140 / 160
    CHASE_SPEED = rat.CHASE_SPEED * 140 / 160
    CHASE_RANGE = 260  # 발 가운데에서 이 거리 안에 카이가 들어오면 추격 (실험 쥐보다 멀리서 알아챔)
    FOOT_OFFSET = (FRAME_SIZE / 2 - GROUND_MARGIN) * SCALE  # 그림 중심에서 발 아래쪽 끝까지
    FOOT_HALF_WIDTH = 16
    FOOT_HEIGHT = 12
    HIT_HALF_WIDTH = 26
    HIT_BOTTOM, HIT_TOP = -FOOT_OFFSET, 18   # 발부터 등 위쪽까지
    BURN_DAMAGE = rat.BURN_DAMAGE * ELEMENT_RESIST

    def __init__(self, x, y):
        super().__init__(x, y)
        if ArmoredRat.image is None:
            ArmoredRat.image = load_image(ARMORED_RAT_IMAGE)
        self.shock_time = 0.0  # 감전으로 기절해 있는 남은 시간

    def is_shocked(self):
        return self.shock_time > 0

    def on_plasma_hit(self, dir_x, dir_y, damage):
        # 플라즈마 폭발: 원소 저항 없이 피해를 받고 멀리 밀려남
        self.hp = max(0, self.hp - damage)
        self.shock_time = 0.0
        self.extinguish()
        self.knock_back(dir_x, dir_y, plasma.KNOCKBACK_SPEED, plasma.KNOCKBACK_TIME)

    # ---- 공격에 맞음: 단일 원소 피해는 절반 ----
    def on_fireball_hit(self, dir_x, dir_y, damage):
        super().on_fireball_hit(dir_x, dir_y, damage * ELEMENT_RESIST)

    def on_water_hit(self, dir_x, dir_y, damage):
        super().on_water_hit(dir_x, dir_y, damage * ELEMENT_RESIST)

    def on_electric_hit(self, dir_x, dir_y, damage):
        if self.is_wet() and not self.is_dead():
            # 감전 반응: 젖은 몸에 전기가 흘러 큰 피해를 받고 그 자리에서 기절 (젖음은 풀림)
            notice.request_science('ion')  # 처음 일어난 감전이면 과학 노트
            sound.play('ion_shock')
            self.hp = max(0, self.hp - damage * SHOCK_MULTIPLIER)
            self.wet_time = 0.0
            if not self.is_dead():
                self.shock_time = SHOCK_TIME
                self.dir_x, self.dir_y = 0, 0
            return
        if self.is_burning() and not self.is_dead():
            # 플라즈마 과부하: 몸을 태우던 불에 전기가 더해져 폭발 (불은 꺼짐)
            self.extinguish()
            plasma.explode_at(self)
            return
        super().on_electric_hit(dir_x, dir_y, damage * ELEMENT_RESIST)

    def update(self, frame_time, obstacles, target=None):
        if self.is_shocked() and not self.is_dead():
            # 기절해 있는 동안은 움직이지 않음 (불타는 피해는 계속 받음)
            self.anim_time += frame_time
            self.update_burn(frame_time)
            self.shock_time = max(0.0, self.shock_time - frame_time)
            if not self.is_shocked():
                self.start_idle()
            return
        super().update(frame_time, obstacles, target)

    def touch(self, target):
        if not self.is_shocked():
            super().touch(target)

    def current_col(self):
        if self.is_knocked_back():
            return HIT_COL
        if self.is_dead():
            return DEATH_COLS[int(self.death_time * DEATH_FPS) % len(DEATH_COLS)]
        if self.is_shocked():
            return SHOCK_COLS[int(self.anim_time * SHOCK_FPS) % len(SHOCK_COLS)]
        step = int(self.anim_time * WALK_FPS)
        if self.is_burning():
            return BURN_FIRST_COL + (step % STATUS_WALK_FRAMES if self.is_moving() else 0)
        if self.is_wet():
            slow_step = int(self.anim_time * WALK_FPS * rat.WET_SPEED_RATE)
            return WET_FIRST_COL + (slow_step % STATUS_WALK_FRAMES if self.is_moving() else 0)
        return step % WALK_FRAMES if self.is_moving() else 0

    def draw(self):
        size = FRAME_SIZE * SCALE
        ArmoredRat.image.clip_draw(self.current_col() * FRAME_SIZE, SHEET_HEIGHT - (self.row + 1) * FRAME_SIZE,
                                   FRAME_SIZE, FRAME_SIZE, self.x, self.y, size, size)
