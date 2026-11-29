"""Radar som sveiper mens kortet leter etter wifi. Etter todbots «spinning sorta radar».

Hver piksel i skiva får et vinkelnummer én gang. Animasjonen roterer bare fargene i paletten,
så strålen med falmende hale koster noen få palettbytter per bilde, ikke ny tegning.
Nett som blir funnet, vises som blipper som lyser opp når strålen passerer.

Kortet står stille mens det venter på wifi (skanning og tilkobling blokkerer), så radaren
sveiper i pausene rundt. Sone 3.
"""

import math
import time

import board
import displayio
import terminalio
from adafruit_display_text import label

SIZE = 125
RADIUS = 61
CENTER = SIZE // 2
SECTORS = 36  # 10 grader per sektor
TRAIL = 12  # halen er 120 grader
MAX_BLIPS = 8
TURN_S = 2.0
FRAME_S = 0.03

BACKGROUND = 0x000000
DISK = 0x001A0A
GRID = 0x1E6B3A
BEAM = (0x60, 0xFF, 0x90)
BLIP = (0xC0, 0xFF, 0xC0)
TEXT_X = 136
AMBER = 0xFFB000
DIM = 0x8A8A8A

_GRID_INDEX = 1
_FIRST_SECTOR = 2
_FIRST_BLIP = _FIRST_SECTOR + SECTORS


def _mix(color, level):
    """Fargen dempet mot skivas mørkegrønne bunn. `level` fra 0 til 1."""
    base = ((DISK >> 16) & 0xFF, (DISK >> 8) & 0xFF, DISK & 0xFF)
    parts = [int(b + (c - b) * level) for c, b in zip(color, base)]
    return (parts[0] << 16) | (parts[1] << 8) | parts[2]


# Farge per avstand bak strålen, regnet én gang.
_TRAIL_COLORS = [
    _mix(BEAM, (1 - d / TRAIL) ** 2) if d < TRAIL else DISK for d in range(SECTORS)
]


def _sector(dx, dy):
    return int((math.atan2(dy, dx) + math.pi) * SECTORS / (2 * math.pi)) % SECTORS


def _disk_bitmap():
    bitmap = displayio.Bitmap(SIZE, SIZE, _FIRST_BLIP + MAX_BLIPS)
    limit = RADIUS * RADIUS
    for y in range(SIZE):
        dy = y - CENTER
        for x in range(SIZE):
            dx = x - CENTER
            r2 = dx * dx + dy * dy
            if r2 > limit:
                continue
            r = math.sqrt(r2)
            on_ring = abs(r - 20) < 0.5 or abs(r - 40) < 0.5 or r > RADIUS - 1
            if on_ring or dx == 0 or dy == 0:
                bitmap[x, y] = _GRID_INDEX
            else:
                bitmap[x, y] = _FIRST_SECTOR + _sector(dx, dy)
    return bitmap


def _text(group, y, scale, text, color=0xFFFFFF):
    item = label.Label(terminalio.FONT, text=text, color=color, scale=scale)
    item.anchor_point = (0, 0)
    item.anchored_position = (TEXT_X, y)
    group.append(item)
    return item


class Radar:
    """Fullskjerms radar med tekst til høyre. `lines` er store linjer, høyst 8 tegn."""

    def __init__(self, lines, detail=""):
        self._palette = displayio.Palette(_FIRST_BLIP + MAX_BLIPS)
        self._palette[0] = BACKGROUND
        self._palette[_GRID_INDEX] = GRID
        for index in range(_FIRST_SECTOR, _FIRST_BLIP + MAX_BLIPS):
            self._palette[index] = DISK
        self._bitmap = _disk_bitmap()
        self._group = displayio.Group()
        self._group.append(
            displayio.TileGrid(self._bitmap, pixel_shader=self._palette, x=2, y=(135 - SIZE) // 2)
        )
        for row, text in enumerate(lines):
            _text(self._group, 6 + row * 24, 2, text)
        self._detail = _text(self._group, 84, 1, detail, AMBER)
        self._count = _text(self._group, 100, 1, "", DIM)
        self._angle = 0.0
        self._last_sector = -1
        self._blips = []  # [sektor, lys, sett]
        self._seen = 0
        board.DISPLAY.root_group = self._group

    def set_detail(self, text):
        if self._detail.text != text:
            self._detail.text = text

    def set_note(self, text):
        """Grå linje nederst, for eksempel antall forsøk."""
        if self._count.text != text:
            self._count.text = text

    def add(self, ssid, rssi):
        """Et funnet nett som en blipp. Sterkt signal ligger nær midten."""
        if len(self._blips) >= MAX_BLIPS:
            return
        index = len(self._blips)
        angle = (sum(ssid.encode()) * 47 % 360) * math.pi / 180
        strength = min(max(-rssi, 30), 90)
        r = 14 + (strength - 30) * (RADIUS - 20) / 60
        cx = int(CENTER + r * math.cos(angle))
        cy = int(CENTER + r * math.sin(angle))
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            if dx * dy and abs(dx) + abs(dy) == 2 and index % 2:
                continue  # annenhver blipp er et pluss, resten en firkant
            self._bitmap[cx + dx, cy + dy] = _FIRST_BLIP + index
        self._blips.append([_sector(cx - CENTER, cy - CENTER), 0.0, False])

    def step(self, dt):
        self._angle = (self._angle + dt * SECTORS / TURN_S) % SECTORS
        beam = int(self._angle)
        if beam != self._last_sector:
            self._last_sector = beam
            palette = self._palette
            for sector in range(SECTORS):
                palette[_FIRST_SECTOR + sector] = _TRAIL_COLORS[(beam - sector) % SECTORS]
        for index, blip in enumerate(self._blips):
            if blip[0] == beam:
                blip[1] = 1.0
                if not blip[2]:
                    blip[2] = True
                    self._seen += 1
                    self._count.text = "%d nett funnet" % self._seen
            elif blip[1] > 0.05:
                blip[1] *= 0.9
            elif blip[1]:
                blip[1] = 0.0
            else:
                continue  # mørk og uendret: ingen grunn til å tegne på nytt
            self._palette[_FIRST_BLIP + index] = _mix(BLIP, blip[1])

    def run(self, seconds):
        """Sveiper i `seconds`. Blokkerer, som time.sleep."""
        end = time.monotonic() + seconds
        last = time.monotonic()
        while True:
            now = time.monotonic()
            if now >= end:
                return
            self.step(now - last)
            last = now
            time.sleep(FRAME_S)
