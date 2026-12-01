from pico2d import *

import game_framework
import core_mode
import game_world
from armored_rat import ArmoredRat
from background import Background, WALL, OBJECT
from barricade import Barricade
from circuit_puzzle import Electric, Overlay
from collision import collide, draw_bb, push_out_offset
from drone import Drone
from flame_turret import FlameTurret
from hud import ElementHud
from kai import Kai, DIRECTION_ROWS
from notice import NoticeQueue
from plasma import RADIUS as PLASMA_RADIUS
from sliding_door import SlidingDoor

# 격리 실험실(isolation_bg.png): 스테이지 3의 수용액 회로실에서 격리 실험실 문으로 들어오면 나오는 단계
#   1. 위로 가는 길은 '임시 차단' 자리의 나무 상자 바리케이드 6개뿐 (불연 처리라 불에 타지 않음)
#   2. 아래쪽 구역의 장갑 쥐 3마리를 바리케이드 앞으로 유인하고, 가운데 쥐에 불 -> 불타는 상태
#   3. 불타는 쥐에 전기 -> 플라즈마 과부하(반경 192px): 상자 6개와 주변 쥐가 한 번에 날아감
#   4. 뚫린 자리로 위쪽 구역에 들어가 화염 포탑 2개, 경비 드론 2마리를 처치 (가운데 실험대는 엄폐물)
#   5. 적 7마리를 쓰러뜨릴 때마다 '격리 해제' 표시등이 하나씩 녹색으로 켜지고, 모두 처치하면 중앙 코어 문이 열림
ISOLATION_IMAGE = 'sprite_sheet/sprite_sheet_bg/isolation_bg.png'
# 통과할 수 없는 벽과 물체: isolation_bg.png 기준 (left, top, right, bottom), 위에서부터의 픽셀 좌표
ISOLATION_OBSTACLES = [
    # 외벽
    (0, 0, 1024, 130, WALL),     # 위 (표본 보관, 격리 LV.4 표지, 격리 해제 패널, 중앙 코어 문 포함)
    (0, 705, 1024, 768, WALL),   # 아래 (오른쪽 아래 입구 포함)
    (0, 0, 64, 768, WALL),       # 왼쪽
    (960, 0, 1024, 768, WALL),   # 오른쪽
    # 가운데 칸막이 벽: 방을 위아래로 나눔 ('출입 통제' / '격리 구역')
    (64, 382, 248, 448, WALL),
    (648, 382, 960, 448, WALL),
    # 가운데 '임시 차단' 틀의 양쪽 기둥 (틀 안은 나무 상자 바리케이드가 막음, 위쪽 가로대는 머리 위라 지나갈 수 있음)
    (246, 356, 258, 460, WALL),
    (638, 356, 650, 460, WALL),
    # 위쪽 구역
    (68, 130, 200, 262, OBJECT),   # 왼쪽 위 표본 수조 (M-03)
    (388, 235, 636, 315, OBJECT),  # 가운데 실험대
    # 아래쪽 구역
    (64, 485, 185, 575, OBJECT),   # 왼쪽 아래 생물 위험 드럼통
    (706, 487, 845, 577, OBJECT),  # 오른쪽 철창 상자
]
# 나무 상자 바리케이드 6개: '임시 차단' 틀 안 (몸체 가운데 x, 몸체 아래쪽 끝 y)
BARRICADE_POSITIONS = [(288 + 64 * i, 446) for i in range(6)]
# 아래쪽 구역: 장갑 쥐 3마리 (발 가운데)
ARMORED_RAT_POSITIONS = [(668, 520), (240, 640), (540, 640)]
# 위쪽 구역: 화염 포탑 2개 (바닥의 둥근 받침 자리, 받침대 아래쪽 가운데), 경비 드론 2마리 (그림자 가운데)
TURRET_POSITIONS = [(225, 244), (800, 244)]
DRONE_POSITIONS = [(375, 160), (683, 335)]
DRONE_BOUNDS = (70, 135, 954, 375)   # 날아다닐 수 있는 범위: 위쪽 구역 (left, top, right, bottom)
TOTAL_ENEMIES = len(ARMORED_RAT_POSITIONS) + len(TURRET_POSITIONS) + len(DRONE_POSITIONS)  # 7마리
RELEASE_LIGHT_BOXES = [(656 + 14 * i, 102, 666 + 14 * i, 112) for i in range(7)]  # '격리 해제' 표시등 7개
BARRIER_LIGHT_BOX = (282, 364, 288, 370)   # '임시 차단' 틀 왼쪽 위 표시등
BUTTON_BOX = (776, 92, 798, 114)           # 중앙 코어 문 옆 빨간 버튼
CORE_EYES_BOX = (856, 82, 872, 88)         # 중앙 코어 문 위 표시등
CORE_DOOR_BOX = (824, 77, 904, 128)        # 오른쪽 위 중앙 코어 문
CORE_DOOR_SEAM_X = 864
# 중앙 코어 문 바로 앞: 문이 다 열린 뒤 카이의 발이 여기에 닿으면(문 쪽 벽에 붙으면) 중앙 코어실로 넘어감
# 위쪽 끝(130)이 위쪽 벽의 아래쪽 끝
CORE_ENTRY_BOX = (830, 130, 898, 140)
LIGHT_FADE_TIME = 0.3                      # 표시등이 켜지며 밝아지는 시간
LIGHT_SPARK_TIME = 0.25
CLEAR_DELAY = 0.6                          # 마지막 표시등이 켜지고 버튼과 문 위 표시등이 켜지기까지
DOOR_DELAY = 0.5                           # 문 위 표시등이 켜지고 문이 열리기까지
PARTITION_MID_Y = 415                # 칸막이 벽 가운데 y: 이보다 위면 위쪽 구역
KAI_START_IMAGE_POS = (864, 660)  # 시작 위치: 오른쪽 아래 입구 안쪽 발판 (위에서부터의 픽셀 좌표)
# 안내: (문구, 보여 주는 시간, 나타나기 전 기다리는 시간). NoticeQueue로 차례로 하나씩 보여 줌
START_NOTICES = [('바리케이드가 길을 막고 있다\n불에 타지 않는 상자다', 2.6, 0.6),
                 ('장갑 쥐를 상자 앞으로 유인해\n불을 붙인 뒤 전기를 맞히자', 3.2, 0.2),
                 ('불타는 적에 전기를 맞히면\n플라즈마 과부하로 폭발한다', 3.0, 0.2)]
BREAK_NOTICES = [('플라즈마 과부하!\n바리케이드가 날아갔다', 2.2, 0.8),
                 ('위쪽 구역의 포탑과 드론을\n모두 처치하자', 2.5, 0.2),
                 ('적을 쓰러뜨릴 때마다\n격리 해제 등이 하나씩 켜진다', 2.8, 0.2)]
CLEAR_NOTICES = [('격리 해제 완료!\n중앙 코어 문이 열렸다', 2.5, 0.3)]

show_bbs = False  # F1로 충돌 박스 표시 토글
carried_stats = None  # 이전 단계에서 넘겨받은 (HP, 에너지, 물/전기의 초능력을 얻었는지), 없으면 처음 값
# 디버깅용: 이전 단계 없이 격리 실험실부터 시작하면(Element_Escape.py에서 바로 실행) 물/전기 공격을 가진 상태로 시작
DEBUG_START_WITH_POWERS = True


def carry_over(kai):
    """이전 단계의 카이 HP, 에너지, 물/전기의 초능력을 이 단계로 넘김 (fade_to 전에 호출)"""
    global carried_stats
    carried_stats = (kai.hp, kai.energy, kai.water_unlocked, kai.electric_unlocked)


class FarAway:
    """바리케이드가 막혀 있는 동안 위쪽 구역의 드론에게 주는 추적 대상: 아주 멀리 있어서 알아채지 못함"""

    def get_bb(self):
        return (-10000, -10000, -9990, -9990)


def to_canvas_box(box):
    left, top, right, bottom = box
    return (background.to_canvas_x(left), background.to_canvas_y(bottom),
            background.to_canvas_x(right), background.to_canvas_y(top))


class ReleaseLight:
    """켜질 때 서서히 밝아지며 스파크가 튀는 표시등"""

    def __init__(self, box, image_name):
        self.overlay = Overlay(background, image_name, box)
        left, bottom, right, top = self.overlay.bb
        self.pos = ((left + right) / 2, (bottom + top) / 2)
        self.time = None

    def turn_on(self):
        if self.time is None:
            self.time = 0.0
            self.overlay.turn_on()

    def is_on(self):
        return self.time is not None

    def update(self, frame_time):
        if self.is_on():
            self.time += frame_time
            self.overlay.alpha = min(1.0, self.time / LIGHT_FADE_TIME)

    def draw(self):
        self.overlay.draw()
        if self.is_on() and self.time < LIGHT_SPARK_TIME:
            Electric.spark(*self.pos, 0.35)


def update_obstacles():
    # 바리케이드는 부서지면 지나갈 수 있으므로 배경, 상자, 포탑 받침대의 장애물을 매 프레임 합침
    game_world.obstacles = (background.get_obstacles() + barricade.get_obstacles()
                            + [turret.get_obstacle() for turret in turrets])


def obstacle_bbs():
    return [bb for bb, _, _ in game_world.obstacles]


def enter_core_room():
    global leaving
    leaving = True
    kai.stop()
    core_mode.carry_over(kai)  # HP, 에너지, 물/전기의 초능력을 다음 단계로 넘김
    game_framework.fade_to(core_mode)


def init():
    global core_entry_bb, leaving
    global background, kai, hud, barricade, rats, turrets, drones, partition_y, far_away
    global release_lights, barrier_light, button, core_eyes, core_door, notices, broken, clear_time, cleared
    width, height = get_canvas_width(), get_canvas_height()
    background = Background(width, height, ISOLATION_IMAGE, None, ISOLATION_OBSTACLES)
    barricade = Barricade(background, BARRICADE_POSITIONS)
    rats = []
    for x, y in ARMORED_RAT_POSITIONS:
        armored_rat = ArmoredRat(0, 0)
        armored_rat.place_feet_at(background.to_canvas_x(x), background.to_canvas_y(y))
        rats.append(armored_rat)
    turrets = [FlameTurret(background.to_canvas_x(x), background.to_canvas_y(y)) for x, y in TURRET_POSITIONS]
    drones = [Drone(background.to_canvas_x(x), background.to_canvas_y(y), to_canvas_box(DRONE_BOUNDS))
              for x, y in DRONE_POSITIONS]
    partition_y = background.to_canvas_y(PARTITION_MID_Y)
    far_away = FarAway()
    release_lights = [ReleaseLight(box, 'isolation_release_light_on.png') for box in RELEASE_LIGHT_BOXES]
    barrier_light = ReleaseLight(BARRIER_LIGHT_BOX, 'isolation_barrier_light_on.png')
    button = ReleaseLight(BUTTON_BOX, 'isolation_button_on.png')
    core_eyes = ReleaseLight(CORE_EYES_BOX, 'isolation_core_eyes_on.png')
    core_door = SlidingDoor(background, CORE_DOOR_BOX, CORE_DOOR_SEAM_X)
    core_entry_bb = to_canvas_box(CORE_ENTRY_BOX)
    leaving = False  # 중앙 코어실로 넘어가는 중 (페이드 아웃 동안 다시 부르지 않도록)
    broken = False       # 바리케이드가 날아갔는지
    clear_time = None    # 적을 모두 쓰러뜨린 뒤 흐른 시간
    cleared = False
    update_obstacles()
    game_world.hittables = rats + turrets + drones
    game_world.electric_targets = []
    game_world.plasma_targets = [barricade]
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


def is_upper(actor):
    return actor.foot_y() > partition_y


def chase_target(enemy):
    # 바리케이드가 막혀 있는 동안은 벽 건너편의 카이를 쫓지 않음
    if barricade.is_broken() or is_upper(enemy) == is_upper(kai):
        return kai
    return None


def enemies():
    return rats + turrets + drones


def update_puzzle(frame_time):
    global broken, clear_time, cleared
    barricade.update(frame_time)
    if barricade.is_blasted() and not broken:
        broken = True
        barrier_light.turn_on()
        notices.interrupt(*BREAK_NOTICES)
    # 쓰러뜨린 적의 수만큼 '격리 해제' 표시등이 켜짐 (쥐와 드론은 사라지므로 처음 수에서 뺌)
    defeated = TOTAL_ENEMIES - sum(1 for enemy in enemies() if not enemy.is_dead())
    for light in release_lights[:defeated]:
        light.turn_on()
    if defeated >= TOTAL_ENEMIES and clear_time is None:
        clear_time = 0.0
    if clear_time is not None:
        clear_time += frame_time
        if clear_time >= CLEAR_DELAY:
            button.turn_on()
            core_eyes.turn_on()
        if clear_time >= CLEAR_DELAY + DOOR_DELAY and not cleared:
            cleared = True
            core_door.open()
            notices.interrupt(*CLEAR_NOTICES)
    for light in release_lights + [barrier_light, button, core_eyes]:
        light.update(frame_time)
    core_door.update(frame_time)


def update(frame_time):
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
    for turret in turrets:
        turret.update(frame_time, kai)  # 벽과 상자에 가리면 쏘지 않음
    for drone in drones:
        drone.update(frame_time, obstacle_bbs(), chase_target(drone) or far_away)
    game_world.update(frame_time)
    rats[:] = [armored_rat for armored_rat in rats if armored_rat.alive]
    drones[:] = [drone for drone in drones if drone.alive]
    game_world.hittables = [enemy for enemy in enemies() if not enemy.is_dead()]
    notices.update(frame_time)
    hud.update(frame_time, kai)
    if core_door.is_open() and not leaving and collide(kai.get_bb(), core_entry_bb):
        enter_core_room()


def draw():
    background.draw()
    # 배경 그림의 일부를 바꾸는 장치들 (배경 바로 위에 그림)
    core_eyes.draw()   # 문짝에 붙은 표시등: 문이 열리면 문 안쪽 어둠에 가려짐
    core_door.draw()
    for light in release_lights + [barrier_light, button]:
        light.draw()
    for actor in sorted([kai] + rats + turrets + barricade.alive_crates(), key=lambda a: a.foot_y(), reverse=True):
        actor.draw()
    for drone in sorted(drones, key=lambda a: a.foot_y(), reverse=True):
        drone.draw()  # 날아다니므로 바닥의 캐릭터들 위에 그림
    game_world.draw()
    hud.draw(kai.active_elements())
    notices.draw()
    if show_bbs:
        for bb in obstacle_bbs():
            draw_bb(bb)
        draw_bb(kai.get_bb())
        if core_door.is_open():
            draw_bb(core_entry_bb)
        draw_bb(barricade.get_bb())
        for armored_rat in rats:
            if armored_rat.is_burning():
                # 지금 전기를 맞히면 일어날 플라즈마 폭발의 범위
                x, y = (armored_rat.get_hit_bb()[0] + armored_rat.get_hit_bb()[2]) / 2, armored_rat.y
                draw_circle(int(x), int(y), PLASMA_RADIUS, 200, 120, 255)
            draw_bb(armored_rat.get_bb())
            draw_bb(armored_rat.get_hit_bb())
            armored_rat.draw_chase_range()
        for turret in turrets:
            draw_bb(turret.get_hit_bb())
            turret.draw_range()
        for drone in drones:
            draw_bb(drone.get_bb())
            draw_bb(drone.get_hit_bb())
            drone.draw_chase_range()
