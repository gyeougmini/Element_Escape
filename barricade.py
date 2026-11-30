import game_world
from box import Box, BODY_HEIGHT, COLLAPSE_FIRST_FRAME, LAST_FRAME, PASSABLE_FRAME
from circuit_puzzle import Electric
from fire import FireImpact

# 나무 상자 바리케이드: 격리 실험실 가운데 '임시 차단' 자리를 막은 상자들
#   불연 처리가 되어 있어 불에 타지 않고, 플라즈마 폭발(plasma.py)에 닿으면 한 번에 부서짐
#   폭발에 가까운 상자부터 차례로 날아가며, 상자마다 숯이 된 모습 -> 무너짐 -> 재 -> 연기(burn_box.png 6~13)를 빠르게 재생
CRATE_SPACING = 64          # 상자 사이 간격 (이미지 픽셀): 충돌 박스는 간격 전체로 넓혀 틈으로 지나가지 못하게 함
BLAST_FRAME_TIME = 0.08     # 부서질 때 한 프레임의 시간
RIPPLE_SPEED = 900          # 폭발이 옆 상자로 번지는 속도 (캔버스 픽셀/초)
SPARK_TIME = 0.25           # 부서지기 시작할 때 상자 위에 튀는 스파크가 보이는 시간


class BarricadeCrate(Box):
    """불에 타지 않고 플라즈마 폭발에만 부서지는 나무 상자"""

    def __init__(self, background, image_x, image_body_bottom):
        super().__init__(background, image_x, image_body_bottom)
        half_w = CRATE_SPACING / 2 * self.scale_x
        self.bb = (self.x - half_w, self.bottom, self.x + half_w, self.bottom + BODY_HEIGHT * self.scale_y)
        self.blast_delay = None   # 폭발에 닿고 나서 부서지기 시작할 때까지 (None이면 멀쩡함)
        self.blast_time = 0.0

    def on_fire_hit(self, damage):
        # 불연 처리: 불이 붙지 않음 (True를 돌려 불꽃이 남지 않게 함)
        return True

    def blast(self, delay):
        if self.blast_delay is None:
            self.blast_delay = delay

    def shatter_time(self):
        """부서지기 시작한 뒤 흐른 시간, 아직이면 None"""
        if self.blast_delay is None or self.blast_time < self.blast_delay:
            return None
        return self.blast_time - self.blast_delay

    def is_broken(self):
        return self.current_frame() >= PASSABLE_FRAME

    def current_frame(self):
        t = self.shatter_time()
        if t is None:
            return 0
        return COLLAPSE_FIRST_FRAME + int(t / BLAST_FRAME_TIME)

    def update(self, frame_time):
        if self.blast_delay is None:
            return
        before = self.shatter_time()
        self.blast_time += frame_time
        if before is None and self.shatter_time() is not None:
            x, y = self.content_pos()
            game_world.add(FireImpact(x, y))  # 부서지는 순간 불꽃이 터짐
        if self.current_frame() > LAST_FRAME:
            self.alive = False

    def draw(self):
        super().draw()
        t = self.shatter_time()
        if t is not None and t < SPARK_TIME:
            x, y = self.content_pos()
            Electric.spark(x, y + 10, 0.8)


class Barricade:
    """상자들을 한 덩어리로 다룸: 플라즈마 폭발이 상자 하나에라도 닿으면 전부 날아감"""

    def __init__(self, background, positions):
        # positions: (몸체 가운데 x, 몸체 아래쪽 끝 y) 목록, 배경 이미지 기준 픽셀 좌표 (위에서부터)
        self.crates = [BarricadeCrate(background, x, bottom) for x, bottom in positions]

    def get_bb(self):
        bbs = [crate.get_bb() for crate in self.crates]
        return (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs), max(b[3] for b in bbs))

    def on_plasma_hit(self, x, y):
        for crate in self.crates:
            crate.blast(abs(crate.x - x) / RIPPLE_SPEED)

    def is_blasted(self):
        return any(crate.blast_delay is not None for crate in self.crates)

    def is_broken(self):
        return all(crate.is_broken() for crate in self.crates)

    def get_obstacles(self):
        return [o for o in (crate.get_obstacle() for crate in self.crates if crate.alive) if o]

    def update(self, frame_time):
        for crate in self.crates:
            crate.update(frame_time)

    def alive_crates(self):
        return [crate for crate in self.crates if crate.alive]
