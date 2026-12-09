
import glfw
import math
import random
from OpenGL.GL import *

# Set up

WIDTH = 640
HEIGHT = 480

numAgents = 300

radius = 4
AGENTSIZE = radius * 2

TIME_STEP = 0.5

MAX_SPEED = 1.5
MAX_FORCE = 0.01

d_h = AGENTSIZE * 3

# FPS stuff

last_fps_time = 0.0
frame_count = 0
fps = 0.0

# Agent stuff

agents = []
velocities = []
goal_velocities = []


def create_agents():

    for i in range(numAgents):

        x = random.uniform(0, WIDTH)
        y = random.uniform(0, HEIGHT)

        vx = random.uniform(-0.3, 0.3)
        vy = random.uniform(-0.3, 0.3)

        vx_goal = random.uniform(-0.3, 0.3)
        vy_goal = random.uniform(-0.3, 0.3)

        agents.append([x, y])
        velocities.append([vx, vy])
        goal_velocities.append([vx_goal, vy_goal])


# FPS counter

def calculate_fps():

    global last_fps_time, frame_count, fps

    current_time = glfw.get_time()

    frame_count += 1

    elapsed_time = current_time - last_fps_time

    if elapsed_time >= 1.0:

        fps = frame_count / elapsed_time

        print(f"\rFPS: {fps:.1f}", end="", flush=True)

        frame_count = 0
        last_fps_time = current_time


# Distance

def distance(x1, y1, x2, y2):

    dx = x2 - x1
    dy = y2 - y1

    return math.sqrt(dx * dx + dy * dy)


# Avoidance behavior
# This checks every agent, just like the original JavaScript.

def calculate_avoidance(i):

    fx = 0.0
    fy = 0.0

    count = 0

    for j in range(numAgents):

        if i == j:
            continue

        dist = distance(
            agents[i][0],
            agents[i][1],
            agents[j][0],
            agents[j][1]
        )

        if dist > 0 and dist < d_h:

            d_ab = max(dist - AGENTSIZE, 0.001)

            k = max(d_h - d_ab, 0)

            x_ab = (agents[i][0] - agents[j][0]) / dist
            y_ab = (agents[i][1] - agents[j][1]) / dist

            fx += k * x_ab / d_ab
            fy += k * y_ab / d_ab

            count += 1

    if count > 0:

        fx /= count
        fy /= count

    return fx, fy


# Limit vector magnitude

def limit_vector(x, y, maximum):

    magnitude = math.sqrt(x * x + y * y)

    if magnitude > maximum:

        x = maximum * x / magnitude
        y = maximum * y / magnitude

    return x, y


# Update simulation

def update_simulation():

    new_velocities = []

    for i in range(numAgents):

        vx = velocities[i][0]
        vy = velocities[i][1]

        vx_goal = goal_velocities[i][0]
        vy_goal = goal_velocities[i][1]

        zeta = 1.0023

        # Goal force

        f_goal_x = (vx_goal - vx) / zeta
        f_goal_y = (vy_goal - vy) / zeta

        # Avoidance force

        f_avoid_x, f_avoid_y = calculate_avoidance(i)

        # Combine forces

        force_x = f_goal_x + f_avoid_x
        force_y = f_goal_y + f_avoid_y

        # Limit force

        force_x, force_y = limit_vector(
            force_x, force_y, MAX_FORCE
        )

        # Update velocity

        vx += TIME_STEP * force_x
        vy += TIME_STEP * force_y

        # Limit speed

        vx, vy = limit_vector(vx, vy, MAX_SPEED)

        new_velocities.append([vx, vy])

    # Apply velocities and update positions

    for i in range(numAgents):

        velocities[i] = new_velocities[i]

        agents[i][0] += TIME_STEP * velocities[i][0]
        agents[i][1] += TIME_STEP * velocities[i][1]

        # Screen wrapping

        if agents[i][0] < -AGENTSIZE:
            agents[i][0] = WIDTH

        elif agents[i][0] > WIDTH + AGENTSIZE:
            agents[i][0] = 0

        if agents[i][1] < -AGENTSIZE:
            agents[i][1] = HEIGHT

        elif agents[i][1] > HEIGHT + AGENTSIZE:
            agents[i][1] = 0


# Draw circles

def draw_circle(x, y, num_segments=30):

    glColor3f(0.5, 0.0, 0.8)

    glBegin(GL_TRIANGLE_FAN)

    for i in range(num_segments + 1):

        angle = i * 2.0 * math.pi / num_segments

        dx = radius * math.cos(angle)
        dy = radius * math.sin(angle)

        glVertex2f(x + dx, y + dy)

    glEnd()


# Mouse callback

def mouse_button_callback(window, button, action, mods):

    if button == glfw.MOUSE_BUTTON_LEFT:

        if action == glfw.PRESS:

            print("Left mouse button pressed!")

            x, y = glfw.get_cursor_pos(window)

            print(x, HEIGHT - y)

        elif action == glfw.RELEASE:

            print("Left mouse button released!")

    elif button == glfw.MOUSE_BUTTON_RIGHT:

        if action == glfw.PRESS:

            print("Right mouse button pressed!")

        elif action == glfw.RELEASE:

            print("Right mouse button released!")


# Keyboard callback

def key_callback(window, key, scancode, action, mods):

    if action == glfw.PRESS:

        if key == glfw.KEY_ESCAPE:

            glfw.set_window_should_close(window, True)


# Initialize GLFW

if not glfw.init():
    exit()

window = glfw.create_window(
    WIDTH,
    HEIGHT,
    "Avoidance Force Simulation",
    None,
    None
)

if not window:

    glfw.terminate()
    exit()

glfw.make_context_current(window)

glfw.set_mouse_button_callback(
    window, mouse_button_callback
)

glfw.set_key_callback(
    window, key_callback
)


# Coordinate system

glMatrixMode(GL_PROJECTION)
glLoadIdentity()

glOrtho(0, WIDTH, 0, HEIGHT, -1, 1)

glMatrixMode(GL_MODELVIEW)


# Create agents

create_agents()


# Main loop

last_time = glfw.get_time()
last_fps_time = glfw.get_time()

while not glfw.window_should_close(window):

    current_time = glfw.get_time()

    if current_time - last_time >= 0.016:

        update_simulation()

        last_time = current_time

    # Clear screen

    glClearColor(1.0, 1.0, 1.0, 1.0)
    glClear(GL_COLOR_BUFFER_BIT)

    # Draw agents

    for agent in agents:

        draw_circle(agent[0], agent[1])

    glfw.poll_events()
    glfw.swap_buffers(window)

    calculate_fps()


# Terminate

glfw.terminate()
