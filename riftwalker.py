"""RIFTWALKER: a procedural, first-person survival game for your terminal.

Run: python riftwalker.py
Keys: W/S move | A/D or arrows turn | Space fire | R restart | Q quit
Try:  python riftwalker.py --seed 42
"""

import argparse
import math
import os
import random
import shutil
import sys
import time
from collections import deque
from dataclasses import dataclass

SIZE = 23
FOV = math.radians(68)
RESET = "\033[0m"


def make_maze(seed):
    rng = random.Random(seed)
    maze = [["#"] * SIZE for _ in range(SIZE)]
    start = (1, 1)
    maze[1][1] = "."
    stack = [start]
    visited = {start}
    directions = ((0, 2), (0, -2), (2, 0), (-2, 0))

    while stack:
        x, y = stack[-1]
        choices = [(x + dx, y + dy) for dx, dy in directions
                   if 1 <= x + dx < SIZE - 1 and 1 <= y + dy < SIZE - 1
                   and (x + dx, y + dy) not in visited]
        if not choices:
            stack.pop()
            continue
        nx, ny = rng.choice(choices)
        maze[(y + ny) // 2][(x + nx) // 2] = "."
        maze[ny][nx] = "."
        visited.add((nx, ny))
        stack.append((nx, ny))

    for y in range(1, SIZE - 1):
        for x in range(1, SIZE - 1):
            if maze[y][x] != "#":
                continue
            joins_rooms = ((maze[y][x - 1] == maze[y][x + 1] == ".")
                           or (maze[y - 1][x] == maze[y + 1][x] == "."))
            if joins_rooms and rng.random() < 0.07:
                maze[y][x] = "."

    return ["".join(row) for row in maze]


def distances_from(maze, start):
    distances = {start: 0}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if maze[ny][nx] == "." and (nx, ny) not in distances:
                distances[(nx, ny)] = distances[(x, y)] + 1
                queue.append((nx, ny))
    return distances


@dataclass
class Drone:
    x: float
    y: float
    hp: int = 2
    move_timer: float = 0.3
    attack_timer: float = 0.6


class Game:
    def __init__(self, seed=None):
        self.seed = seed if seed is not None else random.randrange(1 << 30)
        self.rng = random.Random(self.seed)
        self.maze = make_maze(self.seed)
        origin = (1, 1)
        paths = distances_from(self.maze, origin)
        self.goal = max(paths, key=paths.get)
        goal_path = distances_from(self.maze, self.goal)
        first_step = next(cell for cell, distance in paths.items()
                          if distance == 1 and goal_path[cell] == paths[self.goal] - 1)
        self.x, self.y = 1.5, 1.5
        self.angle = math.atan2(first_step[1] - 1, first_step[0] - 1)
        self.health = 100
        self.kills = 0
        self.cooldown = 0.0
        self.ended = ""

        spawn_cells = [cell for cell, distance in paths.items()
                       if distance >= 9 and cell != self.goal]
        self.rng.shuffle(spawn_cells)
        self.drones = [Drone(x + 0.5, y + 0.5, move_timer=self.rng.random())
                       for x, y in spawn_cells[:7]]

    def walkable(self, x, y):
        return self.maze[int(y)][int(x)] == "."

    def move(self, distance):
        dx, dy = math.cos(self.angle) * distance, math.sin(self.angle) * distance
        if self.walkable(self.x + dx + math.copysign(0.16, dx), self.y):
            self.x += dx
        if self.walkable(self.x, self.y + dy + math.copysign(0.16, dy)):
            self.y += dy

    def shoot(self):
        if self.cooldown > 0:
            return
        self.cooldown = 0.24
        direction_x, direction_y = math.cos(self.angle), math.sin(self.angle)
        target = None
        best_distance = 9.0
        for drone in self.drones:
            dx, dy = drone.x - self.x, drone.y - self.y
            forward = dx * direction_x + dy * direction_y
            side = abs(dx * direction_y - dy * direction_x)
            if 0.25 < forward < best_distance and side < 0.32 + forward * 0.025:
                if self.line_clear(self.x, self.y, drone.x, drone.y):
                    target, best_distance = drone, forward
        if target is not None:
            target.hp -= 1
            if target.hp <= 0:
                self.drones.remove(target)
                self.kills += 1

    def line_clear(self, x0, y0, x1, y1):
        dx, dy = x1 - x0, y1 - y0
        distance = math.hypot(dx, dy)
        steps = max(1, int(distance / 0.06))
        for step in range(1, steps):
            point_x = x0 + dx * step / steps
            point_y = y0 + dy * step / steps
            if not self.walkable(point_x, point_y):
                return False
        return True

    def update_drones(self, delta):
        player_cell = (int(self.x), int(self.y))
        distances = distances_from(self.maze, player_cell)
        occupied = {(int(drone.x), int(drone.y)) for drone in self.drones}

        for drone in self.drones:
            dx, dy = drone.x - self.x, drone.y - self.y
            distance = math.hypot(dx, dy)
            drone.attack_timer -= delta
            if distance < 1.25 and self.line_clear(drone.x, drone.y, self.x, self.y):
                if drone.attack_timer <= 0:
                    self.health = max(0, self.health - 12)
                    drone.attack_timer = 0.85
                    if self.health == 0:
                        self.ended = "SIGNAL LOST"
                continue

            drone.move_timer -= delta
            if drone.move_timer > 0:
                continue
            drone.move_timer = 0.52
            cell = (int(drone.x), int(drone.y))
            neighbors = [(cell[0] + ox, cell[1] + oy)
                         for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            choices = [point for point in neighbors
                       if point in distances and point != player_cell
                       and point not in occupied]
            if choices:
                next_cell = min(choices, key=lambda point: distances[point])
                occupied.discard(cell)
                occupied.add(next_cell)
                drone.x, drone.y = next_cell[0] + 0.5, next_cell[1] + 0.5

    def update(self, key, delta):
        if self.ended:
            return
        if key in ("a", "left"):
            self.angle -= 0.16
        elif key in ("d", "right"):
            self.angle += 0.16
        elif key in ("w", "up"):
            self.move(0.22)
        elif key in ("s", "down"):
            self.move(-0.22)
        elif key == " ":
            self.shoot()

        self.cooldown = max(0.0, self.cooldown - delta)
        self.update_drones(delta)
        if (int(self.x), int(self.y)) == self.goal:
            self.ended = "YOU FOUND THE SIGNAL"

    def frame(self, width, height, color=True):
        screen = [[(" ", "39") for _ in range(width)] for _ in range(height)]
        depth = [float("inf")] * width
        middle = height // 2
        plane_scale = math.tan(FOV / 2)

        for column in range(width):
            camera = 2 * column / width - 1
            ray_x = math.cos(self.angle) - math.sin(self.angle) * plane_scale * camera
            ray_y = math.sin(self.angle) + math.cos(self.angle) * plane_scale * camera
            map_x, map_y = int(self.x), int(self.y)
            delta_x = abs(1 / ray_x) if ray_x else float("inf")
            delta_y = abs(1 / ray_y) if ray_y else float("inf")
            step_x = 1 if ray_x > 0 else -1
            step_y = 1 if ray_y > 0 else -1
            side_x = ((map_x + 1 - self.x) if ray_x > 0 else (self.x - map_x)) * delta_x
            side_y = ((map_y + 1 - self.y) if ray_y > 0 else (self.y - map_y)) * delta_y
            side = 0

            for _ in range(SIZE * 2):
                if side_x < side_y:
                    side_x += delta_x
                    map_x += step_x
                    side = 0
                else:
                    side_y += delta_y
                    map_y += step_y
                    side = 1
                if self.maze[map_y][map_x] == "#":
                    break

            distance = max(0.12, (side_x - delta_x) if side == 0 else (side_y - delta_y))
            depth[column] = distance
            wall_height = min(height * 3, int(height / distance))
            top = max(0, middle - wall_height // 2)
            bottom = min(height - 1, middle + wall_height // 2)
            shade = "51" if distance < 2 else "45" if distance < 4 else "39" if distance < 7 else "24"
            if side:
                shade = "45" if distance < 2 else "39" if distance < 4 else "24"

            for row in range(top, bottom + 1):
                texture = "#" if distance < 2 else "X" if distance < 4 else "x" if distance < 7 else "."
                screen[row][column] = (texture, shade)
            for row in range(bottom + 1, height):
                floor_depth = height / max(1, 2 * row - height)
                if floor_depth < 12 and (column + row * 3) % max(2, int(floor_depth * 2)) == 0:
                    screen[row][column] = (".", "30" if floor_depth > 6 else "37")

        sprites = [(math.hypot(self.goal[0] + 0.5 - self.x,
                               self.goal[1] + 0.5 - self.y),
                    self.goal[0] + 0.5, self.goal[1] + 0.5, "O", "46")]
        sprites.extend((math.hypot(drone.x - self.x, drone.y - self.y),
                        drone.x, drone.y, "D", "196") for drone in self.drones)
        for distance, sx, sy, glyph, shade in sorted(sprites, reverse=True):
            relative = (math.atan2(sy - self.y, sx - self.x) - self.angle + math.pi) % (2 * math.pi) - math.pi
            if abs(relative) >= FOV / 2 or distance < 0.1:
                continue
            column = int(width * (0.5 + math.tan(relative) / (2 * plane_scale)))
            if not 0 <= column < width or distance >= depth[column]:
                continue
            row = max(1, middle - max(1, int(height / distance * 0.13)))
            screen[row][column] = (glyph, shade)

        self.draw_map(screen)
        lines = []
        for row in screen:
            output, current = [], None
            for glyph, shade in row:
                if color and shade != current:
                    output.append(f"\033[38;5;{shade}m")
                    current = shade
                output.append(glyph)
            if color:
                output.append(RESET)
            lines.append("".join(output))
        return lines

    def draw_map(self, screen):
        center_x, center_y = int(self.x), int(self.y)
        for screen_y, y in enumerate(range(center_y - 4, center_y + 5)):
            for screen_x, x in enumerate(range(center_x - 4, center_x + 5)):
                if not (0 <= x < SIZE and 0 <= y < SIZE):
                    glyph, shade = " ", "39"
                elif (x, y) == (center_x, center_y):
                    glyph, shade = "@", "51"
                elif (x, y) == self.goal:
                    glyph, shade = "O", "46"
                elif any(int(drone.x) == x and int(drone.y) == y for drone in self.drones):
                    glyph, shade = "D", "196"
                elif self.maze[y][x] == "#":
                    glyph, shade = "#", "39"
                else:
                    glyph, shade = ".", "30"
                if screen_y < len(screen) and screen_x < len(screen[0]):
                    screen[screen_y][screen_x] = (glyph, shade)

    def render(self, width=100, height=22, color=True):
        view_height = max(10, height - 4)
        health_bar = "#" * max(0, self.health // 10) + "-" * (10 - self.health // 10)
        title = f"R I F T W A L K E R   |   SEED {self.seed}"
        status = f"HP [{health_bar}] {self.health:3d}    DRONES {len(self.drones)}    KILLS {self.kills}"
        if self.ended:
            status = self.ended + "   |   R restart   Q quit"
        lines = [title.center(width), status.center(width), ""]
        lines.extend(self.frame(width, view_height, color))
        lines.append("W/S move   A/D or arrows turn   SPACE fire   reach O   R restart   Q quit".center(width))
        return "\n".join(lines)


class Keyboard:
    def __enter__(self):
        self.saved = None
        if os.name != "nt" and sys.stdin.isatty():
            import termios
            import tty
            self.saved = termios.tcgetattr(sys.stdin.fileno())
            tty.setcbreak(sys.stdin.fileno())
        return self

    def read(self):
        if not sys.stdin.isatty():
            return ""
        if os.name == "nt":
            import msvcrt
            if not msvcrt.kbhit():
                return ""
            key = msvcrt.getwch()
            if key in ("\x00", "\xe0"):
                return {"H": "up", "P": "down", "K": "left", "M": "right"}.get(msvcrt.getwch(), "")
            return key.lower()
        import select
        if not select.select([sys.stdin], [], [], 0)[0]:
            return ""
        key = os.read(sys.stdin.fileno(), 1).decode("utf-8", errors="ignore").lower()
        if key == "\x1b":
            sequence = ""
            for _ in range(2):
                if not select.select([sys.stdin], [], [], 0.015)[0]:
                    break
                sequence += os.read(sys.stdin.fileno(), 1).decode("ascii", errors="ignore")
            return {"[A": "up", "[B": "down", "[C": "right", "[D": "left"}.get(sequence, "")
        return key

    def __exit__(self, *_):
        if self.saved is not None:
            import termios
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, self.saved)


def enable_ansi():
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.windll.kernel32
        kernel.GetStdHandle.restype = wintypes.HANDLE
        kernel.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        handle, mode = kernel.GetStdHandle(-11), wintypes.DWORD()
        if kernel.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel.SetConsoleMode(handle, mode.value | 0x0004)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, help="replay a maze with the same seed")
    parser.add_argument("--snapshot", action="store_true", help="print one still frame")
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args()
    game = Game(args.seed)

    if args.snapshot or not sys.stdout.isatty():
        print(game.render(color=False))
        return

    enable_ansi()
    color = not args.no_color and "NO_COLOR" not in os.environ
    sys.stdout.write("\033[?1049h\033[?25l\033[2J")
    try:
        with Keyboard() as keyboard:
            last = time.perf_counter()
            while True:
                started = time.perf_counter()
                delta = min(started - last, 0.15)
                last = started
                key = keyboard.read()
                if key == "q":
                    break
                if key == "r":
                    game = Game()
                else:
                    game.update(key, delta)
                size = shutil.get_terminal_size((100, 30))
                width = max(50, min(size.columns - 1, 120))
                height = max(18, min(size.lines - 1, 36))
                output = game.render(width, height, color)
                sys.stdout.write("\033[H" + output.replace("\n", "\033[K\n") + "\033[K")
                sys.stdout.flush()
                time.sleep(max(0, 1 / 20 - (time.perf_counter() - started)))
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\033[0m\033[?25h\033[?1049l")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
