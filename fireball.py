"""
fireball.py - IT360 Final Project
Fireball particle system in a resizable box (Python + OpenGL + GLFW)

Built on top of Homework 3 (fps.py): force-based particles + spatial grid.

Added:
Fireballs are emitters that spawn short-lived fire particles

Fire particles feel forces: buoyancy (heat rises), drag, turbulence,
    and a separation force from their neighbors (from Homework 3)
Particles share heat with neighbors and cool down over time
    (color goes yellow -> red as it cools, then fades out)
Walls can be dragged with the mouse or squeezed with the arrow keys,
    forcing particles and fireballs to interact more (or less)
Fireballs bounce off each other and explode into a burst of particles

Controls:
  Left-drag a wall to move that wall
  UP / DOWN arrows shrink / grow the whole box
  F to spawn a fireball at a random spot
  C to clear all fire particles
  R toreset everything
  ESC to quit

FPS, particle count, and fireball count show in the window title.
"""

import glfw
import math
import random
from OpenGL.GL import *

# Setup for the window
WIDTH = 800
HEIGHT = 600

# Particles
MAX_PARTICLES = 1500          # hard cap so pure Python stays smooth
EMIT_PER_SEC = 220            # particles each fireball emits per second
PARTICLE_SIZE = 4.0           # point size in pixels
LIFE_MIN = 0.6                # seconds
LIFE_MAX = 1.3

# Forces
BUOYANCY = 160.0              # upward push, scaled by temperature (heat rises)
DRAG = 1.6                    # the force that moves the fire particles opposite of where the fireball is moving
TURBULENCE = 90.0             # random jitter so the flame flickers
SEPARATION = 900.0            # push apart when two particles get too close
INTERACT_RADIUS = 8.0         # how close counts as "touching"
HEAT_SHARE = 2.5              # how fast neighbors even out their temperature
COOL_RATE = 0.65              # how fast a particle cools on its own
RESTITUTION = 0.6             # bounciness of particles off walls

# Fireballs, these were originally my particles in homework3
FIREBALL_RADIUS = 14
FIREBALL_SPEED = 170.0
EXPLOSION_PARTICLES = 120 #additional things to make the fireballs look more like fireballs

# Walls
MIN_GAP = 2 * FIREBALL_RADIUS + 20   # smallest the box is allowed to get
GRAB_DISTANCE = 12                   # how close the mouse must be to grab a wall
KEY_STEP = 20                        # pixels per arrow-key press

# Spatial grid also elabaroted on from the homework3 assignment
CELL_SIZE = INTERACT_RADIUS

# State
walls = {}            # left, right, bottom, top position
fireballs = []        # each: [x, y, vx, vy, emit_accumulator]
particles = []        # each: [x, y, vx, vy, age, life, temp]

dragging = None       # which wall is being dragged, or None
paused = False

# Stats
last_stat_time = 0.0
frame_count = 0


def reset():
    global walls, fireballs, particles
    walls = {"left": 60.0, "right": WIDTH - 60.0,
             "bottom": 60.0, "top": HEIGHT - 60.0}
    fireballs = []
    particles = []
    spawn_fireball(WIDTH * 0.35, HEIGHT * 0.5)
    spawn_fireball(WIDTH * 0.65, HEIGHT * 0.5)


def spawn_fireball(x, y):
    angle = random.uniform(0, 2 * math.pi)
    fireballs.append([x, y,
                      FIREBALL_SPEED * math.cos(angle),
                      FIREBALL_SPEED * math.sin(angle),
                      0.0])


def spawn_particle(x, y, vx, vy, temp=1.0):
    if len(particles) >= MAX_PARTICLES:
        return
    life = random.uniform(LIFE_MIN, LIFE_MAX)
    particles.append([x, y, vx, vy, 0.0, life, temp])


def spawn_explosion(x, y):
    for _ in range(EXPLOSION_PARTICLES):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(150, 380)
        spawn_particle(x, y, speed * math.cos(angle), speed * math.sin(angle), 1.0)


#Helpers
def limit_vector(x, y, maximum):
    magnitude = math.sqrt(x * x + y * y)
    if magnitude > maximum:
        x = maximum * x / magnitude
        y = maximum * y / magnitude
    return x, y


def build_grid():
    # Same idea as homework3 bucket particles by cell so each one only
    # checks its 3x3 neighborhood instead of every other particle
    grid = {}
    for i, p in enumerate(particles):
        cell = (int(p[0] // CELL_SIZE), int(p[1] // CELL_SIZE))
        if cell not in grid:
            grid[cell] = []
        grid[cell].append(i)
    return grid


def temp_to_color(temp, fade):
    # temp 1.0 = hot (yellow), 0.0 = cool (red). fade = how much life is left
    r = 1.0
    g = 0.2 + 0.7 * temp
    b = 0.1 * temp
    alpha = max(0.0, fade) * temp
    return r, g, b, alpha


# Simulation

def update_fireballs(dt):
    left, right = walls["left"], walls["right"]
    bottom, top = walls["bottom"], walls["top"]
    r = FIREBALL_RADIUS

    for fb in fireballs:
        fb[0] += fb[2] * dt
        fb[1] += fb[3] * dt

        # Bounce off the walls (and get shoved along if a wall closes in)
        if fb[0] < left + r:
            fb[0] = left + r
            fb[2] = abs(fb[2])
        elif fb[0] > right - r:
            fb[0] = right - r
            fb[2] = -abs(fb[2])
        if fb[1] < bottom + r:
            fb[1] = bottom + r
            fb[3] = abs(fb[3])
        elif fb[1] > top - r:
            fb[1] = top - r
            fb[3] = -abs(fb[3])

        # Emit fire particles at a steady rate
        fb[4] += EMIT_PER_SEC * dt
        while fb[4] >= 1.0:
            fb[4] -= 1.0
            a = random.uniform(0, 2 * math.pi)
            d = random.uniform(0, r)
            spawn_particle(fb[0] + d * math.cos(a), fb[1] + d * math.sin(a),
                           fb[2] * 0.3 + random.uniform(-40, 40),
                           fb[3] * 0.3 + random.uniform(-40, 40),
                           random.uniform(0.85, 1.0))

    # Fireball vs fireball: elastic bounce (equal mass) + explosion
    for i in range(len(fireballs)):
        for j in range(i + 1, len(fireballs)):
            a, b = fireballs[i], fireballs[j]
            dx, dy = b[0] - a[0], b[1] - a[1]
            dist = math.sqrt(dx * dx + dy * dy)
            if dist == 0 or dist >= 2 * r:
                continue

            nx, ny = dx / dist, dy / dist

            # Push them apart so they don't overlap
            overlap = 2 * r - dist
            a[0] -= nx * overlap / 2
            a[1] -= ny * overlap / 2
            b[0] += nx * overlap / 2
            b[1] += ny * overlap / 2

            # Only bounce if they're moving toward each other
            rel = (a[2] - b[2]) * nx + (a[3] - b[3]) * ny
            if rel > 0:
                a[2] -= rel * nx
                a[3] -= rel * ny
                b[2] += rel * nx
                b[3] += rel * ny

                # They only explode on the frame they hit, after the bounce
                # they're moving apart so this won't fire again right away
                spawn_explosion((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def update_particles(dt):
    global particles
    grid = build_grid()
    left, right = walls["left"], walls["right"]
    bottom, top = walls["bottom"], walls["top"]

    new_state = []
    for i, p in enumerate(particles):
        x, y, vx, vy, age, life, temp = p

        fx = -DRAG * vx + random.uniform(-TURBULENCE, TURBULENCE)
        fy = -DRAG * vy + random.uniform(-TURBULENCE, TURBULENCE) + BUOYANCY * temp

        # Neighbors: separation force + heat sharing, built on the grid from homework3
        cx, cy = int(x // CELL_SIZE), int(y // CELL_SIZE)
        temp_sum = 0.0
        count = 0
        for gx in range(cx - 1, cx + 2):
            for gy in range(cy - 1, cy + 2):
                cell = grid.get((gx, gy))
                if not cell:
                    continue
                for j in cell:
                    if i == j:
                        continue
                    q = particles[j]
                    dx = x - q[0]
                    dy = y - q[1]
                    dist = math.sqrt(dx * dx + dy * dy)
                    if 0 < dist < INTERACT_RADIUS:
                        push = SEPARATION * (INTERACT_RADIUS - dist) / INTERACT_RADIUS
                        fx += push * dx / dist
                        fy += push * dy / dist
                        temp_sum += q[6]
                        count += 1

        if count > 0:
            temp += (temp_sum / count - temp) * min(1.0, HEAT_SHARE * dt)

        #Integrate
        vx += fx * dt
        vy += fy * dt
        vx, vy = limit_vector(vx, vy, 500.0)
        x += vx * dt
        y += vy * dt

        #Walls: put the particle back inside and bounce it
        if x < left:
            x = left
            vx = abs(vx) * RESTITUTION
        elif x > right:
            x = right
            vx = -abs(vx) * RESTITUTION
        if y < bottom:
            y = bottom
            vy = abs(vy) * RESTITUTION
        elif y > top:
            y = top
            vy = -abs(vy) * RESTITUTION

        #Cool down and age
        temp -= COOL_RATE * dt
        age += dt

        if age < life and temp > 0.02:
            new_state.append([x, y, vx, vy, age, life, temp])

    particles = new_state


def update_simulation(dt):
    update_fireballs(dt)
    update_particles(dt)

#Drawing

def draw_circle(x, y, radius, color, num_segments=24):
    glColor4f(*color)
    glBegin(GL_TRIANGLE_FAN)
    glVertex2f(x, y)
    for i in range(num_segments + 1):
        angle = i * 2.0 * math.pi / num_segments
        glVertex2f(x + radius * math.cos(angle), y + radius * math.sin(angle))
    glEnd()


def draw_walls():
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glLineWidth(3)
    l, r, b, t = walls["left"], walls["right"], walls["bottom"], walls["top"]
    segments = {"left": ((l, b), (l, t)), "right": ((r, b), (r, t)),
                "bottom": ((l, b), (r, b)), "top": ((l, t), (r, t))}
    glBegin(GL_LINES)
    for name, (p1, p2) in segments.items():
        if name == dragging:
            glColor4f(0.3, 0.8, 1.0, 1.0)   # highlight the wall being dragged
        else:
            glColor4f(0.6, 0.6, 0.7, 1.0)
        glVertex2f(*p1)
        glVertex2f(*p2)
    glEnd()


def draw_scene():
    glClearColor(0.03, 0.03, 0.06, 1.0)
    glClear(GL_COLOR_BUFFER_BIT)

    draw_walls()

    # Additive blending makes overlapping fire glow brighter
    glBlendFunc(GL_SRC_ALPHA, GL_ONE)

    glPointSize(PARTICLE_SIZE)
    glBegin(GL_POINTS)
    for p in particles:
        glColor4f(*temp_to_color(p[6], 1.0 - p[4] / p[5]))
        glVertex2f(p[0], p[1])
    glEnd()

    for fb in fireballs:
        draw_circle(fb[0], fb[1], FIREBALL_RADIUS, (1.0, 0.7, 0.3, 0.9))


# Input

def nearest_wall(mx, my):
    l, r, b, t = walls["left"], walls["right"], walls["bottom"], walls["top"]
    options = []
    if b - GRAB_DISTANCE <= my <= t + GRAB_DISTANCE:
        options.append((abs(mx - l), "left"))
        options.append((abs(mx - r), "right"))
    if l - GRAB_DISTANCE <= mx <= r + GRAB_DISTANCE:
        options.append((abs(my - b), "bottom"))
        options.append((abs(my - t), "top"))
    if not options:
        return None
    d, name = min(options)
    return name if d <= GRAB_DISTANCE else None


def move_wall(name, value):
    if name == "left":
        walls["left"] = max(5, min(value, walls["right"] - MIN_GAP))
    elif name == "right":
        walls["right"] = min(WIDTH - 5, max(value, walls["left"] + MIN_GAP))
    elif name == "bottom":
        walls["bottom"] = max(5, min(value, walls["top"] - MIN_GAP))
    elif name == "top":
        walls["top"] = min(HEIGHT - 5, max(value, walls["bottom"] + MIN_GAP))


def mouse_button_callback(window, button, action, mods):
    global dragging
    x, y = glfw.get_cursor_pos(window)
    mx, my = x, HEIGHT - y

    if button == glfw.MOUSE_BUTTON_LEFT:
        if action == glfw.PRESS:
            dragging = nearest_wall(mx, my)
        elif action == glfw.RELEASE:
            dragging = None

    elif button == glfw.MOUSE_BUTTON_RIGHT and action == glfw.PRESS:
        if (walls["left"] < mx < walls["right"]
                and walls["bottom"] < my < walls["top"]):
            spawn_fireball(mx, my)


def cursor_pos_callback(window, x, y):
    if dragging is None:
        return
    mx, my = x, HEIGHT - y
    if dragging in ("left", "right"):
        move_wall(dragging, mx)
    else:
        move_wall(dragging, my)


def key_callback(window, key, scancode, action, mods):
    global paused
    if action not in (glfw.PRESS, glfw.REPEAT):
        return

    if key == glfw.KEY_ESCAPE:
        glfw.set_window_should_close(window, True)
    elif key == glfw.KEY_UP:          # squeeze the box from all sides
        move_wall("left", walls["left"] + KEY_STEP)
        move_wall("right", walls["right"] - KEY_STEP)
        move_wall("bottom", walls["bottom"] + KEY_STEP)
        move_wall("top", walls["top"] - KEY_STEP)
    elif key == glfw.KEY_DOWN:        # open the box up
        move_wall("left", walls["left"] - KEY_STEP)
        move_wall("right", walls["right"] + KEY_STEP)
        move_wall("bottom", walls["bottom"] - KEY_STEP)
        move_wall("top", walls["top"] + KEY_STEP)
    elif action == glfw.PRESS:
        if key == glfw.KEY_SPACE:
            paused = not paused
        elif key == glfw.KEY_F:
            spawn_fireball(random.uniform(walls["left"] + FIREBALL_RADIUS,
                                          walls["right"] - FIREBALL_RADIUS),
                           random.uniform(walls["bottom"] + FIREBALL_RADIUS,
                                          walls["top"] - FIREBALL_RADIUS))
        elif key == glfw.KEY_C:
            particles.clear()
        elif key == glfw.KEY_R:
            reset()


# Stats (shown in the window title, updated once per second)
# in my fps homework they showed up on the terminal originally
# had to search online how to put it on the window title instead
# wasn't sure where else to put it

def update_stats(window):
    global last_stat_time, frame_count
    now = glfw.get_time()
    frame_count += 1
    elapsed = now - last_stat_time
    if elapsed >= 1.0:
        fps = frame_count / elapsed
        title = (f"Fireballs | FPS {fps:.0f} | particles {len(particles)} | "
                 f"fireballs {len(fireballs)}"
                 + (" | PAUSED" if paused else ""))
        glfw.set_window_title(window, title)
        frame_count = 0
        last_stat_time = now


# Main

def main():
    global last_stat_time

    if not glfw.init():
        exit()

    glfw.window_hint(glfw.RESIZABLE, False)
    window = glfw.create_window(WIDTH, HEIGHT, "Fireballs", None, None)
    if not window:
        glfw.terminate()
        exit()

    glfw.make_context_current(window)
    glfw.swap_interval(1)

    glfw.set_mouse_button_callback(window, mouse_button_callback)
    glfw.set_cursor_pos_callback(window, cursor_pos_callback)
    glfw.set_key_callback(window, key_callback)

    # Coordinate system: (0,0) bottom-left, same as previous homeworks
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    glOrtho(0, WIDTH, 0, HEIGHT, -1, 1)
    glMatrixMode(GL_MODELVIEW)

    glEnable(GL_BLEND)
    glEnable(GL_POINT_SMOOTH)

    reset()

    last_time = glfw.get_time()
    last_stat_time = last_time

    while not glfw.window_should_close(window):
        now = glfw.get_time()
        dt = min(now - last_time, 1 / 30)   #clamp so a slow frame can't explode things
        last_time = now

        if not paused and dt > 0:
            update_simulation(dt)

        draw_scene()

        glfw.poll_events()
        glfw.swap_buffers(window)
        update_stats(window)

    glfw.terminate()


if __name__ == "__main__":
    main()
