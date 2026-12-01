import math
import random

from pico2d import *

import notice
from collision import collide
from electric import ELECTRIC_IMAGE, LAUNCH_SIZE, LAUNCH_FRAMES, LAUNCH_CLIP_BOTTOM

# 수용액 회로실의 퍼즐 장치들 (모두 circuit_bg.png 기준 좌표를 받아 캔버스 좌표로 바꿔 씀)
#   배수 홈: 물을 맞히면 6초 동안 물이 참. 물이 찬 동안 전기를 맞히면 전류가 홈 -> 유리 밑 전선 -> 스위치로 흘러감
#   스위치: 강화 유리 부스 안이라 직접 맞힐 수 없음. 전류가 닿으면 켜지고 코일 위 전구가 빛남
#   물웅덩이: 물 위로 전기가 날아오면 웅덩이 전체에 전기가 흐름 (장갑 쥐 감전 체인의 시작점)
OVERLAY_DIR = 'sprite_sheet/sprit_sheet_object/'

# electric.png의 번개 줄기(가로로 긴 줄)와 작은 스파크 (pico2d는 아래쪽이 원점)
BOLT_CLIP = (0, 68, 256, 24)
SPARK_SIZE, SPARK_FRAMES = 64, 4

WATER_COLOR = (70, 150, 215)
WATER_HIGHLIGHT = (170, 220, 245)
CURRENT_COLOR = (255, 215, 70)
CURRENT_CORE = (255, 250, 210)


class Electric:
    """전기 그림을 그리는 도구: 두 점 사이 번개 줄기, 스파크"""
    image = None

    @staticmethod
    def load():
        if Electric.image is None:
            Electric.image = load_image(ELECTRIC_IMAGE)
        return Electric.image

    @staticmethod
    def bolt(x1, y1, x2, y2, thickness=16):
        length = math.hypot(x2 - x1, y2 - y1)
        if length < 1:
            return
        angle = math.atan2(y2 - y1, x2 - x1)
        flip = 'v' if random.random() < 0.5 else ''  # 매번 모양이 달라 보이게
        Electric.load().clip_composite_draw(*BOLT_CLIP, angle, flip, (x1 + x2) / 2, (y1 + y2) / 2,
                                            length, thickness)

    @staticmethod
    def spark(x, y, scale=0.6, frame=None):
        frame = random.randrange(SPARK_FRAMES) if frame is None else frame
        size = SPARK_SIZE * scale
        Electric.load().clip_draw(frame * SPARK_SIZE, 0, SPARK_SIZE, SPARK_SIZE, x, y, size, size)

    @staticmethod
    def flash(x, y, frame, scale=1.0):
        size = LAUNCH_SIZE * scale
        Electric.load().clip_draw(frame * LAUNCH_SIZE, LAUNCH_CLIP_BOTTOM, LAUNCH_SIZE, LAUNCH_SIZE, x, y, size, size)


class DrainGroove:
    """배수 홈: 물 공격에 맞으면 물이 차오르고(FILL_TIME), 가득 찬 채로 있다가 마지막 DRAIN_TIME 동안 빠짐.
    물이 있는 동안 전기 공격에 맞으면 물에 전기가 흐르고(charge), 회로실이 take_charge()로 알아챔"""
    FILL_TIME = 0.5
    WATER_TIME = 6.0     # 물이 차기 시작해서 다 빠질 때까지
    DRAIN_TIME = 1.0
    CHARGE_TIME = 0.6    # 물에 전기가 번쩍이는 시간

    def __init__(self, background, obstacle_box, water_box):
        self.bg = background
        self.bb = to_canvas_box(background, obstacle_box)
        self.water_bb = to_canvas_box(background, water_box)
        self.water_time = None   # 물이 차기 시작한 뒤 흐른 시간, None이면 비어 있음
        self.charge_time = 0.0
        self.charged = False     # 아직 회로실이 가져가지 않은 전류
        self.anim_time = 0.0

    def level(self):
        """물 높이 (0: 비어 있음 ~ 1: 가득)"""
        if self.water_time is None:
            return 0.0
        if self.water_time < self.FILL_TIME:
            return self.water_time / self.FILL_TIME
        left = self.WATER_TIME - self.water_time
        return min(1.0, left / self.DRAIN_TIME)

    def has_water(self):
        return self.level() > 0.15

    def time_left(self):
        return 0.0 if self.water_time is None else self.WATER_TIME - self.water_time

    # 투사체 반응 (water.py, electric.py가 on_hit의 주인에게서 찾아 부름)
    def on_fire_hit(self, damage):
        return False  # 금속 홈이라 반응 없음

    def on_water_hit(self, damage):
        # 이미 차 있으면 시간을 처음부터 다시 셈 (차오르는 연출은 건너뜀)
        if self.water_time is not None and self.water_time >= self.FILL_TIME:
            self.water_time = self.FILL_TIME
        elif self.water_time is None:
            self.water_time = 0.0

    def on_electric_hit(self, damage):
        if self.has_water():
            self.charge_time = self.CHARGE_TIME
            self.charged = True
            notice.request_science('conductor')  # 처음 물길로 전기가 흐르면 과학 노트

    def take_charge(self):
        charged, self.charged = self.charged, False
        return charged

    def get_obstacle(self):
        return self.bb, False, self.on_fire_hit

    def update(self, frame_time):
        self.anim_time += frame_time
        self.charge_time = max(0.0, self.charge_time - frame_time)
        if self.water_time is not None:
            self.water_time += frame_time
            if self.water_time >= self.WATER_TIME:
                self.water_time = None

    def draw(self):
        level = self.level()
        if level <= 0:
            return
        left, bottom, right, top = self.water_bb
        water_top = bottom + (top - bottom) * level
        charged = self.charge_time > 0
        if charged and int(self.anim_time * 20) % 2 == 0:
            color, alpha = CURRENT_COLOR, 210
        else:
            color, alpha = WATER_COLOR, 175
        draw_rectangle(left, bottom, right, water_top, *color, alpha, filled=True)
        # 물결: 밝은 짧은 줄이 오른쪽에서 왼쪽으로 흐름
        step = 22
        shift = (self.anim_time * 30) % step
        y = water_top - 3
        x = right - shift
        while x - 8 > left:
            draw_rectangle(x - 8, y - 1, x, y, *WATER_HIGHLIGHT, 200, filled=True)
            x -= step
        if charged:
            for _ in range(3):
                Electric.spark(random.uniform(left, right), random.uniform(bottom, water_top), 0.5)
            Electric.bolt(left, (bottom + water_top) / 2 + random.uniform(-3, 3),
                          right, (bottom + water_top) / 2 + random.uniform(-3, 3), 12)


class CircuitCurrent:
    """홈에서 스위치까지 전류가 흘러가는 연출: 지나간 자리의 전선이 노랗게 켜지고, 맨 앞에서 스파크가 튐.
    다 닿으면 arrived가 되고, 그 뒤로는 전선이 계속 켜져 있음"""
    SPEED = 420  # 초당 캔버스 px

    def __init__(self, background, path):
        # path: 전류가 지나갈 점들 (circuit_bg.png 기준, 가로/세로로만 꺾임)
        self.points = [(background.to_canvas_x(x), background.to_canvas_y(y)) for x, y in path]
        self.lengths = [math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(self.points, self.points[1:])]
        self.total = sum(self.lengths)
        self.travel = None   # 흘러간 거리, None이면 아직 전류 없음
        self.anim_time = 0.0

    def start(self):
        if self.travel is None:
            self.travel = 0.0

    def is_flowing(self):
        return self.travel is not None and not self.arrived()

    def arrived(self):
        return self.travel is not None and self.travel >= self.total

    def update(self, frame_time):
        self.anim_time += frame_time
        if self.travel is not None:
            self.travel = min(self.total, self.travel + self.SPEED * frame_time)

    def draw(self):
        if self.travel is None:
            return
        flicker = 0.75 + 0.25 * math.sin(self.anim_time * 25)
        alpha = int(255 * flicker)
        remaining = self.travel
        head = self.points[0]
        for (x1, y1), (x2, y2), length in zip(self.points, self.points[1:], self.lengths):
            if remaining <= 0:
                break
            t = min(1.0, remaining / length)
            hx, hy = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
            draw_rectangle(min(x1, hx) - 3, min(y1, hy) - 3, max(x1, hx) + 3, max(y1, hy) + 3,
                           *CURRENT_COLOR, alpha, filled=True)
            draw_rectangle(min(x1, hx) - 1, min(y1, hy) - 1, max(x1, hx) + 1, max(y1, hy) + 1,
                           *CURRENT_CORE, alpha, filled=True)
            remaining -= length
            head = (hx, hy)
        if self.is_flowing():
            Electric.spark(*head, 0.9)
        elif random.random() < 0.08:
            # 다 흐른 뒤에도 전선 위에 가끔 작은 스파크가 튐
            seg = random.randrange(len(self.lengths))
            (x1, y1), (x2, y2) = self.points[seg], self.points[seg + 1]
            t = random.random()
            Electric.spark(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, 0.4)


class Overlay:
    """배경의 일부를 '켜진' 모습으로 덮어 그리는 그림 (배경에서 잘라 색을 바꾼 것, 나머지는 투명)"""

    def __init__(self, background, image_name, box):
        self.image = load_image(OVERLAY_DIR + image_name)
        self.bb = to_canvas_box(background, box)
        self.on = False
        self.alpha = 1.0

    def turn_on(self):
        self.on = True

    def draw(self):
        if not self.on:
            return
        left, bottom, right, top = self.bb
        if self.alpha < 1.0:
            self.image.opacify(self.alpha)
        self.image.draw((left + right) / 2, (bottom + top) / 2, right - left, top - bottom)
        if self.alpha < 1.0:
            self.image.opacify(1)


class BoothSwitch:
    """강화 유리 부스 안의 스위치: 전류가 닿으면 켜져서 빨간 등이 녹색이 되고 코일 위 전구가 빛나며 스파크가 튐"""

    def __init__(self, background, switch_box, bulb_box):
        self.switch_light = Overlay(background, 'circuit_switch_on.png', switch_box)
        self.bulb = Overlay(background, 'circuit_bulb_on.png', bulb_box)
        left, bottom, right, top = self.bulb.bb
        self.bulb_pos = ((left + right) / 2, (bottom + top) / 2)
        self.on = False
        self.anim_time = 0.0

    def turn_on(self):
        self.on = True
        self.switch_light.turn_on()
        self.bulb.turn_on()

    def update(self, frame_time):
        self.anim_time += frame_time
        self.bulb.alpha = 0.75 + 0.25 * math.sin(self.anim_time * 9)  # 전구가 숨 쉬듯 깜빡임

    def draw(self):
        if not self.on:
            return
        self.switch_light.draw()
        self.bulb.draw()
        frame = int(self.anim_time * 10) % LAUNCH_FRAMES
        Electric.flash(*self.bulb_pos, frame, 0.6)


class ChargedPuddle:
    """물웅덩이: 위로 전기 공격이 날아오면 잠깐 웅덩이 전체에 전기가 흐름 (회로실이 take_charge()로 알아챔).
    안에 들어온 쥐는 젖음"""
    CHARGE_TIME = 0.6

    def __init__(self, background, box, overlay_box):
        self.bb = to_canvas_box(background, box)
        self.overlay = Overlay(background, 'circuit_puddle_charged.png', overlay_box)
        self.charge_time = 0.0
        self.charged = False
        self.anim_time = 0.0

    def center(self):
        left, bottom, right, top = self.bb
        return (left + right) / 2, (bottom + top) / 2

    def get_hit_bb(self):
        # 전기 공격이 웅덩이 위를 지나가면 맞음 (공격은 손 높이로 날아오므로 위쪽을 넉넉하게)
        left, bottom, right, top = self.bb
        return left, bottom, right, top + 24

    def on_electric_hit(self, damage):
        self.charge_time = self.CHARGE_TIME
        self.charged = True

    def take_charge(self):
        charged, self.charged = self.charged, False
        return charged

    def is_charged(self):
        return self.charge_time > 0

    def contains(self, foot_bb):
        return collide(foot_bb, self.bb)

    def update(self, frame_time):
        self.anim_time += frame_time
        self.charge_time = max(0.0, self.charge_time - frame_time)

    def draw(self):
        if not self.is_charged():
            return
        self.overlay.on = int(self.anim_time * 18) % 3 != 0  # 번쩍번쩍
        self.overlay.draw()
        left, bottom, right, top = self.bb
        for _ in range(3):
            Electric.spark(random.uniform(left, right), random.uniform(bottom, top), 0.55)


class DiagramFlow:
    """벽의 회로도: 스위치가 켜지면 빨간 네모가 녹색이 되고, 점선을 따라 빛 점들이 흘러감"""
    DOT_COUNT = 4
    SPEED = 70  # 초당 캔버스 px

    def __init__(self, background, square_box, path):
        self.square = Overlay(background, 'circuit_diagram_on.png', square_box)
        self.points = [(background.to_canvas_x(x), background.to_canvas_y(y)) for x, y in path]
        self.lengths = [math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(self.points, self.points[1:])]
        self.total = sum(self.lengths)
        self.on = False
        self.anim_time = 0.0

    def turn_on(self):
        self.on = True
        self.square.turn_on()

    def point_at(self, distance):
        for (x1, y1), (x2, y2), length in zip(self.points, self.points[1:], self.lengths):
            if distance <= length:
                t = distance / length
                return x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
            distance -= length
        return self.points[-1]

    def update(self, frame_time):
        self.anim_time += frame_time

    def draw(self):
        if not self.on:
            return
        self.square.draw()
        for i in range(self.DOT_COUNT):
            d = (self.anim_time * self.SPEED + i * self.total / self.DOT_COUNT) % self.total
            x, y = self.point_at(d)
            draw_rectangle(x - 2, y - 2, x + 2, y + 2, 190, 255, 230, 255, filled=True)


def to_canvas_box(background, box):
    left, top, right, bottom = box
    return (background.to_canvas_x(left), background.to_canvas_y(bottom),
            background.to_canvas_x(right), background.to_canvas_y(top))
