import sys
import pygame

pygame.init()
screen = pygame.display.set_mode((640, 480))
pygame.display.set_caption("Pygame サンプル")
clock = pygame.time.Clock()

player = pygame.Rect(300, 220, 40, 40)
speed = 5

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT]:
        player.x -= speed
    if keys[pygame.K_RIGHT]:
        player.x += speed
    if keys[pygame.K_UP]:
        player.y -= speed
    if keys[pygame.K_DOWN]:
        player.y += speed

    player.clamp_ip(screen.get_rect())

    screen.fill((30, 30, 30))
    pygame.draw.rect(screen, (0, 200, 120), player)
    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()
