from pico2d import *

import random

import ending_mode
import game_framework
import game_world
from aegis import Aegis
from aegis_parts import ChainShock
from alloy_door import AlloyDoor
from background import Background, WALL
from circuit_puzzle import Electric
from collision import collide, draw_bb, push_out_offset
from dialogue import FONT_PATH
from drone import Drone
from hud import ElementHud
from kai import Kai, DIRECTION_ROWS
from notice import NoticeQueue
from rat import Rat

# 중앙 코어실(core_bg.png): 스테이지 3의 격리 실험실에서 중앙 코어 문으로 들어오면 나오는 단계 (AEGIS 보스 방)
CORE_IMAGE = 'sprite_sheet/sprite_sheet_bg/core_bg.png'
# 통과할 수 없는 벽과 물체: core_bg.png 기준 (left, top, right, bottom), 위에서부터의 픽셀 좌표
CORE_OBSTACLES = [
    # 외벽
    (0, 0, 1024, 130, WALL),     # 위 (서버 랙, AEGIS 화면, 합금 출구 포함)
    (0, 705, 1024, 768, WALL),   # 아래 (오른쪽 아래 입구 포함)
    (0, 0, 64, 768, WALL),       # 왼쪽
    (960, 0, 1024, 768, WALL),   # 오른쪽
]
# 가운데 코어 받침대 (둘레의 작은 원판과 전선은 바닥이라 지나갈 수 있음)
# 받침대는 낮아서 공격은 그 위로 날아가 AEGIS 코어에 맞으므로, game_world.obstacles에는 넣지 않고 이동할 때만 막음
PEDESTAL_BOX = (400, 362, 628, 490)
ROOM_BOX = (64, 130, 960, 705)    # 방 안쪽 (AEGIS의 레이저가 벽에서 멈춤)
# AEGIS가 소환한 경비 드론이 나타나는 곳: 왼쪽 위 서버 랙 앞, 오른쪽 위 합금 출구 앞 (그림자 가운데)
DRONE_SPAWN_IMAGE_POSITIONS = [(160, 190), (864, 190), (512, 190)]
DRONE_BOUNDS = (80, 170, 944, 690)   # 드론이 날아다닐 수 있는 범위 (left, top, right, bottom)
SPAWN_FLASH_TIME = 0.3
RAT_CHASE_RANGE = 320  # 배수구에서 나온 실험쥐는 AEGIS의 명령을 받아 멀리서도 카이를 쫓음
# 카이가 물웅덩이에 전기를 쏘면 웅덩이 안과 가장자리 근처(웅덩이를 이 배율로 넓힌 곳)의 실험쥐가 감전됨
PUDDLE_SWEEP_SCALE = 1.3
PUDDLE_SWEEP_DAMAGE = 40  # 실험쥐(HP 30)를 한 번에 쓰러뜨림
AEGIS_IMAGE_POS = (512, 362)      # AEGIS 코어 그림의 가운데: 받침대 위에 떠 있음
# 위성 포드 4개가 떠 있는 받침대 둘레의 작은 원판 가운데
POD_IMAGE_POSITIONS = [(352, 288), (672, 288), (352, 544), (672, 544)]
# 페이즈 2에 물이 흘러나오는 바닥 배수구 4곳 (가운데)
DRAIN_IMAGE_POSITIONS = [(224, 224), (800, 224), (224, 608), (800, 608)]
# 위쪽 AEGIS 화면의 '보호막' 표시등 4개: 살아 있는 위성 포드 수만큼 켜짐 (left, top, right, bottom)
SHIELD_DOT_BOXES = [(616 + 14 * i, 102, 626 + 14 * i, 112) for i in range(4)]
SHIELD_DOT_ON = (64, 200, 215)
SHIELD_DOT_OFF = (40, 44, 62)
# 오른쪽 위 합금 출구: AEGIS를 쓰러뜨린 뒤 불로 달구고 전기를 맞히면 플라즈마로 터져 뚫림
ALLOY_DOOR_BOX = (824, 77, 904, 128)
# 뚫린 합금 출구 바로 앞: 카이의 발이 여기에 닿으면(문 쪽 벽에 붙으면) 연구소를 탈출 (위쪽 끝 130이 위쪽 벽의 아래쪽 끝)
EXIT_ENTRY_BOX = (830, 130, 898, 140)
EXIT_DELAY = 0.8                  # 문이 터지고 연기가 걷혀 나갈 수 있게 되기까지
KAI_START_IMAGE_POS = (864, 660)  # 시작 위치: 오른쪽 아래 입구 안쪽 발판 (위에서부터의 픽셀 좌표)
# 보스 HP 바 (화면 위쪽 가운데, 캔버스 좌표)
BOSS_BAR_WIDTH = 460
BOSS_BAR_HEIGHT = 12
BOSS_BAR_TOP_MARGIN = 44
BOSS_NAME = 'AEGIS'
PHASE_MARK_RATIOS = (0.70, 0.35)  # 페이즈가 바뀌는 HP 자리
# AEGIS의 방송과 공략 안내: (문구, 보여 주는 시간, 나타나기 전 기다리는 시간). 차례로 하나씩 보여 줌
START_NOTICES = [('AEGIS: "모든 원소 반응 패턴\n분석 완료. 탈출 확률 0%."', 2.8, 0.6),
                 ('보호막은 포드가 유지한다\n젖은 포드에 전기를 맞혀 보자', 3.0, 0.2),
                 ('레이저는 붉은 원까지 닿는다\n원 밖으로 피하자', 3.0, 0.2)]
SHIELD_BREAK_NOTICES = [('보호막 해제!\n이제 코어에 공격이 들어간다', 2.2, 0.2)]
PHASE_NOTICES = {
    2: [('AEGIS: "냉각수 방출.\n바닥에 전류를 흘린다."', 2.4, 0.0),
        ('물이 없는 바닥으로 피하자\n웅덩이에 전기로 쥐를 감전!', 3.0, 0.2)],
    3: [('AEGIS: "경고. 코어 과열."', 2.2, 0.0),
        ('코어가 이온화된 순간\n불을 맞혀 플라즈마 과부하!', 3.0, 0.2)],
}
DEFEAT_NOTICES = [('AEGIS: "계산... 불가..."', 2.2, 0.3),
                  ('AEGIS를 쓰러뜨렸다!', 2.5, 0.2),
                  ('합금문을 플라즈마로 터뜨리자\n불로 달군 문에 전기를 쏘자', 3.5, 0.2)]
DOOR_BLOWN_NOTICES = [('합금문이 뚫렸다!\n밖으로 나가자', 2.5, 0.6)]

show_bbs = False  # F1로 충돌 박스 표시 토글
boss_font = None
carried_stats = None  # 이전 단계에서 넘겨받은 (HP, 에너지, 물/전기의 초능력을 얻었는지), 없으면 처음 값
# 디버깅용: 이전 단계 없이 중앙 코어실부터 시작하면(Element_Escape.py에서 바로 실행) 물/전기 공격을 가진 상태로 시작
DEBUG_START_WITH_POWERS = True


def carry_over(kai):
    """이전 단계의 카이 HP, 에너지, 물/전기의 초능력을 이 단계로 넘김 (fade_to 전에 호출)"""
    global carried_stats
    carried_stats = (kai.hp, kai.energy, kai.water_unlocked, kai.electric_unlocked)


def to_canvas_box(box):
    left, top, right, bottom = box
    return (background.to_canvas_x(left), background.to_canvas_y(bottom),
            background.to_canvas_x(right), background.to_canvas_y(top))


def update_obstacles():
    # 합금 출구는 위쪽 벽보다 먼저 맞도록 목록 앞에 둠 (터지면 빠짐)
    door = alloy_door.get_obstacle()
    game_world.obstacles = ([door] if door else []) + background.get_obstacles()


def obstacle_bbs():
    # 걸어서 지나갈 수 없는 곳: 공격이 부딪히는 장애물 + 코어 받침대 + 살아 있는 위성 포드
    return [bb for bb, _, _ in game_world.obstacles] + [pedestal_bb] + [pod.get_bb() for pod in aegis.alive_pods()]


class SpawnFlash:
    """드론이 소환되는 자리에서 번쩍이는 전기 섬광"""

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.time = 0.0
        self.alive = True

    def update(self, frame_time):
        self.time += frame_time
        if self.time >= SPAWN_FLASH_TIME:
            self.alive = False

    def draw(self):
        Electric.flash(self.x, self.y, min(2, int(self.time / SPAWN_FLASH_TIME * 3)), 1.6)
        Electric.spark(self.x, self.y, 0.8)


def check_events():
    # 보호막이 깨지거나, 페이즈가 바뀌거나, 쓰러지면 AEGIS의 방송과 공략 안내를 띄움
    global shield_was_up, defeated
    if shield_was_up and not aegis.is_shielded():
        shield_was_up = False
        notices.push(*SHIELD_BREAK_NOTICES)
    phase = aegis.take_new_phase()
    if phase in PHASE_NOTICES:
        notices.show(*PHASE_NOTICES[phase])  # 지난 페이즈의 안내는 건너뜀
    if aegis.is_dead() and not defeated:
        defeated = True
        notices.show(*DEFEAT_NOTICES)
        shut_down_minions()
        alloy_door.arm()  # 이제 합금 출구를 플라즈마로 터뜨릴 수 있음


def shut_down_minions():
    # AEGIS가 쓰러지면 명령을 받던 드론과 실험쥐도 멈춰 쓰러짐
    for drone in drones:
        drone.take_damage(drone.hp)
    for rat in rats:
        rat.hp = 0
        rat.extinguish()


def update_hittables():
    # 살아 있는 위성 포드, 드론과 코어 (쓰러지면 공격이 지나감)
    game_world.hittables = (aegis.alive_pods() + [drone for drone in drones if not drone.is_dead()]
                            + [rat for rat in rats if not rat.is_dead()]
                            + ([] if aegis.is_dead() else [aegis]))


def spawn_drones(count):
    # 소환 자리에 차례로 드론을 만듦
    bounds = to_canvas_box(DRONE_BOUNDS)
    for x, y in DRONE_SPAWN_IMAGE_POSITIONS[:count]:
        cx, cy = background.to_canvas_x(x), background.to_canvas_y(y)
        drones.append(Drone(cx, cy, bounds))
        game_world.add(SpawnFlash(cx, cy + 30))


def sweep_rats():
    # 카이가 전기를 쏜 웅덩이마다, 그 근처 실험쥐에게 번개가 이어지며 감전시킴
    for puddle in aegis.puddles:
        if not puddle.take_charge():
            continue
        for rat in rats:
            if rat.is_dead():
                continue
            left, bottom, right, top = rat.get_bb()
            x, y = (left + right) / 2, (bottom + top) / 2
            if puddle.contains(x, y, PUDDLE_SWEEP_SCALE):
                dx, dy = x - puddle.x, y - puddle.y
                length = (dx * dx + dy * dy) ** 0.5
                rat.on_electric_hit(*((dx / length, dy / length) if length else (0, -1)), PUDDLE_SWEEP_DAMAGE)
                game_world.add(ChainShock([(puddle.x, puddle.y), (rat.x, rat.y)]))


def spawn_rats(count):
    # 배수구에서 실험쥐가 기어 나옴 (배수구마다 돌아가며)
    drains = random.sample(aegis.puddles, len(aegis.puddles))
    for i in range(count):
        drain = drains[i % len(drains)]
        rat = Rat(0, 0)
        rat.CHASE_RANGE = RAT_CHASE_RANGE
        rat.place_feet_at(drain.x + random.uniform(-12, 12), drain.y + random.uniform(-8, 8))
        rats.append(rat)


def draw_shield_dots():
    # 위쪽 AEGIS 화면의 '보호막' 표시등: 살아 있는 포드 수만큼 켜짐 (둥근 점이라 십자 모양 두 칸으로 그림)
    alive = len(aegis.alive_pods())
    for i, box in enumerate(SHIELD_DOT_BOXES):
        left, bottom, right, top = to_canvas_box(box)
        color = SHIELD_DOT_ON if i < alive else SHIELD_DOT_OFF
        inset_x, inset_y = (right - left) * 0.2, (top - bottom) * 0.2
        draw_rectangle(left, bottom + inset_y, right, top - inset_y, *color, 255, filled=True)
        draw_rectangle(left + inset_x, bottom, right - inset_x, top, *color, 255, filled=True)


def draw_boss_bar():
    # 화면 위쪽 가운데에 보스 이름과 남은 HP, 페이즈가 바뀌는 자리
    if aegis.is_death_done():
        return
    center_x = get_canvas_width() / 2
    top = get_canvas_height() - BOSS_BAR_TOP_MARGIN
    left = center_x - BOSS_BAR_WIDTH / 2
    bottom = top - BOSS_BAR_HEIGHT
    boss_font.draw(left, top + 12, BOSS_NAME, (235, 235, 235))
    draw_rectangle(left - 2, bottom - 2, left + BOSS_BAR_WIDTH + 2, top + 2, 20, 20, 25, 230, filled=True)
    ratio = aegis.hp_ratio()
    if ratio > 0:
        draw_rectangle(left, bottom, left + BOSS_BAR_WIDTH * ratio, top, 200, 40, 40, 255, filled=True)
    for mark in PHASE_MARK_RATIOS:
        x = left + BOSS_BAR_WIDTH * mark
        draw_rectangle(x - 1, bottom, x + 1, top, 240, 200, 80, 255, filled=True)


def init():
    global background, kai, hud, aegis, pedestal_bb, boss_font, drones, rats
    global notices, shield_was_up, defeated
    global alloy_door, exit_bb, door_notice_shown, leaving
    width, height = get_canvas_width(), get_canvas_height()
    background = Background(width, height, CORE_IMAGE, None, CORE_OBSTACLES)
    alloy_door = AlloyDoor(background, ALLOY_DOOR_BOX)
    exit_bb = to_canvas_box(EXIT_ENTRY_BOX)
    door_notice_shown = False
    leaving = False  # 연구소 밖으로 나가는 중 (페이드 아웃 동안 다시 부르지 않도록)
    pedestal_bb = to_canvas_box(PEDESTAL_BOX)
    drones = []
    rats = []
    notices = NoticeQueue(*START_NOTICES)
    shield_was_up = True
    defeated = False
    update_obstacles()
    if boss_font is None:
        boss_font = load_font(FONT_PATH, 20)
    aegis = Aegis(background.to_canvas_x(AEGIS_IMAGE_POS[0]), background.to_canvas_y(AEGIS_IMAGE_POS[1]),
                  [(background.to_canvas_x(x), background.to_canvas_y(y)) for x, y in POD_IMAGE_POSITIONS],
                  [(background.to_canvas_x(x), background.to_canvas_y(y)) for x, y in DRAIN_IMAGE_POSITIONS],
                  to_canvas_box(ROOM_BOX))
    update_hittables()
    game_world.electric_targets = []
    game_world.plasma_targets = []
    hud = ElementHud()
    kai = Kai(0, 0)
    if carried_stats:
        kai.hp, kai.energy, kai.water_unlocked, kai.electric_unlocked = carried_stats
    elif DEBUG_START_WITH_POWERS:
        kai.water_unlocked = kai.electric_unlocked = True
    start_x, start_y = KAI_START_IMAGE_POS
    kai.place_feet_at(background.to_canvas_x(start_x), background.to_canvas_y(start_y))
    kai.row = DIRECTION_ROWS[(0, 1)]  # 입구에서 안쪽(위)을 바라봄


def finish():
    game_world.objects.clear()
    game_world.hittables = []
    game_world.electric_targets = []
    game_world.plasma_targets = []


def handle_events():
    global show_bbs
    for event in game_framework.take_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            import title_mode  # 순환 import를 피해 여기서 불러옴
            game_framework.fade_to(title_mode)
            return
        elif event.type == SDL_KEYDOWN and event.key == SDLK_F1:
            show_bbs = not show_bbs
        else:
            kai.handle_event(event)


def escape_lab():
    global leaving
    leaving = True
    kai.stop()
    game_framework.fade_to(ending_mode)


def update_exit(frame_time):
    global door_notice_shown
    alloy_door.update(frame_time)
    if alloy_door.is_blown() and not door_notice_shown:
        door_notice_shown = True
        notices.show(*DOOR_BLOWN_NOTICES)
    if (alloy_door.is_blown() and alloy_door.blown_time >= EXIT_DELAY and not leaving
            and collide(kai.get_bb(), exit_bb)):
        escape_lab()


def update(frame_time):
    update_obstacles()
    # 서 있던 자리에 장애물이 생기면 끼어서 못 움직이므로 밀어냄
    offset = push_out_offset(kai.get_bb(), obstacle_bbs())
    if offset:
        kai.x += offset[0]
        kai.y += offset[1]
    kai.update(frame_time, obstacle_bbs())
    aegis.drone_count = len(drones)
    aegis.rat_count = len(rats)
    aegis.update(frame_time, kai)
    spawn_drones(aegis.take_summons())
    spawn_rats(aegis.take_rat_summons())
    for drone in drones:
        drone.update(frame_time, obstacle_bbs(), kai)
    for rat in rats:
        rat.update(frame_time, obstacle_bbs(), kai)
        rat.touch(kai)
    drones[:] = [drone for drone in drones if drone.alive]
    rats[:] = [rat for rat in rats if rat.alive]
    update_hittables()
    # 물이 고인 웅덩이는 전기 공격에 반응함
    game_world.electric_targets = [puddle for puddle in aegis.puddles if puddle.has_water()]
    game_world.update(frame_time)
    sweep_rats()
    check_events()
    update_exit(frame_time)
    notices.update(frame_time)
    hud.update(frame_time, kai)


def draw():
    background.draw()
    alloy_door.draw()
    draw_shield_dots()
    aegis.draw_floor()
    # 발이 위쪽에 있는 것부터 그려서 아래쪽(화면 앞쪽)이 위에 겹치게 함
    for actor in sorted([kai, aegis] + aegis.pods + rats, key=lambda a: a.foot_y(), reverse=True):
        actor.draw()
    for drone in sorted(drones, key=lambda a: a.foot_y(), reverse=True):
        drone.draw()  # 날아다니므로 바닥의 캐릭터들 위에 그림
    aegis.draw_attacks()
    game_world.draw()
    hud.draw(kai.active_elements())
    draw_boss_bar()
    notices.draw()
    if show_bbs:
        for bb in obstacle_bbs():
            draw_bb(bb)
        draw_bb(kai.get_bb())
        if alloy_door.is_blown():
            draw_bb(exit_bb)
        draw_bb(aegis.get_hit_bb())
        for pod in aegis.alive_pods():
            draw_bb(pod.get_hit_bb())
        for drone in drones:
            draw_bb(drone.get_hit_bb())
            drone.draw_chase_range()
