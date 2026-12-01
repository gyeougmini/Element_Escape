from pico2d import *

import circuit_mode
import game_framework
import game_world
from armored_rat import ArmoredRat
from background import Background, WALL, OBJECT
from collision import collide, draw_bb, push_out_offset
from drone import Drone
from flame_turret import FlameTurret
from generator import Generator
from hud import ElementHud
from kai import Kai, DIRECTION_ROWS
from notice import NoticeQueue
from power_switch import PowerSwitch, PowerOverlay
from shutter import Shutter
from sliding_door import SlidingDoor

# 발전실(powerroom_bg.png): 스테이지 2의 킹랫 방에서 발전실 문으로 들어오면 나오는 단계
POWERROOM_IMAGE = 'sprite_sheet/sprite_sheet_bg/powerroom_bg.png'
# 통과할 수 없는 벽과 물체: powerroom_bg.png 기준 (left, top, right, bottom), 위에서부터의 픽셀 좌표
POWERROOM_OBSTACLES = [
    # 외벽
    (0, 0, 1024, 135, WALL),     # 위 (수용액 회로실 문 포함)
    (0, 705, 1024, 768, WALL),   # 아래 (오른쪽 아래 입구 포함)
    (0, 0, 64, 768, WALL),       # 왼쪽
    (960, 0, 1024, 768, WALL),   # 오른쪽
    # 가운데 '고압 구역' 칸막이 벽: 방을 위아래로 나눔. 가운데 셔터 자리(x 385~512)는 shutter.py가 맡음
    (64, 382, 385, 448, WALL),
    (512, 382, 960, 448, WALL),
    # 위쪽 구역 (테슬라 코일 두 개는 전기 스위치라서 아래 SWITCH_*에서 따로 만듦)
    (325, 135, 570, 188, OBJECT),  # 가운데 발전기
    (195, 205, 318, 318, OBJECT),  # 왼쪽 축전기
    (708, 205, 828, 318, OBJECT),  # 오른쪽 축전기
    # 아래쪽 구역
    (130, 470, 252, 578, OBJECT),  # 왼쪽 변압기
    (643, 470, 765, 578, OBJECT),  # 오른쪽 변압기
    (498, 646, 556, 670, OBJECT),  # 아래쪽 가운데 받침대
]
# 전기 스위치: 전기 공격에 맞으면 켜짐. (장치 바닥 면적 (left, top, right, bottom), 스파크가 튈 자리 (x, y))
# 왼쪽 아래 배전함을 켜면 가운데 셔터가 열리고, 위쪽 테슬라 코일 두 개를 모두 켜면 수용액 회로실 문이 열림
SWITCH_JUNCTION = ((84, 622, 146, 692), (129, 636))     # 왼쪽 아래 배전함과 번개 표지판
SWITCH_LEFT_COIL = ((130, 135, 190, 190), (157, 95))    # 위쪽 왼쪽 테슬라 코일 (스파크는 꼭대기 구슬)
SWITCH_RIGHT_COIL = ((645, 135, 702, 190), (670, 95))   # 위쪽 오른쪽 테슬라 코일
SHUTTER_BOX = (385, 380, 512, 446)        # 가운데 셔터 판 (위쪽 끝이 덮개 아래쪽 끝)
EXIT_DOOR_BOX = (824, 77, 904, 128)       # 오른쪽 위 수용액 회로실 문 (킹랫 방의 발전실 문과 자리와 그림이 같음)
EXIT_DOOR_SEAM_X = 864
# 수용액 회로실 문 바로 앞: 문이 다 열린 뒤 카이의 발이 여기에 닿으면(문 쪽 벽에 붙으면) 수용액 회로실로 넘어감
# powerroom_bg.png 기준 (left, top, right, bottom), 위쪽 끝(135)이 위쪽 벽의 아래쪽 끝
CIRCUIT_ENTRY_BOX = (830, 135, 898, 145)
# 전기가 들어오면 배경 위에 덮어 그리는 그림: (그림, 덮을 자리 (left, top, right, bottom))
# 배경에서 그 부분만 잘라 전선은 노랗게, 빨간 등은 녹색으로 바꾼 것
OVERLAY_DIR = 'sprite_sheet/sprit_sheet_object/'
CABLE_OVERLAY = (OVERLAY_DIR + 'powerroom_cable_on.png', (84, 449, 426, 652))                   # 배전함 -> 셔터 전선
SHUTTER_LIGHT_OVERLAY = (OVERLAY_DIR + 'powerroom_shutter_light_on.png', (436, 356, 464, 378))  # 셔터 위 등
LEFT_COIL_LIGHT_OVERLAY = (OVERLAY_DIR + 'powerroom_left_coil_light_on.png', (148, 4, 172, 24))     # 왼쪽 코일 위 등
RIGHT_COIL_LIGHT_OVERLAY = (OVERLAY_DIR + 'powerroom_right_coil_light_on.png', (658, 4, 684, 24))  # 오른쪽 코일 위 등
LEFT_POWER_LAMP_OVERLAY = (OVERLAY_DIR + 'powerroom_power_lamp_left_on.png', (720, 99, 736, 115))   # '전력' 왼쪽 등
RIGHT_POWER_LAMP_OVERLAY = (OVERLAY_DIR + 'powerroom_power_lamp_right_on.png', (736, 99, 756, 115))  # '전력' 오른쪽 등
POWER_BUTTON_OVERLAY = (OVERLAY_DIR + 'powerroom_power_button_on.png', (774, 90, 800, 115))         # 문 옆 빨간 버튼
KAI_START_IMAGE_POS = (864, 650)  # 시작 위치: 오른쪽 아래 입구 안쪽 (위에서부터의 픽셀 좌표)
# 공략 안내: (문구, 보여 주는 시간, 나타나기 전 기다리는 시간). NoticeQueue로 차례로 하나씩 보여 줌
START_HINTS = [('왼쪽 아래 배전함에 전기(R)를\n쏴서 가운데 셔터를 열자', 3.0, 0.6),
               ('화염 포탑은 불에 면역이다\n물을 쏘면 잠시 꺼진다', 3.0, 0.3)]
SHUTTER_HINTS = [('셔터가 열렸다!\n위쪽 코일 2개에 전기를 쏘자', 3.0, 0.2)]
COIL_HINT = ('테슬라 코일 가동 ({}/2)', 1.8, 0.0)
DOOR_OPEN_HINTS = [('전력 복구!\n수용액 회로실 문이 열렸다', 2.5, 0.2)]
# 적: powerroom_bg.png 기준 발(받침대) 아래쪽 가운데 (x, y)
TURRET_POSITIONS = [(420, 560), (560, 330)]       # 화염 포탑: 아래쪽 구역 가운데, 위쪽 구역 셔터 출구 오른쪽
DRONE_POSITIONS = [(640, 610), (300, 260)]        # 경비 드론: 아래쪽 구역, 위쪽 구역
DRONE_BOUNDS = (70, 140, 954, 700)                # 드론이 날아다닐 수 있는 범위 (그림자 가운데 기준, (left, top, right, bottom))
ARMORED_RAT_POSITIONS = [(880, 300)]              # 장갑 쥐: 위쪽 구역 오른쪽

show_bbs = False  # F1로 충돌 박스 표시 토글
carried_stats = None  # 이전 단계에서 넘겨받은 (HP, 에너지, 물/전기의 초능력을 얻었는지), 없으면 처음 값
# 디버깅용: 이전 단계 없이 발전실부터 시작하면(Element_Escape.py에서 바로 실행) 물/전기 공격을 가진 상태로 시작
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
    # 셔터는 열리면 지나갈 수 있으므로 배경, 셔터, 스위치, 포탑 받침대의 장애물을 매 프레임 합침
    obstacles = ([shutter.get_obstacle()] + [switch.get_obstacle() for switch in switches]
                 + [turret.get_obstacle() for turret in turrets])
    game_world.obstacles = background.get_obstacles() + [o for o in obstacles if o]


def obstacle_bbs():
    return [bb for bb, _, _ in game_world.obstacles]


def enter_circuit_room():
    global leaving
    leaving = True
    kai.stop()
    circuit_mode.carry_over(kai)  # HP, 에너지, 물/전기의 초능력을 다음 단계로 넘김
    game_framework.fade_to(circuit_mode)


def update_hints(frame_time):
    # 셔터가 열리거나, 테슬라 코일을 하나 켤 때마다, 문이 열리면 다음에 할 일을 안내함
    global shutter_hinted, coil_count, door_hinted
    if shutter.is_open() and not shutter_hinted:
        shutter_hinted = True
        notices.show(*SHUTTER_HINTS)
    count = sum(1 for coil in (left_coil, right_coil) if coil.is_on())
    if count > coil_count:
        coil_count = count
        text, hold, delay = COIL_HINT
        if count < 2:
            notices.interrupt((text.format(count), hold, delay))
    if exit_door.is_open() and not door_hinted:
        door_hinted = True
        notices.interrupt(*DOOR_OPEN_HINTS)
    notices.update(frame_time)


def init():
    global background, kai, hud, junction, left_coil, right_coil, switches, shutter, exit_door
    global circuit_entry_bb, leaving
    global cable, shutter_light, left_coil_light, right_coil_light, left_power_lamp, right_power_lamp, power_button
    global overlays, generator, turrets, drones, rats
    global notices, shutter_hinted, door_hinted, coil_count
    notices = NoticeQueue(*START_HINTS)
    shutter_hinted = False
    door_hinted = False
    coil_count = 0
    width, height = get_canvas_width(), get_canvas_height()
    background = Background(width, height, POWERROOM_IMAGE, None, POWERROOM_OBSTACLES)
    turrets = [FlameTurret(background.to_canvas_x(x), background.to_canvas_y(y)) for x, y in TURRET_POSITIONS]
    drones = [Drone(background.to_canvas_x(x), background.to_canvas_y(y), to_canvas_box(DRONE_BOUNDS))
              for x, y in DRONE_POSITIONS]
    rats = []
    for x, y in ARMORED_RAT_POSITIONS:
        armored_rat = ArmoredRat(0, 0)
        armored_rat.place_feet_at(background.to_canvas_x(x), background.to_canvas_y(y))
        rats.append(armored_rat)
    junction = PowerSwitch(background, *SWITCH_JUNCTION)
    left_coil = PowerSwitch(background, *SWITCH_LEFT_COIL)
    right_coil = PowerSwitch(background, *SWITCH_RIGHT_COIL)
    switches = [junction, left_coil, right_coil]
    shutter = Shutter(background, SHUTTER_BOX)
    exit_door = SlidingDoor(background, EXIT_DOOR_BOX, EXIT_DOOR_SEAM_X)
    circuit_entry_bb = to_canvas_box(CIRCUIT_ENTRY_BOX)
    leaving = False  # 수용액 회로실로 넘어가는 중 (페이드 아웃 동안 다시 부르지 않도록)
    cable = PowerOverlay(background, *CABLE_OVERLAY)
    shutter_light = PowerOverlay(background, *SHUTTER_LIGHT_OVERLAY)
    left_coil_light = PowerOverlay(background, *LEFT_COIL_LIGHT_OVERLAY)
    right_coil_light = PowerOverlay(background, *RIGHT_COIL_LIGHT_OVERLAY)
    left_power_lamp = PowerOverlay(background, *LEFT_POWER_LAMP_OVERLAY)
    right_power_lamp = PowerOverlay(background, *RIGHT_POWER_LAMP_OVERLAY)
    power_button = PowerOverlay(background, *POWER_BUTTON_OVERLAY)
    overlays = [cable, shutter_light, left_coil_light, right_coil_light,
                left_power_lamp, right_power_lamp, power_button]
    generator = Generator(background)  # 가운데 발전기: 테슬라 코일이 모두 켜지면 전기가 흐름
    update_obstacles()
    game_world.hittables = rats + drones + turrets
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


def update(frame_time):
    for switch in switches:
        switch.update(frame_time)
    # 배전함을 켜면 셔터까지 이어진 전선에 전기가 들어와(노랗게) 셔터가 열리고, 다 열리면 셔터 위 등이 녹색이 됨
    if junction.is_on():
        cable.turn_on()
        shutter.open()
    if shutter.is_open():
        shutter_light.turn_on()
    # 테슬라 코일을 켤 때마다 그 위 등과 '전력' 등이 하나씩 녹색이 되고(왼쪽 코일 -> 왼쪽 등, 오른쪽 코일 -> 오른쪽 등),
    # 둘 다 켜지면 가운데 발전기에 전기가 흐르고, 문 옆 버튼도 녹색이 되며 수용액 회로실 문이 열림
    if left_coil.is_on():
        left_coil_light.turn_on()
        left_power_lamp.turn_on()
    if right_coil.is_on():
        right_coil_light.turn_on()
        right_power_lamp.turn_on()
    if left_coil.is_on() and right_coil.is_on():
        power_button.turn_on()
        generator.turn_on()
        exit_door.open()
    generator.update(frame_time)
    shutter.update(frame_time)
    exit_door.update(frame_time)
    if exit_door.is_open() and not leaving and collide(kai.get_bb(), circuit_entry_bb):
        enter_circuit_room()
    update_obstacles()
    # 서 있던 자리에 장애물이 생기면 끼어서 못 움직이므로 밀어냄
    for actor in [kai] + rats:
        offset = push_out_offset(actor.get_bb(), obstacle_bbs())
        if offset:
            actor.x += offset[0]
            actor.y += offset[1]
    kai.update(frame_time, obstacle_bbs())
    for armored_rat in rats:
        armored_rat.update(frame_time, obstacle_bbs(), kai)
        armored_rat.touch(kai)
    for drone in drones:
        drone.update(frame_time, obstacle_bbs(), kai)
    for turret in turrets:
        turret.update(frame_time, kai)
    # 쓰러지는 연출이 끝난 쥐와 드론은 지움 (부서진 포탑은 그 자리에 남음). 쓰러진 적에게는 공격이 지나감
    rats[:] = [armored_rat for armored_rat in rats if armored_rat.alive]
    drones[:] = [drone for drone in drones if drone.alive]
    game_world.hittables = [enemy for enemy in rats + drones + turrets if not enemy.is_dead()]
    game_world.update(frame_time)
    update_hints(frame_time)
    hud.update(frame_time, kai)


def draw():
    background.draw()
    exit_door.draw()  # 열리는 수용액 회로실 문과
    shutter.draw()    # 말려 올라가는 셔터 (둘 다 배경 그림의 일부라서 배경 바로 위에 그림)
    for switch in switches:
        switch.draw()  # 켜진 스위치의 스파크
    for overlay in overlays:
        overlay.draw()  # 전기가 들어온 전선과 녹색으로 바뀐 등
    generator.draw()    # 전기가 흐르는 발전기
    # 바닥에 있는 것은 발이 위쪽에 있는 것부터 그려서 아래쪽(화면 앞쪽)이 위에 겹치게 하고, 날아다니는 드론은 그 위에 그림
    for actor in sorted([kai] + rats + turrets, key=lambda a: a.foot_y(), reverse=True):
        actor.draw()
    for drone in sorted(drones, key=lambda a: a.foot_y(), reverse=True):
        drone.draw()
    game_world.draw()
    hud.draw(kai.active_elements())
    notices.draw()
    if show_bbs:
        for bb in obstacle_bbs():
            draw_bb(bb)
        draw_bb(kai.get_bb())
        if exit_door.is_open():
            draw_bb(circuit_entry_bb)
        for enemy in rats + drones + turrets:
            draw_bb(enemy.get_bb())
            draw_bb(enemy.get_hit_bb())
        for armored_rat in rats:
            armored_rat.draw_chase_range()
        for drone in drones:
            drone.draw_chase_range()
        for turret in turrets:
            turret.draw_range()
