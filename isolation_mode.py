from pico2d import *

import game_framework
import game_world
from armored_rat import ArmoredRat
from background import Background, WALL, OBJECT
from barricade import Barricade
from collision import draw_bb, push_out_offset
from drone import Drone
from flame_turret import FlameTurret
from hud import ElementHud
from kai import Kai, DIRECTION_ROWS

# 격리 실험실(isolation_bg.png): 스테이지 3의 수용액 회로실에서 격리 실험실 문으로 들어오면 나오는 단계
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
PARTITION_MID_Y = 415                # 칸막이 벽 가운데 y: 이보다 위면 위쪽 구역
KAI_START_IMAGE_POS = (864, 660)  # 시작 위치: 오른쪽 아래 입구 안쪽 발판 (위에서부터의 픽셀 좌표)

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


def update_obstacles():
    # 바리케이드는 부서지면 지나갈 수 있으므로 배경, 상자, 포탑 받침대의 장애물을 매 프레임 합침
    game_world.obstacles = (background.get_obstacles() + barricade.get_obstacles()
                            + [turret.get_obstacle() for turret in turrets])


def obstacle_bbs():
    return [bb for bb, _, _ in game_world.obstacles]


def init():
    global background, kai, hud, barricade, rats, turrets, drones, partition_y, far_away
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


def finish():
    game_world.objects.clear()
    game_world.hittables = []
    game_world.electric_targets = []
    game_world.plasma_targets = []


def handle_events():
    global show_bbs
    for event in get_events():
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


def update(frame_time):
    barricade.update(frame_time)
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
    game_world.hittables = [enemy for enemy in rats + turrets + drones if not enemy.is_dead()]
    hud.update(frame_time, kai)


def draw():
    background.draw()
    for actor in sorted([kai] + rats + turrets + barricade.alive_crates(), key=lambda a: a.foot_y(), reverse=True):
        actor.draw()
    for drone in sorted(drones, key=lambda a: a.foot_y(), reverse=True):
        drone.draw()  # 날아다니므로 바닥의 캐릭터들 위에 그림
    game_world.draw()
    hud.draw(kai.active_elements())
    if show_bbs:
        for bb in obstacle_bbs():
            draw_bb(bb)
        draw_bb(kai.get_bb())
        for armored_rat in rats:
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
