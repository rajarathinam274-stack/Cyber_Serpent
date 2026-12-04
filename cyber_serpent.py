"""CYBER SERPENT — a polished, asset-free Pygame snake game.

Run:
    pip install pygame
    python cyber_serpent.py

Controls:
    Arrow keys / WASD : Move
    P                  : Pause / resume
    R                  : Restart after a run
    ESC                : Pause or return to menu

The 3D presentation is a real-time 2.5D effect built with Pygame drawing
primitives: perspective mapping, layered board depth, highlights, shadows,
shading, glow and particles. No external art assets are required.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import pygame

# ---------------------------------------------------------------------------
# Product / game configuration
# ---------------------------------------------------------------------------
APP_NAME = "CYBER SERPENT"
VERSION = "1.0.0"
WIDTH, HEIGHT = 1360, 860
FPS = 60
GRID_COLS, GRID_ROWS = 22, 16
SAVE_PATH = Path(__file__).with_name("cyber_serpent_save.json")

BG = (7, 12, 25)
PANEL = (13, 22, 41)
PANEL_LIGHT = (19, 34, 58)
TEXT = (232, 244, 255)
MUTED = (130, 153, 180)
CYAN = (47, 226, 220)
CYAN_BRIGHT = (112, 255, 244)
BLUE = (64, 133, 255)
PURPLE = (157, 111, 255)
GREEN = (84, 245, 158)
GOLD = (255, 194, 82)
RED = (255, 94, 119)

DIFFICULTIES = {
    "EASY": {"interval": 0.175, "label": "Relaxed pace"},
    "NORMAL": {"interval": 0.135, "label": "Balanced challenge"},
    "HARD": {"interval": 0.100, "label": "Fast reflexes"},
}


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = clamp(t, 0.0, 1.0)
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw_text(surface: pygame.Surface, font: pygame.font.Font, value: str,
              color: tuple[int, int, int], pos: tuple[float, float],
              anchor: str = "topleft") -> pygame.Rect:
    image = font.render(str(value), True, color)
    rect = image.get_rect()
    setattr(rect, anchor, (round(pos[0]), round(pos[1])))
    surface.blit(image, rect)
    return rect


def draw_gradient(surface: pygame.Surface, rect: pygame.Rect,
                  top: tuple[int, int, int], bottom: tuple[int, int, int],
                  radius: int = 16) -> None:
    if rect.width <= 0 or rect.height <= 0:
        return
    grad = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    denom = max(1, rect.height - 1)
    for y in range(rect.height):
        t = y / denom
        color = mix(top, bottom, t)
        pygame.draw.line(grad, (*color, 255), (0, y), (rect.width, y))
    mask = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surface.blit(grad, rect.topleft)


def draw_glow(surface: pygame.Surface, center: tuple[int, int], radius: int,
              color: tuple[int, int, int], strength: int = 90) -> None:
    size = radius * 4 + 4
    glow = pygame.Surface((size, size), pygame.SRCALPHA)
    c = (size // 2, size // 2)
    for i in range(5, 0, -1):
        r = max(1, round(radius * (0.65 + i * 0.37)))
        alpha = max(1, round(strength / (i * 1.65)))
        pygame.draw.circle(glow, (*color, alpha), c, r)
    surface.blit(glow, (center[0] - size // 2, center[1] - size // 2))


def draw_panel(surface: pygame.Surface, rect: pygame.Rect, radius: int = 20,
               fill: tuple[int, int, int] = PANEL,
               border: tuple[int, int, int] = (39, 65, 91)) -> None:
    shadow = rect.move(0, 8)
    pygame.draw.rect(surface, (2, 5, 13), shadow, border_radius=radius)
    pygame.draw.rect(surface, fill, rect, border_radius=radius)
    pygame.draw.rect(surface, border, rect, width=1, border_radius=radius)
    pygame.draw.line(surface, (48, 78, 105), (rect.x + radius, rect.y + 1),
                     (rect.right - radius, rect.y + 1), 1)


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    color: tuple[int, int, int]
    radius: float

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 18 * dt
        self.life -= dt

    def draw(self, surface: pygame.Surface) -> None:
        if self.life <= 0:
            return
        t = clamp(self.life / self.max_life, 0, 1)
        r = max(1, round(self.radius * t))
        pygame.draw.circle(surface, self.color, (round(self.x), round(self.y)), r)


class Button:
    def __init__(self, rect: pygame.Rect, label: str, action: str,
                 accent: tuple[int, int, int] = CYAN, primary: bool = False,
                 detail: str = "") -> None:
        self.rect = rect
        self.label = label
        self.action = action
        self.accent = accent
        self.primary = primary
        self.detail = detail
        self.hover = 0.0

    def update(self, mouse: tuple[int, int], dt: float) -> None:
        target = 1.0 if self.rect.collidepoint(mouse) else 0.0
        self.hover += (target - self.hover) * min(1.0, dt * 12)

    def draw(self, surface: pygame.Surface, font: pygame.font.Font,
             small_font: pygame.font.Font) -> None:
        r = self.rect
        hover = self.hover
        if self.primary:
            draw_gradient(surface, r, mix((22, 72, 91), (34, 116, 133), hover),
                          mix((13, 43, 63), (19, 79, 94), hover), 13)
            pygame.draw.rect(surface, mix((45, 148, 160), self.accent, 0.45 + hover * 0.3),
                             r, width=1, border_radius=13)
        else:
            fill = mix((16, 29, 49), (25, 48, 68), hover)
            pygame.draw.rect(surface, fill, r, border_radius=13)
            pygame.draw.rect(surface, mix((42, 68, 93), self.accent, hover * 0.72),
                             r, width=1, border_radius=13)
            pygame.draw.rect(surface, self.accent, (r.x + 1, r.y + 10, 3, r.height - 20),
                             border_radius=2)
        if self.detail:
            draw_text(surface, small_font, self.detail, (171, 201, 220),
                      (r.x + 20, r.centery + 9), "midleft")
            draw_text(surface, font, self.label, TEXT, (r.x + 20, r.centery - 8), "midleft")
        else:
            draw_text(surface, font, self.label, TEXT, r.center, "center")
        if hover > 0.05:
            pygame.draw.circle(surface, self.accent, (r.right - 20, r.centery),
                               max(2, round(3 + hover * 2)))


class PerspectiveBoard:
    """A tapered grid that gives the playfield a convincing 3D floor effect."""
    def __init__(self, center_x: float, top_y: float, top_width: float,
                 bottom_width: float, height: float) -> None:
        self.cx = center_x
        self.top = top_y
        self.top_width = top_width
        self.bottom_width = bottom_width
        self.height = height

    def point(self, gx: float, gy: float) -> tuple[float, float]:
        v = gy / GRID_ROWS
        width = self.top_width + (self.bottom_width - self.top_width) * v
        x = self.cx + (gx / GRID_COLS - 0.5) * width
        y = self.top + v * self.height
        return x, y

    def cell_center(self, cell: tuple[int, int]) -> tuple[int, int]:
        x, y = self.point(cell[0] + 0.5, cell[1] + 0.5)
        return round(x), round(y)

    def cell_size(self, row: int) -> tuple[float, float]:
        v = (row + 0.5) / GRID_ROWS
        width = self.top_width + (self.bottom_width - self.top_width) * v
        return width / GRID_COLS, self.height / GRID_ROWS

    def cell_polygon(self, x: int, y: int) -> list[tuple[int, int]]:
        return [tuple(map(round, self.point(x, y))),
                tuple(map(round, self.point(x + 1, y))),
                tuple(map(round, self.point(x + 1, y + 1))),
                tuple(map(round, self.point(x, y + 1)))]

    def draw(self, surface: pygame.Surface, tick: float) -> None:
        # Extruded shadow and board side.
        top_left = self.point(0, 0)
        top_right = self.point(GRID_COLS, 0)
        bottom_right = self.point(GRID_COLS, GRID_ROWS)
        bottom_left = self.point(0, GRID_ROWS)
        outer = [top_left, top_right, bottom_right, bottom_left]
        shadow = [(x + 10, y + 22) for x, y in outer]
        pygame.draw.polygon(surface, (1, 4, 11), shadow)
        side = [(x, y + 15) for x, y in outer]
        pygame.draw.polygon(surface, (7, 22, 39), side)
        pygame.draw.polygon(surface, (21, 54, 75), outer)
        pygame.draw.polygon(surface, (49, 105, 123), outer, width=2)

        # Individual trapezoid tiles make the grid obey perspective.
        for y in range(GRID_ROWS):
            for x in range(GRID_COLS):
                poly = self.cell_polygon(x, y)
                base = (13, 31, 48) if (x + y) % 2 == 0 else (11, 26, 42)
                # Subtle cyan horizon lighting.
                light = 0.10 * (1 - y / GRID_ROWS)
                tile = mix(base, (19, 65, 75), light)
                pygame.draw.polygon(surface, tile, poly)
                pygame.draw.polygon(surface, (25, 52, 69), poly, width=1)

        # Perspective rails and animated scan line.
        for gx in range(0, GRID_COLS + 1, 2):
            a, b = self.point(gx, 0), self.point(gx, GRID_ROWS)
            pygame.draw.line(surface, (20, 48, 65), a, b, 1)
        for gy in range(GRID_ROWS + 1):
            a, b = self.point(0, gy), self.point(GRID_COLS, gy)
            pygame.draw.line(surface, (25, 53, 69), a, b, 1)
        scan_y = (tick * 0.55) % 1.0
        sy = self.top + scan_y * self.height
        t = scan_y
        half = (self.top_width + (self.bottom_width - self.top_width) * t) * 0.5
        scan = pygame.Surface((round(half * 2), 5), pygame.SRCALPHA)
        pygame.draw.rect(scan, (47, 226, 220, 25), scan.get_rect(), border_radius=3)
        surface.blit(scan, (round(self.cx - half), round(sy)))
        pygame.draw.polygon(surface, (54, 137, 150), outer, width=2)
        pygame.draw.line(surface, (86, 210, 204), tuple(map(round, top_left)),
                         tuple(map(round, top_right)), 2)


class CyberSerpent:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption(f"{APP_NAME}  |  Premium Arcade Experience")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED | pygame.RESIZABLE)
        self.clock = pygame.time.Clock()
        self.running = True
        self.fonts = {
            "hero": pygame.font.SysFont("segoeui", 66, bold=True),
            "title": pygame.font.SysFont("segoeui", 34, bold=True),
            "heading": pygame.font.SysFont("segoeui", 23, bold=True),
            "body": pygame.font.SysFont("segoeui", 18),
            "small": pygame.font.SysFont("segoeui", 14),
            "tiny": pygame.font.SysFont("segoeui", 12),
            "number": pygame.font.SysFont("consolas", 38, bold=True),
            "big_number": pygame.font.SysFont("consolas", 58, bold=True),
        }
        self.state = "MENU"
        self.previous_state = "MENU"
        self.buttons: list[Button] = []
        self.mouse = (0, 0)
        self.time = 0.0
        self.difficulty = "NORMAL"
        self.mode = "CLASSIC"
        self.particles: list[Particle] = []
        self.stars = [(random.randrange(WIDTH), random.randrange(HEIGHT), random.uniform(0.3, 1.2))
                      for _ in range(95)]
        self.save = self.load_save()
        self.board = PerspectiveBoard(465, 205, 600, 790, 525)
        self.score = 0
        self.level = 1
        self.food_eaten = 0
        self.elapsed = 0.0
        self.time_left = 90.0
        self.move_accumulator = 0.0
        self.move_interval = DIFFICULTIES[self.difficulty]["interval"]
        self.snake: list[tuple[int, int]] = []
        self.direction = (1, 0)
        self.next_direction = (1, 0)
        self.turn_locked = False
        self.food = (0, 0)
        self.bonus_food: Optional[tuple[int, int]] = None
        self.bonus_timer = 0.0
        self.game_over_reason = ""
        self.last_score = 0
        self.flash = 0.0
        self.shake = 0.0
        self.message = ""
        self.message_timer = 0.0
        self.reset_game_data()

    # ------------------------------ persistence ----------------------------
    def load_save(self) -> dict:
        default = {"classic_best": 0, "time_best": 0, "games_played": 0}
        try:
            if SAVE_PATH.exists():
                data = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    for key in default:
                        if isinstance(data.get(key), int) and data[key] >= 0:
                            default[key] = data[key]
        except (OSError, json.JSONDecodeError, TypeError):
            pass
        return default

    def save_progress(self) -> None:
        try:
            temp = SAVE_PATH.with_suffix(".tmp")
            temp.write_text(json.dumps(self.save, indent=2), encoding="utf-8")
            temp.replace(SAVE_PATH)
        except OSError:
            self.toast("Score could not be saved")

    def best_score(self) -> int:
        return self.save["classic_best" if self.mode == "CLASSIC" else "time_best"]

    # ------------------------------- gameplay ------------------------------
    def reset_game_data(self) -> None:
        cx, cy = GRID_COLS // 2, GRID_ROWS // 2
        self.snake = [(cx, cy), (cx - 1, cy), (cx - 2, cy), (cx - 3, cy)]
        self.direction = (1, 0)
        self.next_direction = (1, 0)
        self.turn_locked = False
        self.score = 0
        self.level = 1
        self.food_eaten = 0
        self.elapsed = 0.0
        self.time_left = 90.0
        self.move_accumulator = 0.0
        self.move_interval = DIFFICULTIES[self.difficulty]["interval"]
        self.bonus_food = None
        self.bonus_timer = 0.0
        self.flash = 0.0
        self.shake = 0.0
        self.game_over_reason = ""
        self.spawn_food()

    def start_game(self, mode: str) -> None:
        self.mode = mode
        self.buttons.clear()  # Prevent menu buttons from remaining clickable during gameplay.
        self.particles.clear()
        self.reset_game_data()
        self.state = "PLAYING"

    def spawn_food(self) -> None:
        occupied = set(self.snake)
        if self.bonus_food:
            occupied.add(self.bonus_food)
        free = [(x, y) for y in range(GRID_ROWS) for x in range(GRID_COLS)
                if (x, y) not in occupied]
        if not free:
            self.food = self.snake[0]
            self.end_game("GRID MASTERED")
            return
        self.food = random.choice(free)

    def spawn_bonus(self) -> None:
        occupied = set(self.snake)
        occupied.add(self.food)
        free = [(x, y) for y in range(GRID_ROWS) for x in range(GRID_COLS)
                if (x, y) not in occupied]
        if free:
            self.bonus_food = random.choice(free)
            self.bonus_timer = 8.0

    def set_direction(self, direction: tuple[int, int]) -> None:
        if self.turn_locked:
            return
        if direction == (-self.direction[0], -self.direction[1]):
            return
        if direction != self.direction:
            self.next_direction = direction
            self.turn_locked = True

    def update_game(self, dt: float) -> None:
        # Effects continue to animate on pause/result screens as well.
        for p in self.particles:
            p.update(dt)
        self.particles = [p for p in self.particles if p.life > 0]
        self.flash = max(0.0, self.flash - dt * 2.5)
        self.shake = max(0.0, self.shake - dt * 18)
        self.message_timer = max(0.0, self.message_timer - dt)
        if self.state != "PLAYING":
            return
        self.elapsed += dt
        if self.mode == "TIME ATTACK":
            self.time_left -= dt
            if self.time_left <= 0:
                self.time_left = 0
                self.end_game("TIME'S UP")
                return
        if self.bonus_food:
            self.bonus_timer -= dt
            if self.bonus_timer <= 0:
                self.bonus_food = None
        self.move_accumulator += dt
        self.move_interval = max(0.064, DIFFICULTIES[self.difficulty]["interval"] * (0.94 ** (self.level - 1)))
        while self.move_accumulator >= self.move_interval and self.state == "PLAYING":
            self.move_accumulator -= self.move_interval
            self.step_snake()

    def step_snake(self) -> None:
        self.direction = self.next_direction
        self.turn_locked = False
        head_x, head_y = self.snake[0]
        new_head = (head_x + self.direction[0], head_y + self.direction[1])
        eats_food = new_head == self.food
        eats_bonus = new_head == self.bonus_food
        tail = self.snake[-1]
        if not (0 <= new_head[0] < GRID_COLS and 0 <= new_head[1] < GRID_ROWS):
            self.end_game("WALL COLLISION")
            return
        if new_head in self.snake and (eats_food or eats_bonus or new_head != tail):
            self.end_game("SELF COLLISION")
            return
        self.snake.insert(0, new_head)
        if eats_food:
            self.score += 10
            self.food_eaten += 1
            self.level = 1 + self.score // 80
            self.flash = 0.22
            self.emit_burst(self.board.cell_center(new_head), CYAN, 13)
            self.spawn_food()
            if self.food_eaten % 5 == 0 and self.bonus_food is None:
                if random.random() < 0.78:
                    self.spawn_bonus()
                    self.toast("BONUS CORE DETECTED  +30 PTS")
        elif eats_bonus:
            self.score += 30
            self.bonus_food = None
            self.flash = 0.38
            self.emit_burst(self.board.cell_center(new_head), GOLD, 24)
            self.toast("ENERGY CORE COLLECTED  +30 PTS")
        else:
            self.snake.pop()

    def end_game(self, reason: str) -> None:
        self.state = "GAME_OVER"
        self.game_over_reason = reason
        self.last_score = self.score
        self.save["games_played"] += 1
        key = "classic_best" if self.mode == "CLASSIC" else "time_best"
        if self.score > self.save[key]:
            self.save[key] = self.score
        self.save_progress()
        self.emit_burst(self.board.cell_center(self.snake[0]), RED, 35)

    def emit_burst(self, center: tuple[int, int], color: tuple[int, int, int], count: int) -> None:
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(35, 190)
            life = random.uniform(0.25, 0.75)
            self.particles.append(Particle(center[0], center[1], math.cos(angle) * speed,
                                           math.sin(angle) * speed, life, life,
                                           mix(color, TEXT, random.random() * 0.4),
                                           random.uniform(2, 4)))

    def toast(self, text: str) -> None:
        self.message = text
        self.message_timer = 2.2

    # -------------------------------- events --------------------------------
    def handle_key(self, key: int) -> None:
        if self.state == "PLAYING":
            if key in (pygame.K_UP, pygame.K_w):
                self.set_direction((0, -1))
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.set_direction((0, 1))
            elif key in (pygame.K_LEFT, pygame.K_a):
                self.set_direction((-1, 0))
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.set_direction((1, 0))
            elif key in (pygame.K_p, pygame.K_ESCAPE):
                self.state = "PAUSED"
            return
        if self.state == "PAUSED":
            if key in (pygame.K_p, pygame.K_ESCAPE, pygame.K_SPACE):
                self.state = "PLAYING"
            elif key == pygame.K_q:
                self.state = "MENU"
            return
        if self.state == "GAME_OVER":
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                self.start_game(self.mode)
            elif key == pygame.K_ESCAPE:
                self.state = "MENU"
            return
        if self.state == "MENU":
            if key == pygame.K_RETURN:
                self.start_game("CLASSIC")
            elif key == pygame.K_t:
                self.start_game("TIME ATTACK")
            elif key == pygame.K_h:
                self.state = "HELP"
            elif key == pygame.K_s:
                self.state = "SETTINGS"
        elif self.state in ("HELP", "SETTINGS") and key == pygame.K_ESCAPE:
            self.state = "MENU"

    def handle_click(self, pos: tuple[int, int]) -> None:
        for button in self.buttons:
            if button.rect.collidepoint(pos):
                action = button.action
                if action == "CLASSIC":
                    self.start_game("CLASSIC")
                elif action == "TIME":
                    self.start_game("TIME ATTACK")
                elif action == "SETTINGS":
                    self.state = "SETTINGS"
                elif action == "HELP":
                    self.state = "HELP"
                elif action == "BACK":
                    self.state = "MENU"
                elif action == "RESUME":
                    self.state = "PLAYING"
                elif action == "RESTART":
                    self.start_game(self.mode)
                elif action == "QUIT_MENU":
                    self.state = "MENU"
                elif action.startswith("DIFF_"):
                    self.difficulty = action.split("_", 1)[1]
                    self.toast(f"DIFFICULTY SET TO {self.difficulty}")
                return

    # ------------------------------- rendering -----------------------------
    def draw_background(self, dt: float) -> None:
        self.screen.fill(BG)
        # Deep blue radial-style backdrop.
        for i in range(9):
            y = 80 + i * 105
            col = mix((9, 17, 34), (7, 12, 25), i / 8)
            pygame.draw.line(self.screen, col, (0, y), (WIDTH, y), 105)
        # Sparse animated stars and ambient lines.
        for i, (sx, sy, speed) in enumerate(self.stars):
            sy = (sy + speed * 8 * dt) % HEIGHT
            self.stars[i] = (sx, sy, speed)
            brightness = int(65 + 90 * (0.5 + 0.5 * math.sin(self.time * 1.7 + i)))
            self.screen.set_at((int(sx), int(sy)), (brightness // 2, brightness, min(255, brightness + 28)))
        for x in range(0, WIDTH, 80):
            pygame.draw.line(self.screen, (10, 22, 39), (x, 0), (x, HEIGHT), 1)
        pygame.draw.circle(self.screen, (9, 34, 50), (WIDTH - 80, 60), 250, width=1)
        pygame.draw.circle(self.screen, (9, 27, 45), (WIDTH - 80, 60), 330, width=1)

    def draw_header(self, subtitle: str = "THE NEXT-GEN ARCADE EXPERIENCE") -> None:
        # Minimal brand mark.
        pygame.draw.rect(self.screen, (17, 57, 73), (42, 34, 48, 48), border_radius=14)
        pygame.draw.rect(self.screen, CYAN, (42, 34, 48, 48), width=1, border_radius=14)
        draw_text(self.screen, self.fonts["heading"], "S", CYAN_BRIGHT, (66, 59), "center")
        draw_text(self.screen, self.fonts["heading"], "CYBER SERPENT", TEXT, (104, 39))
        draw_text(self.screen, self.fonts["tiny"], subtitle, MUTED, (106, 68))
        draw_text(self.screen, self.fonts["small"], f"V{VERSION}", (90, 119, 143),
                  (WIDTH - 44, 54), "topright")
        pygame.draw.line(self.screen, (30, 52, 73), (42, 101), (WIDTH - 42, 101), 1)

    def draw_menu(self) -> None:
        self.draw_header()
        # Left hero.
        draw_text(self.screen, self.fonts["small"], "ARCADE / 001     •     NEON PROTOCOL", CYAN,
                  (78, 160))
        draw_text(self.screen, self.fonts["hero"], "OWN THE", TEXT, (72, 205))
        draw_text(self.screen, self.fonts["hero"], "GRID.", CYAN_BRIGHT, (72, 270))
        draw_text(self.screen, self.fonts["body"], "A modern take on the classic snake experience.",
                  (177, 199, 220), (78, 365))
        draw_text(self.screen, self.fonts["body"], "Collect energy. Build momentum. Beat your best.",
                  (177, 199, 220), (78, 395))
        self.buttons = [
            Button(pygame.Rect(78, 475, 320, 76), "CLASSIC RUN", "CLASSIC", CYAN, True,
                   "ENDLESS SCORE CHALLENGE"),
            Button(pygame.Rect(78, 566, 320, 76), "TIME ATTACK", "TIME", PURPLE, False,
                   "90-SECOND HIGH-SCORE SPRINT"),
            Button(pygame.Rect(78, 658, 154, 52), "SETTINGS", "SETTINGS", BLUE),
            Button(pygame.Rect(244, 658, 154, 52), "HOW TO PLAY", "HELP", GREEN),
        ]
        self.draw_buttons()

        # Right-side showcase card.
        preview = pygame.Rect(590, 153, 700, 585)
        draw_panel(self.screen, preview, 24, (10, 22, 40), (35, 71, 95))
        draw_text(self.screen, self.fonts["small"], "LIVE SYSTEM PREVIEW", CYAN,
                  (preview.x + 28, preview.y + 24))
        draw_text(self.screen, self.fonts["small"], "3D-INSPIRED RENDERING", MUTED,
                  (preview.right - 28, preview.y + 24), "topright")
        mini = PerspectiveBoard(940, 264, 470, 575, 340)
        mini.draw(self.screen, self.time * 0.6)
        # Decorative demo snake / food.
        demo = [(10, 9), (9, 9), (8, 9), (7, 9), (7, 8), (7, 7), (6, 7)]
        self.draw_snake_on(mini, demo, (self.time * 1.8) % 2.0)
        fx, fy = mini.cell_center((15, 6))
        self.draw_orb((fx, fy), 13, GOLD, self.time)
        for i, (label, value, col) in enumerate([
            ("BEST CLASSIC", str(self.save["classic_best"]), CYAN),
            ("BEST TIME ATTACK", str(self.save["time_best"]), PURPLE),
            ("RUNS COMPLETED", str(self.save["games_played"]), GREEN),
        ]):
            x = 625 + i * 215
            pygame.draw.rect(self.screen, (14, 30, 49), (x, 655, 195, 62), border_radius=12)
            draw_text(self.screen, self.fonts["tiny"], label, MUTED, (x + 14, 667))
            draw_text(self.screen, self.fonts["heading"], value, col, (x + 14, 685))
        draw_text(self.screen, self.fonts["tiny"], "DESIGNED FOR FOCUS. BUILT FOR REPLAY.",
                  (92, 123, 148), (80, 790))
        draw_text(self.screen, self.fonts["tiny"], "© CYBER SERPENT  •  LOCAL PROFILE",
                  (92, 123, 148), (WIDTH - 80, 790), "topright")

    def draw_buttons(self) -> None:
        for button in self.buttons:
            button.update(self.mouse, 1 / FPS)
            button.draw(self.screen, self.fonts["body"], self.fonts["small"])

    def draw_settings(self) -> None:
        self.draw_header("PREFERENCES / GAMEPLAY CONFIGURATION")
        panel = pygame.Rect(270, 175, 820, 555)
        draw_panel(self.screen, panel, 24)
        draw_text(self.screen, self.fonts["title"], "GAME SETTINGS", TEXT, (panel.x + 42, panel.y + 38))
        draw_text(self.screen, self.fonts["body"], "Choose the pace that matches your play style.",
                  MUTED, (panel.x + 42, panel.y + 88))
        draw_text(self.screen, self.fonts["heading"], "DIFFICULTY", CYAN,
                  (panel.x + 42, panel.y + 160))
        descriptions = {"EASY": "Relaxed pace", "NORMAL": "Balanced challenge", "HARD": "Fast reflexes"}
        self.buttons = []
        for i, name in enumerate(("EASY", "NORMAL", "HARD")):
            r = pygame.Rect(panel.x + 42 + i * 245, panel.y + 207, 218, 102)
            selected = self.difficulty == name
            accent = CYAN if selected else BLUE
            pygame.draw.rect(self.screen, (20, 52, 66) if selected else (15, 29, 48), r, border_radius=14)
            pygame.draw.rect(self.screen, accent, r, width=2 if selected else 1, border_radius=14)
            draw_text(self.screen, self.fonts["heading"], name, TEXT if selected else MUTED,
                      (r.centerx, r.y + 33), "center")
            draw_text(self.screen, self.fonts["small"], descriptions[name], MUTED,
                      (r.centerx, r.y + 68), "center")
            self.buttons.append(Button(r, name, f"DIFF_{name}", accent))
        line_y = panel.y + 355
        pygame.draw.line(self.screen, (36, 61, 83), (panel.x + 42, line_y),
                         (panel.right - 42, line_y), 1)
        draw_text(self.screen, self.fonts["heading"], "PROFILE DATA", PURPLE,
                  (panel.x + 42, line_y + 28))
        draw_text(self.screen, self.fonts["body"], f"Games completed:  {self.save['games_played']}",
                  TEXT, (panel.x + 42, line_y + 76))
        draw_text(self.screen, self.fonts["body"], f"Classic record:  {self.save['classic_best']}",
                  TEXT, (panel.x + 390, line_y + 76))
        draw_text(self.screen, self.fonts["body"], f"Time Attack record:  {self.save['time_best']}",
                  TEXT, (panel.x + 390, line_y + 108))
        self.buttons.append(Button(pygame.Rect(panel.x + 42, panel.bottom - 76, 180, 48),
                                   "BACK TO MENU", "BACK", CYAN))
        self.draw_buttons()

    def draw_help(self) -> None:
        self.draw_header("FIELD MANUAL / CONTROLS & GAMEPLAY")
        panel = pygame.Rect(245, 150, 870, 620)
        draw_panel(self.screen, panel, 24)
        draw_text(self.screen, self.fonts["title"], "HOW TO PLAY", TEXT, (panel.x + 42, panel.y + 38))
        draw_text(self.screen, self.fonts["body"], "Collect energy orbs, grow your serpent and avoid collisions.",
                  MUTED, (panel.x + 42, panel.y + 91))
        entries = [
            ("MOVE", "Arrow keys or W / A / S / D", CYAN),
            ("PAUSE", "P or ESC while playing", PURPLE),
            ("RESUME", "P, ESC or SPACE while paused", GREEN),
            ("RESTART", "ENTER or R after a run ends", GOLD),
            ("RETURN", "Q while paused, or ESC on result screen", RED),
        ]
        y = panel.y + 165
        for label, detail, color in entries:
            pygame.draw.rect(self.screen, (15, 30, 49), (panel.x + 42, y, 786, 62), border_radius=12)
            pygame.draw.rect(self.screen, color, (panel.x + 42, y, 4, 62), border_radius=2)
            draw_text(self.screen, self.fonts["heading"], label, color, (panel.x + 64, y + 18))
            draw_text(self.screen, self.fonts["body"], detail, TEXT, (panel.x + 265, y + 21))
            y += 76
        draw_text(self.screen, self.fonts["small"], "CLASSIC  •  Endless survival and score growth",
                  CYAN, (panel.x + 48, panel.bottom - 77))
        draw_text(self.screen, self.fonts["small"], "TIME ATTACK  •  Earn the highest score in 90 seconds",
                  PURPLE, (panel.x + 48, panel.bottom - 49))
        self.buttons = [Button(pygame.Rect(panel.right - 220, panel.bottom - 68, 170, 44),
                               "BACK", "BACK", CYAN)]
        self.draw_buttons()

    def draw_game(self) -> None:
        self.draw_header("LIVE SESSION / NEON PROTOCOL")
        # Board and a small floating status label.
        self.board.draw(self.screen, self.time)
        self.draw_food()
        if self.bonus_food:
            bx, by = self.board.cell_center(self.bonus_food)
            pulse = 1.0 + 0.12 * math.sin(self.time * 9)
            self.draw_orb((bx, by), round(13 * pulse), GOLD, self.time, special=True)
        self.draw_snake_on(self.board, self.snake, self.time)
        for particle in self.particles:
            particle.draw(self.screen)
        self.draw_side_panel()
        self.draw_footer()
        if self.flash > 0:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((60, 240, 220, round(22 * self.flash / 0.38)))
            self.screen.blit(overlay, (0, 0))
        if self.message_timer > 0:
            self.draw_toast()

    def draw_side_panel(self) -> None:
        x, y, w = 900, 145, 390
        # Score card.
        draw_panel(self.screen, pygame.Rect(x, y, w, 148), 18, (12, 29, 48), (39, 87, 105))
        draw_text(self.screen, self.fonts["small"], "CURRENT SCORE", MUTED, (x + 24, y + 20))
        draw_text(self.screen, self.fonts["big_number"], f"{self.score:04d}", CYAN_BRIGHT,
                  (x + 23, y + 51))
        draw_text(self.screen, self.fonts["tiny"], f"PERSONAL BEST  {self.best_score():04d}",
                  (150, 190, 210), (x + 25, y + 116))

        # Metrics.
        card_y = y + 168
        metrics = [("LEVEL", f"{self.level:02d}", PURPLE),
                   ("LENGTH", f"{len(self.snake):02d}", GREEN)]
        for i, (label, value, color) in enumerate(metrics):
            rx = x + i * 198
            draw_panel(self.screen, pygame.Rect(rx, card_y, 184, 104), 16)
            draw_text(self.screen, self.fonts["tiny"], label, MUTED, (rx + 18, card_y + 17))
            draw_text(self.screen, self.fonts["number"], value, color, (rx + 17, card_y + 43))

        # Objective / mode.
        obj_y = card_y + 124
        draw_panel(self.screen, pygame.Rect(x, obj_y, w, 130), 16)
        draw_text(self.screen, self.fonts["small"], "MISSION PARAMETERS", CYAN,
                  (x + 22, obj_y + 18))
        draw_text(self.screen, self.fonts["body"], self.mode, TEXT, (x + 22, obj_y + 49))
        if self.mode == "TIME ATTACK":
            color = GOLD if self.time_left <= 20 else TEXT
            draw_text(self.screen, self.fonts["heading"], f"{max(0, self.time_left):04.1f}s", color,
                      (x + w - 22, obj_y + 49), "topright")
            bar_ratio = clamp(self.time_left / 90, 0, 1)
            pygame.draw.rect(self.screen, (31, 52, 70), (x + 22, obj_y + 92, w - 44, 8), border_radius=4)
            pygame.draw.rect(self.screen, PURPLE, (x + 22, obj_y + 92, round((w - 44) * bar_ratio), 8),
                             border_radius=4)
        else:
            draw_text(self.screen, self.fonts["small"], "SURVIVE. GROW. SET A NEW RECORD.", MUTED,
                      (x + 22, obj_y + 83))

        # Controls card.
        tips_y = obj_y + 148
        draw_panel(self.screen, pygame.Rect(x, tips_y, w, 150), 16)
        draw_text(self.screen, self.fonts["small"], "QUICK CONTROLS", MUTED,
                  (x + 22, tips_y + 18))
        controls = [("MOVE", "W A S D  /  ARROWS"), ("PAUSE", "P  /  ESC"), ("DIFFICULTY", self.difficulty)]
        for i, (key, val) in enumerate(controls):
            yy = tips_y + 49 + i * 29
            draw_text(self.screen, self.fonts["tiny"], key, (115, 145, 169), (x + 22, yy))
            draw_text(self.screen, self.fonts["small"], val, TEXT, (x + w - 22, yy - 2), "topright")

    def draw_footer(self) -> None:
        draw_text(self.screen, self.fonts["tiny"], "COLLECT CYAN ORBS  +10", CYAN,
                  (80, 795))
        draw_text(self.screen, self.fonts["tiny"], "GOLD CORES  +30  •  LIMITED TIME", GOLD,
                  (285, 795))
        draw_text(self.screen, self.fonts["tiny"], "P / ESC  PAUSE", MUTED,
                  (WIDTH - 80, 795), "topright")

    def draw_food(self) -> None:
        center = self.board.cell_center(self.food)
        pulse = 1.0 + 0.11 * math.sin(self.time * 7.0)
        self.draw_orb(center, round(11 * pulse), (255, 104, 121), self.time)
        # Tiny leaf gives the fruit a recognizable silhouette.
        pygame.draw.ellipse(self.screen, GREEN,
                            (center[0] + 1, center[1] - 13, 8, 4))

    def draw_orb(self, center: tuple[int, int], radius: int,
                 color: tuple[int, int, int], tick: float, special: bool = False) -> None:
        x, y = center
        draw_glow(self.screen, center, radius, color, 85 if special else 60)
        pygame.draw.ellipse(self.screen, (3, 8, 15),
                            (x - radius, y + radius * 0.45, radius * 2, max(4, radius * 0.55)))
        pygame.draw.circle(self.screen, mix(color, (35, 44, 61), 0.36), (x + 1, y + 2), radius + 1)
        pygame.draw.circle(self.screen, color, (x, y), radius)
        pygame.draw.circle(self.screen, mix(color, (255, 255, 255), 0.68),
                           (x - radius * 0.28, y - radius * 0.32), max(2, radius // 3))
        if special:
            pygame.draw.circle(self.screen, (255, 248, 202), (x, y), radius + 3, width=1)

    def draw_snake_on(self, board: PerspectiveBoard, snake: list[tuple[int, int]], tick: float) -> None:
        if not snake:
            return
        centers = [board.cell_center(cell) for cell in snake]
        # Draw connectors first, making the body read as one continuous object.
        for i in range(len(centers) - 1, 0, -1):
            x1, y1 = centers[i]
            x2, y2 = centers[i - 1]
            row = snake[i][1]
            cw, ch = board.cell_size(row)
            width = max(8, round(min(cw, ch) * 0.62))
            base = mix((21, 111, 105), (30, 190, 156), 0.38)
            pygame.draw.line(self.screen, (3, 10, 19), (x1 + 2, y1 + 5), (x2 + 2, y2 + 5), width + 5)
            pygame.draw.line(self.screen, base, (x1, y1), (x2, y2), width)
            pygame.draw.line(self.screen, (78, 241, 190), (x1, y1 - 2), (x2, y2 - 2), max(2, width // 5))
        # Beveled spherical segments.
        for i in range(len(centers) - 1, -1, -1):
            x, y = centers[i]
            cw, ch = board.cell_size(snake[i][1])
            rx = max(5, round(min(cw * 0.43, ch * 0.45)))
            ry = max(6, round(ch * 0.40))
            if i == 0:
                outer = (35, 206, 160)
                inner = (101, 255, 203)
                pygame.draw.ellipse(self.screen, (2, 8, 15),
                                    (x - rx, y - ry + 5, rx * 2, ry * 2), 0)
                pygame.draw.ellipse(self.screen, (12, 83, 77),
                                    (x - rx - 1, y - ry - 1, rx * 2 + 2, ry * 2 + 2))
                pygame.draw.ellipse(self.screen, outer, (x - rx, y - ry, rx * 2, ry * 2))
                pygame.draw.ellipse(self.screen, inner,
                                    (x - rx * 0.70, y - ry * 0.73, rx * 1.40, ry * 1.12))
                pygame.draw.ellipse(self.screen, (194, 255, 231),
                                    (x - rx * 0.43, y - ry * 0.70, rx * 0.48, ry * 0.22))
                # Eyes are positioned toward the movement direction.
                dx, dy = self.direction
                vx, vy = board.point(snake[0][0] + 0.5 + dx * 0.45,
                                     snake[0][1] + 0.5 + dy * 0.45)
                fx, fy = vx - x, vy - y
                mag = max(1.0, math.hypot(fx, fy))
                fx, fy = fx / mag, fy / mag
                px, py = -fy, fx
                for side in (-1, 1):
                    ex = round(x + fx * rx * 0.23 + px * rx * 0.37 * side)
                    ey = round(y + fy * ry * 0.23 + py * ry * 0.37 * side)
                    pygame.draw.circle(self.screen, (234, 255, 248), (ex, ey), max(2, rx // 5))
                    pygame.draw.circle(self.screen, (4, 24, 35), (ex + round(fx), ey + round(fy)),
                                       max(1, rx // 9))
            else:
                shade = 0.12 if i % 2 else 0.0
                body_color = mix((35, 164, 132), (19, 113, 114), shade)
                pygame.draw.ellipse(self.screen, (2, 8, 15),
                                    (x - rx, y - ry + 5, rx * 2, ry * 2))
                pygame.draw.ellipse(self.screen, (13, 80, 77),
                                    (x - rx - 1, y - ry - 1, rx * 2 + 2, ry * 2 + 2))
                pygame.draw.ellipse(self.screen, body_color, (x - rx, y - ry, rx * 2, ry * 2))
                pygame.draw.ellipse(self.screen, mix(body_color, (129, 255, 204), 0.55),
                                    (x - rx * 0.66, y - ry * 0.68, rx * 1.32, ry * 0.90))
                pygame.draw.ellipse(self.screen, (173, 255, 219),
                                    (x - rx * 0.45, y - ry * 0.60, rx * 0.50, max(2, ry * 0.18)))

    def draw_toast(self) -> None:
        alpha = int(255 * min(1, self.message_timer / 0.3))
        width = min(560, self.fonts["small"].size(self.message)[0] + 56)
        rect = pygame.Rect((WIDTH - width) // 2, 112, width, 42)
        toast = pygame.Surface((width, 42), pygame.SRCALPHA)
        pygame.draw.rect(toast, (14, 52, 65, alpha), toast.get_rect(), border_radius=12)
        pygame.draw.rect(toast, (67, 193, 185, alpha), toast.get_rect(), width=1, border_radius=12)
        image = self.fonts["small"].render(self.message, True, TEXT)
        toast.blit(image, image.get_rect(center=(width // 2, 21)))
        self.screen.blit(toast, rect)

    def draw_overlay(self, title: str, subtitle: str, actions: list[Button]) -> None:
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((2, 7, 16, 190))
        self.screen.blit(veil, (0, 0))
        panel = pygame.Rect(430, 255, 500, 340)
        draw_panel(self.screen, panel, 24, (13, 27, 47), (50, 105, 124))
        draw_text(self.screen, self.fonts["title"], title, TEXT, (panel.centerx, panel.y + 62), "center")
        draw_text(self.screen, self.fonts["body"], subtitle, MUTED,
                  (panel.centerx, panel.y + 111), "center")
        self.buttons = actions
        self.draw_buttons()

    def draw_paused(self) -> None:
        self.draw_overlay("SESSION PAUSED", "Take a breath. The grid is waiting.", [
            Button(pygame.Rect(520, 410, 320, 56), "RESUME SESSION", "RESUME", CYAN, True),
            Button(pygame.Rect(520, 480, 320, 50), "RETURN TO MENU", "QUIT_MENU", PURPLE),
        ])

    def draw_game_over(self) -> None:
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((2, 7, 16, 205))
        self.screen.blit(veil, (0, 0))
        panel = pygame.Rect(405, 215, 550, 435)
        draw_panel(self.screen, panel, 24, (13, 27, 47), (92, 78, 105))
        draw_text(self.screen, self.fonts["small"], "RUN SUMMARY  /  SESSION COMPLETE", PURPLE,
                  (panel.centerx, panel.y + 42), "center")
        draw_text(self.screen, self.fonts["title"], self.game_over_reason, TEXT,
                  (panel.centerx, panel.y + 82), "center")
        draw_text(self.screen, self.fonts["big_number"], f"{self.last_score:04d}", CYAN_BRIGHT,
                  (panel.centerx, panel.y + 158), "center")
        draw_text(self.screen, self.fonts["small"], "FINAL SCORE", MUTED,
                  (panel.centerx, panel.y + 207), "center")
        best = self.best_score()
        draw_text(self.screen, self.fonts["body"], f"PERSONAL BEST  {best:04d}     •     LEVEL REACHED  {self.level}",
                  TEXT, (panel.centerx, panel.y + 250), "center")
        self.buttons = [
            Button(pygame.Rect(panel.x + 44, panel.bottom - 82, 220, 54), "PLAY AGAIN", "RESTART", CYAN, True),
            Button(pygame.Rect(panel.x + 286, panel.bottom - 82, 220, 54), "MAIN MENU", "QUIT_MENU", PURPLE),
        ]
        self.draw_buttons()

    # --------------------------------- loop ---------------------------------
    def run(self) -> None:
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            self.time += dt
            self.mouse = pygame.mouse.get_pos()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_F11:
                        pygame.display.toggle_fullscreen()
                    elif event.key == pygame.K_F4 and (pygame.key.get_mods() & pygame.KMOD_ALT):
                        self.running = False
                    else:
                        self.handle_key(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(event.pos)
                elif event.type == pygame.VIDEORESIZE:
                    # Keep the logical layout stable while allowing window resizing.
                    pass

            self.update_game(dt)
            self.draw_background(dt)
            if self.state == "MENU":
                self.draw_menu()
            elif self.state == "SETTINGS":
                self.draw_settings()
            elif self.state == "HELP":
                self.draw_help()
            elif self.state in ("PLAYING", "PAUSED", "GAME_OVER"):
                self.draw_game()
                if self.state == "PAUSED":
                    self.draw_paused()
                elif self.state == "GAME_OVER":
                    self.draw_game_over()
            pygame.display.flip()

        pygame.quit()
        sys.exit(0)


def main() -> None:
    try:
        CyberSerpent().run()
    except pygame.error as exc:
        print(f"Pygame could not start: {exc}", file=sys.stderr)
        print("Try: pip install --upgrade pygame", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
