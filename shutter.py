from pico2d import *

# 배경 그림에 그려진 셔터를 여는 연출: 배경에서 셔터 판을 잘라 내어 위쪽 덮개 속으로 말려 올라가게 함
OPEN_TIME = 1.5                 # 셔터가 다 열리기까지 걸리는 시간(초)
INSIDE_COLOR = (52, 55, 61)     # 셔터가 열리며 드러나는 통로 바닥 (방 바닥 (70, 74, 81)보다 조금 어둡게)


def ease_in_out(t):
    return t * t * (3 - 2 * t)


class Shutter:
    """background의 (left, top, right, bottom) 자리에 그려진 셔터 판. 열리면 위로 말려 올라가 지나갈 수 있음"""

    def __init__(self, background, box):
        # box: 배경 이미지 기준 셔터 판 자리 (위쪽 끝이 덮개 아래쪽 끝)
        self.bg = background
        self.box = box
        left, top, right, bottom = box
        self.bb = self.to_bb(left, top, right, bottom)
        self.open_time = None  # 열리기 시작한 뒤 흐른 시간, None이면 닫혀 있음

    def to_bb(self, left, top, right, bottom):
        bg = self.bg
        return (bg.to_canvas_x(left), bg.to_canvas_y(bottom), bg.to_canvas_x(right), bg.to_canvas_y(top))

    def open(self):
        if self.open_time is None:
            self.open_time = 0.0

    def is_opening(self):
        return self.open_time is not None

    def is_open(self):
        return self.is_opening() and self.open_time >= OPEN_TIME

    def update(self, frame_time):
        if self.is_opening():
            self.open_time += frame_time

    def get_obstacle(self):
        """(bb, burnable, on_hit), 다 열렸으면 None"""
        if self.is_open():
            return None
        return self.bb, False, None

    def draw(self):
        if not self.is_opening():
            return  # 닫혀 있으면 배경 그림 그대로
        left, top, right, bottom = self.box
        draw_rectangle(*self.bb, *INSIDE_COLOR, 255, filled=True)
        # 셔터 판의 아래쪽 부분만 남아 위쪽 끝(덮개)에 붙어서 올라감
        t = ease_in_out(min(1.0, self.open_time / OPEN_TIME))
        visible = int(round((bottom - top) * (1 - t)))
        if visible <= 0:
            return
        image = self.bg.image
        dst_left, dst_bottom, dst_right, dst_top = self.to_bb(left, top, right, top + visible)
        # pico2d는 아래쪽이 원점: 배경 그림에서 셔터 판의 아래쪽 visible줄을 잘라냄
        image.clip_draw(left, image.h - bottom, right - left, visible,
                        (dst_left + dst_right) / 2, (dst_bottom + dst_top) / 2,
                        dst_right - dst_left, dst_top - dst_bottom)
