import math

from pico2d import *

import game_framework
import game_world
import isolation_mode
import rat as rat_module
from armored_rat import ArmoredRat
from background import Background, WALL, OBJECT
from circuit_puzzle import (DrainGroove, CircuitCurrent, BoothSwitch, ChargedPuddle, DiagramFlow, Overlay,
                            Electric, to_canvas_box)
from collision import collide, draw_bb, push_out_offset
from drone import Drone
from hud import ElementHud
from kai import Kai, DIRECTION_ROWS
from notice import NoticeQueue
from shutter import Shutter
from sliding_door import SlidingDoor

# 수용액 회로실(circuit_bg.png): 스테이지 3의 발전실에서 수용액 회로실 문으로 들어오면 나오는 단계
#   1. 스위치는 강화 유리 부스 안이라 전기를 직접 맞힐 수 없음
#   2. 바깥 배수 홈에 물을 쏘면 홈 전체가 6초 동안 물로 참
#   3. 물 찬 홈에 전기를 쏘면 전류가 유리 밑 전선으로 흘러 스위치가 켜지고 가운데 전력 문(셔터)이 열림
#   4. 위쪽 구역의 장갑 쥐 4마리가 깨어나, 추격 범위 안에 들어온 카이를 쫓아옴 (단일 원소 피해 절반)
#   5. 물로 적시고 물웅덩이(또는 젖은 쥐)에 전기를 쏘면 젖은 쥐끼리 전기가 옮겨 가며 감전 (이온 전도)
#   6. 문이 열리고 장갑 쥐와 경비 드론을 모두 쓰러뜨리면 클리어: 격리 실험실 문이 열림
CIRCUIT_IMAGE = 'sprite_sheet/sprite_sheet_bg/circuit_bg.png'
# 통과할 수 없는 벽과 물체: circuit_bg.png 기준 (left, top, right, bottom), 위에서부터의 픽셀 좌표
CIRCUIT_OBSTACLES = [
    # 외벽
    (0, 0, 1024, 135, WALL),     # 위 (NaCl 수용액 수조, 회로도, 격리 실험실 문 포함)
    (0, 705, 1024, 768, WALL),   # 아래 (오른쪽 아래 입구 포함)
    (0, 0, 64, 768, WALL),       # 왼쪽
    (960, 0, 1024, 768, WALL),   # 오른쪽
    # 가운데 '감전 주의' 칸막이 벽: 방을 위아래로 나눔. 가운데 셔터 자리(x 385~512)는 shutter.py가 맡음
    (64, 382, 385, 448, WALL),
    (512, 382, 960, 448, WALL),
    # 아래쪽 구역 (배수 홈은 물/전기에 반응하므로 아래 GROOVE_BOX에서 따로 만듦)
    (66, 475, 320, 695, WALL),     # 왼쪽 아래 강화 유리 부스: 공격도 막음 (안의 스위치를 직접 맞힐 수 없음)
    (645, 455, 765, 578, OBJECT),  # 증류수 탱크
    (500, 650, 555, 678, OBJECT),  # 아래쪽 가운데 받침대
]
SHUTTER_BOX = (385, 380, 512, 446)   # 가운데 전력 문(셔터) 판 (발전실과 같은 자리)
SHUTTER_LIGHT_BOX = (436, 356, 464, 378)
GROOVE_BOX = (318, 578, 448, 638)    # 배수 홈 (물/전기가 맞는 부분)
GROOVE_WATER_BOX = (322, 599, 446, 618)  # 홈 안쪽 물이 차는 부분
# 전류가 흘러가는 길: 홈 오른쪽 끝 -> 유리 밑 전선 -> 스위치 상자 -> 코일 위 전구
CURRENT_PATH = [(446, 608), (112, 608), (93, 608), (93, 552)]
SWITCH_BOX = (80, 606, 104, 624)     # 스위치의 빨간 등
BULB_BOX = (78, 533, 110, 565)       # 코일 위 전구
PUDDLE_BOX = (510, 272, 584, 308)    # 위쪽 구역 물웅덩이
PUDDLE_OVERLAY_BOX = (496, 262, 604, 316)
DIAGRAM_SQUARE_BOX = (485, 85, 500, 100)
DIAGRAM_PATH = [(498, 93), (580, 93), (580, 61), (602, 61)]
LEFT_LAMP_BOX = (716, 97, 736, 117)   # '회로' 등
RIGHT_LAMP_BOX = (736, 97, 756, 117)
BUTTON_BOX = (772, 88, 802, 117)      # 격리 실험실 문 옆 버튼
EXIT_DOOR_BOX = (824, 77, 904, 128)   # 오른쪽 위 격리 실험실 문
EXIT_DOOR_SEAM_X = 864
# 격리 실험실 문 바로 앞: 문이 다 열린 뒤 카이의 발이 여기에 닿으면(문 쪽 벽에 붙으면) 격리 실험실로 넘어감
# 위쪽 끝(135)이 위쪽 벽의 아래쪽 끝
ISOLATION_ENTRY_BOX = (830, 135, 898, 145)
LAMP_DELAYS = (0.3, 0.7)              # 스위치가 켜지고 '회로' 등이 하나씩 켜지기까지 (초)

# 장갑 쥐: 위쪽 구역에서 돌아다니다가 전력 문이 열리면 카이에게 몰려옴
ARMORED_RAT_POSITIONS = [(350, 190), (230, 255), (740, 240), (670, 340)]
# 경비 드론: 아래쪽 구역을 날아다니며 카이가 가까이 오면 레이저를 쏨 (그림자 가운데 기준)
DRONE_POSITIONS = [(590, 500), (420, 680)]
DRONE_BOUNDS = (70, 460, 954, 700)   # 날아다닐 수 있는 범위: 아래쪽 구역 (left, top, right, bottom)
# 문이 열린 뒤 쥐의 추적 판정 거리: 벽 건너편의 카이를 쫓을 때는 셔터 앞 지점을 목표로 삼으므로,
# 그 지점이 멀어도 추격이 끊기지 않게 크게 둠 (카이를 알아채는 거리는 chase_target에서 ArmoredRat.CHASE_RANGE로 판정)
RUSH_RANGE = 2000
RUSH_SPEED_RATE = 1.5                 # 몰려올 때는 평소 추적보다 빠르게
PARTITION_MID_Y = 415                 # 칸막이 벽 가운데 y: 이보다 위면 위쪽 구역
GAP_BELOW = (448, 470)                # 셔터 아래쪽 출구 바로 앞 (위 -> 아래로 갈 때 먼저 향하는 곳)
GAP_ABOVE = (448, 362)                # 셔터 위쪽 출구 바로 앞 (아래 -> 위로 갈 때)
# 이온 전도 감전: 물웅덩이나 감전된 쥐에서 이 거리 안의 젖은 쥐에게 전기가 옮겨 감
CHAIN_RANGE = 130
CHAIN_DAMAGE = 15                     # 장갑 쥐는 젖은 채 전기를 맞으면 2배
PUDDLE_SHOCK_DAMAGE = 10              # 전기가 흐르는 웅덩이에 서 있던 카이가 받는 피해
BOLT_TIME = 0.35                      # 감전 번개 줄기가 보이는 시간

KAI_START_IMAGE_POS = (864, 650)      # 시작 위치: 오른쪽 아래 입구 안쪽 (위에서부터의 픽셀 좌표)
# 안내: (문구, 보여 주는 시간, 나타나기 전 기다리는 시간). NoticeQueue로 차례로 하나씩 보여 줌
START_NOTICES = [('스위치가 유리 부스 안에 있어\n직접 맞힐 수 없다', 2.6, 0.6),
                 ('배수 홈에 물을 채운 뒤\n전기를 쏴서 스위치로 흘리자', 3.0, 0.2),
                 ('물웅덩이에 전기를 쏘면\n웅덩이 안의 적이 감전된다', 2.8, 0.2)]
RUSH_NOTICES = [('장갑 쥐가 몰려온다!\n물로 적신 뒤 전기로 감전!', 2.5, 0.0),
                ('적을 모두 처치하면\n격리 실험실 문이 열린다', 2.5, 0.2)]
CLEAR_NOTICES = [('회로 복구 완료!\n격리 실험실 문이 열렸다', 2.5, 0.3)]

show_bbs = False  # F1로 충돌 박스 표시 토글
carried_stats = None  # 이전 단계에서 넘겨받은 (HP, 에너지, 물/전기의 초능력을 얻었는지), 없으면 처음 값
# 디버깅용: 이전 단계 없이 수용액 회로실부터 시작하면(Element_Escape.py에서 바로 실행) 물/전기 공격을 가진 상태로 시작
DEBUG_START_WITH_POWERS = True


class Waypoint:
    """쥐가 칸막이 벽 건너편의 카이에게 갈 때 먼저 향하는 셔터 앞 지점 (쥐의 추적 대상으로 씀)"""

    def __init__(self, x, y):
        self.bb = (x - 4, y - 4, x + 4, y + 4)

    def get_bb(self):
        return self.bb


def carry_over(kai):
    """이전 단계의 카이 HP, 에너지, 물/전기의 초능력을 이 단계로 넘김 (fade_to 전에 호출)"""
    global carried_stats
    carried_stats = (kai.hp, kai.energy, kai.water_unlocked, kai.electric_unlocked)


def bb_center(bb):
    left, bottom, right, top = bb
    return (left + right) / 2, (bottom + top) / 2


def update_obstacles():
    # 셔터는 열리면 지나갈 수 있으므로 배경, 셔터, 배수 홈의 장애물을 매 프레임 합침
    obstacles = [shutter.get_obstacle(), groove.get_obstacle()]
    game_world.obstacles = background.get_obstacles() + [o for o in obstacles if o]


def obstacle_bbs():
    return [bb for bb, _, _ in game_world.obstacles]


def enter_isolation_lab():
    global leaving
    leaving = True
    kai.stop()
    isolation_mode.carry_over(kai)  # HP, 에너지, 물/전기의 초능력을 다음 단계로 넘김
    game_framework.fade_to(isolation_mode)


def init():
    global isolation_entry_bb, leaving
    global background, shutter, shutter_light, groove, current, switch, puddle, diagram, lamps, button, exit_door
    global rats, drones, kai, hud, notices, switch_time, rushing, cleared, bolts, shocked_before
    global partition_y, waypoint_below, waypoint_above
    width, height = get_canvas_width(), get_canvas_height()
    background = Background(width, height, CIRCUIT_IMAGE, None, CIRCUIT_OBSTACLES)
    shutter = Shutter(background, SHUTTER_BOX)
    shutter_light = Overlay(background, 'circuit_shutter_light_on.png', SHUTTER_LIGHT_BOX)
    groove = DrainGroove(background, GROOVE_BOX, GROOVE_WATER_BOX)
    current = CircuitCurrent(background, CURRENT_PATH)
    switch = BoothSwitch(background, SWITCH_BOX, BULB_BOX)
    puddle = ChargedPuddle(background, PUDDLE_BOX, PUDDLE_OVERLAY_BOX)
    diagram = DiagramFlow(background, DIAGRAM_SQUARE_BOX, DIAGRAM_PATH)
    lamps = [Overlay(background, 'circuit_lamp_left_on.png', LEFT_LAMP_BOX),
             Overlay(background, 'circuit_lamp_right_on.png', RIGHT_LAMP_BOX)]
    button = Overlay(background, 'circuit_button_on.png', BUTTON_BOX)
    exit_door = SlidingDoor(background, EXIT_DOOR_BOX, EXIT_DOOR_SEAM_X)
    isolation_entry_bb = to_canvas_box(background, ISOLATION_ENTRY_BOX)
    leaving = False  # 격리 실험실로 넘어가는 중 (페이드 아웃 동안 다시 부르지 않도록)
    partition_y = background.to_canvas_y(PARTITION_MID_Y)
    waypoint_below = Waypoint(background.to_canvas_x(GAP_BELOW[0]), background.to_canvas_y(GAP_BELOW[1]))
    waypoint_above = Waypoint(background.to_canvas_x(GAP_ABOVE[0]), background.to_canvas_y(GAP_ABOVE[1]))
    switch_time = None   # 스위치가 켜진 뒤 흐른 시간
    rushing = False      # 장갑 쥐가 몰려오는 중
    cleared = False
    bolts = []           # 감전 번개 줄기: [x1, y1, x2, y2, 남은 시간]
    shocked_before = set()
    drones = [Drone(background.to_canvas_x(x), background.to_canvas_y(y), to_canvas_box(background, DRONE_BOUNDS))
              for x, y in DRONE_POSITIONS]
    rats = []
    for x, y in ARMORED_RAT_POSITIONS:
        armored_rat = ArmoredRat(0, 0)
        armored_rat.place_feet_at(background.to_canvas_x(x), background.to_canvas_y(y))
        rats.append(armored_rat)
    update_obstacles()
    game_world.hittables = rats + drones
    game_world.electric_targets = [puddle]
    hud = ElementHud()
    kai = Kai(0, 0)
    if carried_stats:
        kai.hp, kai.energy, kai.water_unlocked, kai.electric_unlocked = carried_stats
    elif DEBUG_START_WITH_POWERS:
        kai.water_unlocked = kai.electric_unlocked = True
    start_x, start_y = KAI_START_IMAGE_POS
    kai.place_feet_at(background.to_canvas_x(start_x), background.to_canvas_y(start_y))
    kai.row = DIRECTION_ROWS[(0, 1)]  # 입구에서 안쪽(위)을 바라봄
    notices = NoticeQueue(*START_NOTICES)


def finish():
    game_world.objects.clear()
    game_world.hittables = []
    game_world.electric_targets = []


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


def is_upper(actor):
    return actor.foot_y() > partition_y


def chase_target(armored_rat):
    # 카이가 추격 범위(ArmoredRat.CHASE_RANGE) 안에 들어와야 쫓아옴. 범위 밖이면 돌아다니기만 함
    # 벽 건너편이면 전력 문이 열린 뒤에만 셔터 쪽으로 먼저 돌아서 쫓아옴
    if armored_rat.distance_to(kai) > ArmoredRat.CHASE_RANGE:
        return None
    if is_upper(armored_rat) == is_upper(kai):
        return kai
    if not rushing:
        return None
    return waypoint_below if is_upper(armored_rat) else waypoint_above


def shock_chain(sources):
    """이온 전도: sources(전기가 흐르기 시작한 점들)에서 CHAIN_RANGE 안의 젖은 쥐에게 전기가 옮겨 가고,
    감전된 쥐에서 다시 옆의 젖은 쥐로 계속 번짐"""
    frontier = list(sources)
    while frontier:
        sx, sy = frontier.pop()
        for armored_rat in rats:
            if armored_rat.is_dead() or not armored_rat.is_wet():
                continue
            rx, ry = bb_center(armored_rat.get_bb())
            distance = math.hypot(rx - sx, ry - sy)
            if distance > CHAIN_RANGE:
                continue
            dir_x, dir_y = ((rx - sx) / distance, (ry - sy) / distance) if distance else (0, -1)
            armored_rat.on_electric_hit(dir_x, dir_y, CHAIN_DAMAGE)  # 젖어 있으므로 감전 (젖음이 풀려 다시 옮지 않음)
            bolts.append([sx, sy + 10, rx, ry + 10, BOLT_TIME])
            frontier.append((rx, ry))


def update_puzzle(frame_time):
    global switch_time, rushing, cleared
    groove.update(frame_time)
    if groove.take_charge():
        current.start()  # 물 찬 홈에 전기: 전류가 스위치 쪽으로 흘러감
    current.update(frame_time)
    if current.arrived() and not switch.on:
        switch.turn_on()
        diagram.turn_on()
        shutter.open()
        switch_time = 0.0
    switch.update(frame_time)
    diagram.update(frame_time)
    if switch_time is not None:
        switch_time += frame_time
        for lamp, delay in zip(lamps, LAMP_DELAYS):
            if switch_time >= delay:
                lamp.turn_on()
    shutter.update(frame_time)
    if shutter.is_open() and not rushing:
        rushing = True
        shutter_light.turn_on()
        for armored_rat in rats:
            armored_rat.CHASE_RANGE = RUSH_RANGE
            armored_rat.CHASE_SPEED = ArmoredRat.CHASE_SPEED * RUSH_SPEED_RATE
        notices.interrupt(*RUSH_NOTICES)
    # 문이 열리고 장갑 쥐와 경비 드론을 모두 쓰러뜨리면 클리어
    if switch.on and not cleared and all(enemy.is_dead() for enemy in rats + drones):
        cleared = True
        button.turn_on()
        exit_door.open()
        notices.interrupt(*CLEAR_NOTICES)
    exit_door.update(frame_time)


def update(frame_time):
    global shocked_before
    update_puzzle(frame_time)
    update_obstacles()
    # 서 있던 자리에 장애물이 생기면 끼어서 못 움직이므로 밀어냄
    for actor in [kai] + rats:
        offset = push_out_offset(actor.get_bb(), obstacle_bbs())
        if offset:
            actor.x += offset[0]
            actor.y += offset[1]
    kai.update(frame_time, obstacle_bbs())
    for armored_rat in rats:
        armored_rat.update(frame_time, obstacle_bbs(), chase_target(armored_rat))
        armored_rat.touch(kai)
        # 물웅덩이에 들어간 쥐는 젖음
        if not armored_rat.is_dead() and puddle.contains(armored_rat.get_bb()):
            armored_rat.wet_time = max(armored_rat.wet_time, rat_module.WET_TIME)
    for drone in drones:
        drone.update(frame_time, obstacle_bbs(), kai)
    game_world.update(frame_time)
    # 웅덩이에 전기가 흐르면: 웅덩이에서 감전이 시작되고, 그 안에 서 있던 카이도 감전됨
    puddle.update(frame_time)
    if puddle.take_charge():
        shock_chain([puddle.center()])
        if puddle.contains(kai.get_bb()):
            kai.on_hit(0, -1, PUDDLE_SHOCK_DAMAGE)
    # 젖은 쥐가 전기 공격을 직접 맞아 감전되면, 그 쥐에서 옆의 젖은 쥐로 번짐
    newly = [r for r in rats if r.is_shocked() and r not in shocked_before]
    if newly:
        shock_chain([bb_center(r.get_bb()) for r in newly])
    shocked_before = {r for r in rats if r.is_shocked()}
    for bolt in bolts:
        bolt[4] -= frame_time
    bolts[:] = [bolt for bolt in bolts if bolt[4] > 0]
    rats[:] = [armored_rat for armored_rat in rats if armored_rat.alive]
    drones[:] = [drone for drone in drones if drone.alive]
    game_world.hittables = [enemy for enemy in rats + drones if not enemy.is_dead()]
    notices.update(frame_time)
    hud.update(frame_time, kai)
    if exit_door.is_open() and not leaving and collide(kai.get_bb(), isolation_entry_bb):
        enter_isolation_lab()


def draw():
    background.draw()
    # 배경 그림의 일부를 바꾸는 장치들 (배경 바로 위에 그림)
    exit_door.draw()
    shutter.draw()
    shutter_light.draw()
    diagram.draw()
    for lamp in lamps:
        lamp.draw()
    button.draw()
    groove.draw()
    current.draw()
    switch.draw()
    puddle.draw()
    for actor in sorted([kai] + rats, key=lambda a: a.foot_y(), reverse=True):
        actor.draw()
    for drone in sorted(drones, key=lambda a: a.foot_y(), reverse=True):
        drone.draw()  # 날아다니므로 바닥의 캐릭터들 위에 그림
    for x1, y1, x2, y2, _ in bolts:
        Electric.bolt(x1, y1, x2, y2)
    game_world.draw()
    hud.draw(kai.active_elements())
    notices.draw()
    if show_bbs:
        for bb in obstacle_bbs():
            draw_bb(bb)
        draw_bb(kai.get_bb())
        if exit_door.is_open():
            draw_bb(isolation_entry_bb)
        draw_bb(puddle.get_hit_bb())
        x, y = puddle.center()
        draw_circle(int(x), int(y), CHAIN_RANGE, 80, 200, 255)
        for armored_rat in rats:
            draw_bb(armored_rat.get_bb())
            draw_bb(armored_rat.get_hit_bb())
            # 카이를 알아채는 추격 범위 (쫓는 중이면 빨강)
            x, y = bb_center(armored_rat.get_bb())
            color = (255, 0, 0) if armored_rat.chasing else (255, 220, 0)
            draw_circle(int(x), int(y), ArmoredRat.CHASE_RANGE, *color)
        for drone in drones:
            draw_bb(drone.get_bb())
            draw_bb(drone.get_hit_bb())
            drone.draw_chase_range()
