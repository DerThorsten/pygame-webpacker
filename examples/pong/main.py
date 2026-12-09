"""Pong: you (left, W / S or the arrow keys, or the mouse) against the computer.

The same code runs natively and in the browser.
"""

import random
import sys

import pygame

WIDTH, HEIGHT = 800, 500
PADDLE_W, PADDLE_H, BALL = 12, 80, 12
WHITE, GREY, BLACK = (240, 240, 240), (90, 90, 90), (20, 20, 20)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Pong")
clock = pygame.time.Clock()
font = pygame.font.Font(None, 64)

player = pygame.Rect(30, HEIGHT // 2 - PADDLE_H // 2, PADDLE_W, PADDLE_H)
computer = pygame.Rect(WIDTH - 30 - PADDLE_W, HEIGHT // 2 - PADDLE_H // 2, PADDLE_W, PADDLE_H)
ball = pygame.Rect(0, 0, BALL, BALL)
score = [0, 0]


def serve(direction):
    ball.center = (WIDTH // 2, HEIGHT // 2)
    return pygame.Vector2(direction * 320, random.uniform(-200, 200))


velocity = serve(random.choice((-1, 1)))


def frame(_=None):
    """one frame; False ends the game"""
    global velocity
    dt = min(clock.tick(60) / 1000, 0.05)
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            return False
        elif event.type == pygame.MOUSEMOTION:
            player.centery = event.pos[1]

    keys = pygame.key.get_pressed()
    player.y += (keys[pygame.K_s] or keys[pygame.K_DOWN]) * 400 * dt
    player.y -= (keys[pygame.K_w] or keys[pygame.K_UP]) * 400 * dt
    # the computer follows the ball, a bit too slow to be perfect
    computer.y += max(-280 * dt, min(280 * dt, ball.centery - computer.centery))
    player.clamp_ip(screen.get_rect())
    computer.clamp_ip(screen.get_rect())

    ball.x += velocity.x * dt
    ball.y += velocity.y * dt
    if ball.top <= 0 or ball.bottom >= HEIGHT:
        velocity.y = -velocity.y
        ball.clamp_ip(screen.get_rect())
    for paddle, direction in ((player, 1), (computer, -1)):
        if ball.colliderect(paddle) and velocity.x * direction < 0:
            # faster with every hit, the angle from where the paddle was hit
            velocity.x = -velocity.x * 1.05
            velocity.y = (ball.centery - paddle.centery) * 6
    if ball.right < 0:
        score[1] += 1
        velocity = serve(1)
    elif ball.left > WIDTH:
        score[0] += 1
        velocity = serve(-1)

    screen.fill(BLACK)
    for y in range(0, HEIGHT, 30):
        pygame.draw.rect(screen, GREY, (WIDTH // 2 - 2, y, 4, 15))
    pygame.draw.rect(screen, WHITE, player)
    pygame.draw.rect(screen, WHITE, computer)
    pygame.draw.ellipse(screen, WHITE, ball)
    for points, x in zip(score, (WIDTH // 4, 3 * WIDTH // 4)):
        text = font.render(str(points), True, GREY)
        screen.blit(text, text.get_rect(center=(x, 50)))
    pygame.display.flip()


if sys.platform == "emscripten":
    import pyjs

    pyjs.set_main_loop_callback(frame)  # the browser calls frame (every browser)
else:
    while frame() is not False:
        pass
