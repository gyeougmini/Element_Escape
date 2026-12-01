import time

from pico2d import load_wav, load_music
from sdl2.sdlmixer import Mix_AllocateChannels, Mix_FadeInMusic, Mix_FadeOutMusic, Mix_VolumeMusic

# 효과음: sound/ 폴더의 wav를 이름으로 불러 재생 (처음 재생할 때 한 번만 불러옴)
#   sound.play('fire_shot') 처럼 부름. 소리 파일이 없거나 오디오 장치가 없어도 게임은 그대로 진행됨
SOUND_DIR = 'sound/'
CHANNELS = 32            # 동시에 날 수 있는 소리 수 (SDL_mixer 기본은 8)
MIN_INTERVAL = 0.06      # 같은 소리를 이 시간(초) 안에 또 부르면 무시 (연쇄 감전처럼 한꺼번에 겹칠 때)

# 소리별 크기 (0~128)
VOLUMES = {
    # 카이의 공격
    'fire_shot': 70, 'water_shot': 70, 'electric_shot': 64,
    # 맞음
    'enemy_hit': 80, 'kai_hurt': 96,
    # 카이의 발소리 (왼발 / 오른발)
    'footstep_1': 36, 'footstep_2': 36,
    # 적의 공격
    'enemy_smash': 96, 'laser': 64,
    # 몬스터별 맞음 / 공격
    'rat_hurt': 60, 'rat_attack': 64,
    'armored_rat_hurt': 72, 'armored_rat_attack': 72,
    'bat_hurt': 56, 'bat_attack': 64,
    'brute_hurt': 96, 'brute_attack': 100,
    'drone_hurt': 64,
    'turret_hurt': 72, 'turret_fire': 72,
    'kingrat_hurt': 100, 'kingrat_attack': 100, 'kingrat_spit': 80,
    'warden_hurt': 80, 'warden_attack': 96,
    'aegis_hurt': 80,
    # 정전
    'blackout': 110,
    # 원소 반응
    'box_burn': 80, 'ice_melt': 90, 'steam_explosion': 100, 'ion_shock': 90, 'plasma': 118, 'quench': 96,
}

# 배경음악: 화면(모드)마다 정해진 곡을 반복 재생. 다음 화면도 같은 곡이면 끊지 않고 이어서 나옴
#   game_framework가 화면이 어두워지기 시작할 때 fade_out_music_for, 화면을 바꿀 때 play_music_for를 부름
MUSIC_VOLUME = 44        # 배경음악 크기 (0~128): 효과음이 묻히지 않게 작게
MUSIC_FADE_IN_MS = 800
MUSIC_FADE_OUT_MS = 450  # game_framework.FADE_TIME(0.5초)보다 짧게: 화면이 다 어두워지기 전에 끝남
MODE_MUSIC = {
    'title_mode': 'bgm_title', 'intro_mode': 'bgm_title',
    # 스테이지 1: 감옥 연구소
    'play_mode': 'bgm_stage1', 'storage_mode': 'bgm_stage1', 'guardroom_mode': 'bgm_stage1',
    'warden_mode': 'bgm_boss',
    # 스테이지 2: 보일러실, 수로, 하수 터널
    'boiler_mode': 'bgm_stage2', 'waterway_mode': 'bgm_stage2', 'sewer_mode': 'bgm_stage2',
    'kingrat_mode': 'bgm_boss',
    # 스테이지 3: 발전실, 수용액 회로실, 격리 실험실
    'powerroom_mode': 'bgm_stage3', 'circuit_mode': 'bgm_stage3', 'isolation_mode': 'bgm_stage3',
    'core_mode': 'bgm_final_boss',
    # 엔딩은 타이틀 곡으로 조용히, 게임 오버(감방에 다시 갇힘)는 음악 없이
    'ending_mode': 'bgm_title',
}

# 설정 창에서 바꾸는 전체 소리 크기 (0.0~1.0): 위의 소리별 크기에 곱해짐
music_volume = 1.0
sfx_volume = 1.0

sounds = {}        # 이름 -> Wav (불러오지 못했으면 None)
last_played = {}   # 이름 -> 마지막으로 재생한 시각
ready = False


def load(name):
    global ready
    if not ready:
        ready = True
        try:
            Mix_AllocateChannels(CHANNELS)
        except Exception:
            pass
    if name not in sounds:
        try:
            wav = load_wav(SOUND_DIR + name + '.wav')
            wav.set_volume(sfx_level(name))
        except Exception:
            wav = None  # 소리를 못 불러와도 게임은 계속
        sounds[name] = wav
    return sounds[name]


def sfx_level(name):
    return int(VOLUMES.get(name, 80) * sfx_volume)


def set_sfx_volume(v):
    """효과음 전체 크기 (0.0~1.0): 이미 불러온 소리에도 바로 적용"""
    global sfx_volume
    sfx_volume = max(0.0, min(1.0, v))
    for name, wav in sounds.items():
        if wav:
            wav.set_volume(sfx_level(name))


def set_music_volume(v):
    """배경음악 전체 크기 (0.0~1.0): 지금 나오는 곡에도 바로 적용"""
    global music_volume
    music_volume = max(0.0, min(1.0, v))
    try:
        Mix_VolumeMusic(int(MUSIC_VOLUME * music_volume))
    except Exception:
        pass


def play_hurt(target):
    """target이 공격에 맞았을 때 그 몬스터의 소리 (클래스의 HURT_SOUND, 없으면 소리 없음)"""
    name = getattr(target, 'HURT_SOUND', None)
    if name:
        play(name)


def play(name):
    now = time.time()
    if now - last_played.get(name, -1.0) < MIN_INTERVAL:
        return
    last_played[name] = now
    wav = load(name)
    if wav:
        wav.play()


# ---------------- 배경음악 ----------------
current_music_name = None
current_music = None   # 재생 중인 Music (지우면 소리가 멈추므로 들고 있음)


def music_for(mode):
    return MODE_MUSIC.get(mode.__name__)


def fade_out_music_for(next_mode):
    """다음 화면의 곡이 지금 곡과 다르면 지금 곡을 서서히 줄임"""
    if current_music_name and music_for(next_mode) != current_music_name:
        try:
            Mix_FadeOutMusic(MUSIC_FADE_OUT_MS)
        except Exception:
            pass


def play_music_for(mode):
    play_music(music_for(mode))


def play_music(name):
    """name 곡을 반복 재생 (이미 그 곡이 나오고 있으면 그대로 둠). None이면 배경음악을 끔"""
    global current_music_name, current_music
    if name == current_music_name:
        return
    current_music_name = name
    try:
        if name is None:
            Mix_FadeOutMusic(MUSIC_FADE_OUT_MS)
            return
        music = load_music(SOUND_DIR + name + '.wav')
        Mix_VolumeMusic(int(MUSIC_VOLUME * music_volume))
        Mix_FadeInMusic(music.music, -1, MUSIC_FADE_IN_MS)
        current_music = music
    except Exception:
        current_music = None  # 음악을 못 불러와도 게임은 계속
