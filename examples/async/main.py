"""An async entry point and an async frame function.

main() can await things before the game starts, a frame can await too, and
other tasks run next to the frames. On the desktop asyncio.run() drives it; in
the browser the page finds "async def main" and schedules it on the event loop
that is already running.
"""

import asyncio
import sys

import pygame

frames = 0
ticks = 0


async def ticker():
    """another task, running next to the frames"""
    global ticks
    while True:
        await asyncio.sleep(0.1)
        ticks += 1


async def frame(dt=0.0):
    """one frame; False ends the game"""
    global frames
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            return False
    await asyncio.sleep(0)  # a frame can await
    frames += 1
    screen.fill((20, 20, 60))
    text = f"frames {frames}   ticks {ticks}   dt {dt * 1000:.1f} ms"
    screen.blit(font.render(text, True, (240, 240, 240)), (20, 20))
    pygame.display.flip()


async def main():
    global screen, font
    await asyncio.sleep(0.2)  # anything awaitable before the game starts
    pygame.init()
    screen = pygame.display.set_mode((800, 500))
    pygame.display.set_caption("async")
    font = pygame.font.Font(None, 40)
    asyncio.ensure_future(ticker())
    if sys.platform == "emscripten":
        import pyjs

        pyjs.set_main_loop_callback(frame)  # awaited once per browser frame
    else:
        while await frame(1 / 60) is not False:
            await asyncio.sleep(1 / 60)


if __name__ == "__main__":
    asyncio.run(main())
