"""NEON ORBIT: a 3D terminal light show. Standard library only.

Run: python testing.py --theme neon
Keys: WASD/arrows rotate | Space pause | 1-3 shape | T palette | +/- speed
      Z/X zoom | E effect | B stars | R randomize | 0 reset | H help | Q quit
Export a still: python testing.py --snapshot --no-color > frame.txt
"""

import argparse
import colorsys
import math
import os
import random
import shutil
import sys
import time 
from functools import lru_cache
from dataclasses import dataclass

TAU = math.tau
SHADES = ".,:;irsXA253hMHGS#9B&@"
THEMES = ("neon", "aurora", "inferno", "chrome")
SHAPES = ("orbit", "sphere", "ripple")
EFFECTS = ("solid", "wire", "pulse")
RESET = "\033[0m"


@lru_cache(maxsize=6)
def surface(detail=1, shape="orbit"):
    """Cache the mesh and normals, leaving only rotation for each frame."""
    points = []
    for i in range(112 * detail):
        u = i * TAU / (112 * detail)
        cu, su = math.cos(u), math.sin(u)
        for j in range(48 * detail):
            v = j * TAU / (48 * detail)
            cv, sv = math.cos(v), math.sin(v)
            ring = 1.15 + 0.47 * cv
            if shape == "sphere":
                latitude = v / 2 - math.pi / 2
                cl, sl = math.cos(latitude), math.sin(latitude)
                points.append((1.45 * cl * cu, 1.45 * cl * su, 1.45 * sl,
                               cl * cu, cl * su, sl, u, v))
            elif shape == "ripple":
                radius = 1.1 + 0.3 * math.cos(3 * u)
                ring = radius + 0.3 * cv
                points.append((ring * cu, ring * su, 0.3 * sv + 0.35 * math.sin(3 * u),
                               cv * cu, cv * su, sv, u, v))
            else:
                points.append((ring * cu, ring * su, 0.47 * sv,
                               cv * cu, cv * su, sv, u, v))
    return points


def palette(hue, light, theme):
    if theme == "aurora":
        hue = 0.38 + 0.23 * (0.5 + 0.5 * math.sin(hue * TAU))
    elif theme == "inferno":
        hue = 0.94 + 0.21 * (0.5 + 0.5 * math.sin(hue * TAU))
    saturation = (0.12 if theme == "chrome" else 0.78)
    saturation *= 1 - max(0, light - 0.65) * 1.8
    rgb = colorsys.hsv_to_rgb(hue % 1, max(0, saturation), min(1, light))
    return tuple(min(255, round(channel * 63) * 4) for channel in rgb)


def render(width, height, angle_x, angle_y, *, phase=0.0, theme="neon", color=True,
           shape="orbit", zoom=1.0, effect="solid", stars=True, detail=2):
    """Render one depth-tested frame; preserves the original four arguments."""
    if width < 1 or height < 1:
        return ""
    pixels = [" "] * (width * height)
    colors = [None] * (width * height)
    depth = [0.0] * (width * height)
    focal = min(width * 0.91, height * 1.9) * zoom
    sx, cx = math.sin(angle_x), math.cos(angle_x)
    sy, cy = math.sin(angle_y), math.cos(angle_y)   
    roll = 0.22 * math.sin(phase * 0.3)
    sr, cr = math.sin(roll), math.cos(roll)

    # Fixed star positions with smooth twinkling, rather than random flicker.
    for i in range(max(1, width * height // 65) if stars else 0):
        seed = ((i + 1) * 2654435761) & 0xffffffff
        seed = ((seed ^ (seed >> 16)) * 2246822519) & 0xffffffff
        x, y = seed % width, (seed >> 16) % height
        twinkle = 0.5 + 0.5 * math.sin(phase * 0.8 + i * 2.7)
        idx = y * width + x
        pixels[idx] = "+" if twinkle > 0.96 else "."
        colors[idx] = (28 + int(twinkle * 35), 45 + int(twinkle * 40), 72 + int(twinkle * 55))

    for x, y, z, nx, ny, nz, u, v in surface(detail, shape):
        if effect == "wire" and abs(math.sin(u * 6)) > 0.09 and abs(math.sin(v * 4)) > 0.10:
            continue
        if effect == "pulse":
            pulse = 1 + 0.12 * math.sin(phase * 3 + u * 4 + v * 2)
            x, y, z = x * pulse, y * pulse, z * pulse
        ry, rz = y * cx - z * sx, y * sx + z * cx
        rx, rz = x * cy + rz * sy, -x * sy + rz * cy
        rx, ry = rx * cr - ry * sr, rx * sr + ry * cr
        nny, nnz = ny * cx - nz * sx, ny * sx + nz * cx
        nnx, nnz = nx * cy + nnz * sy, -nx * sy + nnz * cy
        nnx, nny = nnx * cr - nny * sr, nnx * sr + nny * cr
        inv_z = 1 / (rz + 4.4)
        px = int(width / 2 + focal * rx * inv_z)
        py = int(height / 2 - focal * ry * inv_z * 0.48)
        if not (0 <= px < width and 0 <= py < height):
            continue
        idx = py * width + px
        if inv_z <= depth[idx]:
            continue
        depth[idx] = inv_z
        diffuse = max(0, nnx * -0.35 + nny * 0.45 - nnz * 0.82)
        specular = max(0, nnx * -0.18 + nny * 0.24 - nnz * 0.954) ** 24
        rim = (1 - abs(nnz)) ** 3
        stripe = (0.5 + 0.5 * math.sin(u * 8 + v * 3 - phase * 2)) ** 8
        light = min(1, 0.13 + diffuse * 0.57 + specular * 0.65 + rim * 0.2 + stripe * 0.1)
        pixels[idx] = SHADES[min(len(SHADES) - 1, int(light * (len(SHADES) - 1)))]
        colors[idx] = palette(u / TAU + v / TAU * 0.2 + phase * 0.055, light, theme)

    lines = []
    for y in range(height):
        line, active = [], None
        for idx in range(y * width, (y + 1) * width):
            rgb = colors[idx]
            if color and rgb != active:
                line.append(RESET if rgb is None else f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m")
                active = rgb
            line.append(pixels[idx])
        lines.append("".join(line) + (RESET if color else ""))
    return "\n".join(lines)


@dataclass
class Scene:
    theme: str = "neon"
    shape: str = "orbit"
    effect: str = "solid"
    speed: float = 1.0
    zoom: float = 1.0
    paused: bool = False
    stars: bool = True
    help: bool = True
    angle_x: float = 0.65
    angle_y: float = 0.4
    phase: float = 0.0

    def handle(self, key):
        """Apply one input without touching the terminal; return False to quit."""
        if key in ("q", "\x1b"):
            return False
        if key == " ":
            self.paused = not self.paused
        elif key == "t":
            self.theme = THEMES[(THEMES.index(self.theme) + 1) % len(THEMES)]
        elif key in ("+", "=", "-"):
            self.speed = min(4.0, max(0.1, round(self.speed + (0.1 if key != "-" else -0.1), 2)))
        elif key in ("1", "2", "3"):
            self.shape = SHAPES[int(key) - 1]
        elif key in ("w", "up", "s", "down"):
            self.angle_x += -0.15 if key in ("w", "up") else 0.15
        elif key in ("a", "left", "d", "right"):
            self.angle_y += -0.15 if key in ("a", "left") else 0.15
        elif key in ("z", "x"):
            self.zoom = min(1.8, max(0.5, round(self.zoom + (0.1 if key == "z" else -0.1), 2)))
        elif key == "e":
            self.effect = EFFECTS[(EFFECTS.index(self.effect) + 1) % len(EFFECTS)]
        elif key == "b":
            self.stars = not self.stars
        elif key == "h":
            self.help = not self.help
        elif key == "r":
            self.theme, self.shape, self.effect = random.choice(THEMES), random.choice(SHAPES), random.choice(EFFECTS)
            self.angle_x, self.angle_y = random.random() * TAU, random.random() * TAU
        elif key == "0":
            self.__dict__.update(Scene().__dict__)
        return True

    def advance(self, delta):
        if not self.paused:
            step = delta * self.speed
            self.phase += step
            self.angle_x += step * 0.58
            self.angle_y += step * 0.32

    def frame(self, width, height, color=True, detail=2):
        return render(width, height, self.angle_x, self.angle_y, phase=self.phase,
                      theme=self.theme, color=color, shape=self.shape, zoom=self.zoom,
                      effect=self.effect, stars=self.stars, detail=detail)


class Keyboard:
    """Nonblocking Windows/POSIX keys, restoring terminal settings on exit."""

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
            if sequence:
                return {"[A": "up", "[B": "down", "[C": "right", "[D": "left",
                        "OA": "up", "OB": "down", "OC": "right", "OD": "left"}.get(sequence, "")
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
    parser.add_argument("--theme", choices=THEMES, default="neon")
    parser.add_argument("--shape", choices=SHAPES, default="orbit")
    parser.add_argument("--effect", choices=EFFECTS, default="solid")
    parser.add_argument("--zoom", type=float, default=1.0, help="0.5 to 1.8")
    parser.add_argument("--detail", type=int, choices=(1, 2), default=2, help="1 is faster; 2 is smoother")
    parser.add_argument("--no-stars", action="store_true")
    parser.add_argument("--fps", type=int, choices=range(1, 61), metavar="1..60", default=30)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--no-color", action="store_true")
    parser.add_argument("--snapshot", action="store_true")
    parser.add_argument("--frames", type=int, default=0, help="stop after N frames; 0 = unlimited")
    args = parser.parse_args()
    if not math.isfinite(args.speed) or args.speed <= 0:
        parser.error("--speed must be a finite positive number")
    if args.frames < 0:
        parser.error("--frames must be zero or positive")
    if not math.isfinite(args.zoom) or not 0.5 <= args.zoom <= 1.8:
        parser.error("--zoom must be between 0.5 and 1.8")
    scene = Scene(theme=args.theme, shape=args.shape, effect=args.effect,
                  speed=min(4, max(0.1, args.speed)), zoom=args.zoom, stars=not args.no_stars)
    is_terminal = sys.stdout.isatty()
    colored = is_terminal and not args.no_color and "NO_COLOR" not in os.environ
    if args.snapshot or not is_terminal:
        size = shutil.get_terminal_size((100, 32))
        print(scene.frame(max(1, min(size.columns - 1, 200)), max(1, min(size.lines - 7, 65)), colored, args.detail))
        return

    enable_ansi()
    count, previous_size, measured_fps = 0, None, float(args.fps)
    last = time.perf_counter()
    sys.stdout.write("\033[?1049h\033[?25l\033[2J")
    try:
        with Keyboard() as keyboard:
            while not args.frames or count < args.frames:
                started = time.perf_counter()
                delta, last = min(started - last, 0.15), started
                key = keyboard.read()
                if not scene.handle(key):
                    break
                scene.advance(delta)
                size = shutil.get_terminal_size((100, 32))
                width = max(1, min(size.columns - 1, 200))
                height = max(1, min(size.lines - 7, 65))
                if size != previous_size:
                    sys.stdout.write("\033[2J")
                    previous_size = size
                frame = scene.frame(width, height, colored, args.detail)
                title = "N E O N   O R B I T".center(width)
                status = (f"{scene.shape.upper()} | {scene.theme.upper()} | {scene.effect.upper()} | "
                          f"{scene.speed:.1f}x | zoom {scene.zoom:.1f} | "
                          f"{'PAUSED' if scene.paused else 'LIVE'} | {measured_fps:.0f} fps")
                controls = (["WASD/arrows rotate   SPACE pause   1/2/3 shape",
                             "T theme   E effect   Z/X zoom   +/- speed",
                             "B stars   R randomize   0 reset   H help   Q exit"]
                            if scene.help else ["H show controls   Q exit", "", ""])
                tint = "\033[38;2;110;231;225m" if colored else ""
                reset = RESET if colored else ""
                # Keep the HUD inside the viewport even in a very short terminal.
                rows = [f"{tint}{title[:width]}{reset}"] + frame.split("\n")
                rows += [f"{tint}{status.center(width)[:width]}{reset}"]
                rows += [line.center(width)[:width] for line in controls]
                visible_rows = max(1, size.lines - 1)
                sys.stdout.write("\033[H" + "\033[K\n".join(rows[:visible_rows]) + "\033[K")
                sys.stdout.flush()
                count += 1
                time.sleep(max(0, 1 / args.fps - (time.perf_counter() - started)))
                elapsed = time.perf_counter() - started
                measured_fps = measured_fps * 0.9 + 0.1 / max(elapsed, 0.000001)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\033[0m\033[?25h\033[?1049l")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
