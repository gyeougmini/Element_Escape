# 파이어볼, 이펙트처럼 생겼다 사라지는 오브젝트들을 관리
# 각 오브젝트는 update(frame_time), draw(), alive 를 가짐

objects = []
obstacles = []  # (bb, burnable, on_hit(damage)) 목록. play_mode가 매 프레임 채움
# 파이어볼/물 공격에 맞는 캐릭터 목록: get_hit_bb(), on_fireball_hit(dir_x, dir_y, damage),
# on_water_hit(dir_x, dir_y, damage) 를 가짐
hittables = []
# 전기 공격만 맞는 대상 (예: 수용액 회로실의 물웅덩이): get_hit_bb(), on_electric_hit(damage) 를 가짐
electric_targets = []
# 플라즈마 폭발에만 부서지는 대상 (예: 격리 실험실의 나무 상자 바리케이드): get_bb(), on_plasma_hit(x, y) 를 가짐
plasma_targets = []


def add(o):
    objects.append(o)


def update(frame_time):
    for o in objects[:]:
        o.update(frame_time)
    objects[:] = [o for o in objects if o.alive]


def draw():
    for o in objects:
        o.draw()
