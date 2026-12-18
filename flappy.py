import random
import json
import os
import pygame as pg

pg.init()

# = КОНСТАНТЫ  =
SCREEN_WIDTH, SCREEN_HEIGHT = 480, 640
FPS = 60
BIRD_SIZE = (50, 50)
PIPE_WIDTH = 80
PIPE_GAP = 200
SPEED = 4
GRAVITY = 0.8
LIFT = -12
GROUND_HEIGHT = 70          # высота земли внизу экрана
RECORD_FILE = "best_score.json"

SKY_TOP = (78, 192, 255)        # верх неба
SKY_BOTTOM = (200, 235, 255)    # низ неба
CLOUD_COLOR = (255, 255, 255)
GRASS_COLOR = (106, 190, 48)
DIRT_COLOR = (222, 184, 100)

TEXT_COLOR = (40, 40, 60)       # тёмный текст вместо белого
OUTLINE_COLOR = (255, 255, 255) # белая обводка для читаемости
TITLE_COLOR = (255, 140, 0)     # оранжевый заголовок
GAMEOVER_COLOR = (200, 30, 30)  # красный "GAME OVER"

screen = pg.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pg.display.set_caption("Flappy Bird")
clock = pg.time.Clock()

font_large = pg.font.SysFont('arial', 48, bold=True)
font_small = pg.font.SysFont('arial', 28)


def load_best_score():
    if os.path.exists(RECORD_FILE):
        try:
            with open(RECORD_FILE, 'r') as f:
                return json.load(f).get('best', 0)
        except (json.JSONDecodeError, OSError):
            return 0
    return 0


def save_best_score(score):
    with open(RECORD_FILE, 'w') as f:
        json.dump({'best': score}, f)


def make_sky():
    sky = pg.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    for y in range(SCREEN_HEIGHT):
        t = y / SCREEN_HEIGHT
        color = [int(SKY_TOP[i] + (SKY_BOTTOM[i] - SKY_TOP[i]) * t) for i in range(3)]
        pg.draw.line(sky, color, (0, y), (SCREEN_WIDTH, y))
    return sky


class Bird(pg.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.original_image = pg.image.load('./img/bird.png').convert_alpha()
        self.original_image = pg.transform.scale(self.original_image, BIRD_SIZE)
        self.image = self.original_image.copy()
        self.rect = self.image.get_rect(center=(SCREEN_WIDTH // 4, SCREEN_HEIGHT // 2))
        self.mask = pg.mask.from_surface(self.image)
        self.velocity = 0

    def update(self):
        self.velocity += GRAVITY
        self.rect.y += self.velocity

        angle = min(max(-self.velocity * 3, -90), 45)
        old_center = self.rect.center          # сохраняем центр при повороте
        self.image = pg.transform.rotate(self.original_image, angle)
        self.rect = self.image.get_rect(center=old_center)
        self.mask = pg.mask.from_surface(self.image)

    def jump(self):
        self.velocity = LIFT

    def check_bounds(self):
        return self.rect.top < 0 or self.rect.bottom > SCREEN_HEIGHT - GROUND_HEIGHT


class Pipe(pg.sprite.Sprite):
    def __init__(self, x, gap_y, is_top=False):
        super().__init__()
        img = pg.image.load('./img/pipe.png').convert_alpha()
        height = gap_y if is_top else SCREEN_HEIGHT - GROUND_HEIGHT - gap_y - PIPE_GAP
        self.image = pg.transform.scale(img, (PIPE_WIDTH, max(height, 1)))
        if is_top:
            self.image = pg.transform.flip(self.image, False, True)
            self.rect = self.image.get_rect(bottomleft=(x, gap_y))
        else:
            self.rect = self.image.get_rect(topleft=(x, gap_y + PIPE_GAP))
        self.mask = pg.mask.from_surface(self.image)
        self.is_top = is_top
        self.passed = False

    def update(self):
        self.rect.x -= SPEED
        if self.rect.right < 0:
            self.kill()


class Background:
    def __init__(self):
        self.sky = make_sky()
        self.clouds = [(random.randint(0, SCREEN_WIDTH), random.randint(40, 260),
                        random.randint(25, 45)) for _ in range(5)]
        self.ground_x = 0

    def update(self):
        # облака движутся медленнее труб — эффект глубины
        self.clouds = [(x - SPEED * 0.3, y, r) for x, y, r in self.clouds]
        self.clouds = [(x + SCREEN_WIDTH + 80 if x < -80 else x, y, r)
                       for x, y, r in self.clouds]
        # земля движется с той же скоростью, что и трубы
        self.ground_x = (self.ground_x - SPEED) % 40

    def draw(self, surface):
        surface.blit(self.sky, (0, 0))
        for x, y, r in self.clouds:
            pg.draw.circle(surface, CLOUD_COLOR, (int(x), y), r)
            pg.draw.circle(surface, CLOUD_COLOR, (int(x) + r, y + 5), int(r * 0.8))
            pg.draw.circle(surface, CLOUD_COLOR, (int(x) - r, y + 5), int(r * 0.7))
        # земля
        ground_y = SCREEN_HEIGHT - GROUND_HEIGHT
        pg.draw.rect(surface, DIRT_COLOR, (0, ground_y, SCREEN_WIDTH, GROUND_HEIGHT))
        pg.draw.rect(surface, GRASS_COLOR, (0, ground_y, SCREEN_WIDTH, 15))
        for i in range(-1, SCREEN_WIDTH // 40 + 2):
            x = i * 40 + int(self.ground_x)
            pg.draw.polygon(surface, (86, 160, 38),
                            [(x, ground_y + 15), (x + 20, ground_y), (x + 40, ground_y + 15)])


def draw_text(surface, text, font, color, center):
    outline = font.render(text, True, OUTLINE_COLOR)
    main = font.render(text, True, color)
    rect = main.get_rect(center=center)
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        surface.blit(outline, rect.move(dx, dy))
    surface.blit(main, rect)


def main():
    best_score = load_best_score()
    state = "MENU"          # MENU / PLAYING / GAMEOVER
    score = 0
    bird = None
    pipes = pg.sprite.Group()
    bg = Background()
    pipe_timer = 0

    running = True
    while running:
        dt = clock.tick(FPS)

        # = ОБРАБОТКА СОБЫТИЙ =
        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False
            if event.type == pg.KEYDOWN:
                if event.key == pg.K_ESCAPE:
                    running = False
                if state == "MENU" and event.key == pg.K_SPACE:
                    state = "PLAYING"
                    bird = Bird()
                    pipes.empty()
                    score = 0
                    pipe_timer = 0
                elif state == "PLAYING" and event.key == pg.K_SPACE:
                    bird.jump()
                elif state == "GAMEOVER" and event.key == pg.K_SPACE:
                    state = "MENU"

        # = ЛОГИКА =
        if state == "PLAYING":
            bg.update()
            bird.update()
            pipes.update()


            pipe_timer += dt
            if pipe_timer > 1200:
                gap_y = random.randint(80, SCREEN_HEIGHT - GROUND_HEIGHT - PIPE_GAP - 80)
                pipes.add(Pipe(SCREEN_WIDTH, gap_y, is_top=True))
                pipes.add(Pipe(SCREEN_WIDTH, gap_y, is_top=False))
                pipe_timer = 0


            for p in pipes:
                if not p.is_top and not p.passed and p.rect.right < bird.rect.left:
                    p.passed = True
                    score += 1


            hit_pipe = pg.sprite.spritecollide(bird, pipes, False, pg.sprite.collide_mask)
            if bird.check_bounds() or hit_pipe:
                state = "GAMEOVER"
                if score > best_score:
                    best_score = score
                    save_best_score(best_score)
        else:
            bg.update()
        bg.draw(screen)

        if state == "MENU":
            draw_text(screen, "FLAPPY BIRD", font_large, TITLE_COLOR,
                      (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 3))
            draw_text(screen, "Нажми ПРОБЕЛ чтобы начать", font_small, TEXT_COLOR,
                      (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
            draw_text(screen, f"Рекорд: {best_score}", font_small, TEXT_COLOR,
                      (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 50))

        elif state == "PLAYING":
            pipes.draw(screen)
            screen.blit(bird.image, bird.rect)
            draw_text(screen, str(score), font_large, TEXT_COLOR, (SCREEN_WIDTH // 2, 50))

        elif state == "GAMEOVER":
            pipes.draw(screen)
            screen.blit(bird.image, bird.rect)
            draw_text(screen, "GAME OVER", font_large, GAMEOVER_COLOR,
                      (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 3))
            draw_text(screen, f"Счёт: {score}", font_small, TEXT_COLOR,
                      (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 20))
            draw_text(screen, f"Рекорд: {best_score}", font_small, TEXT_COLOR,
                      (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 20))
            draw_text(screen, "Нажми ПРОБЕЛ чтобы начать заново", font_small, TEXT_COLOR,
                      (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 70))

        pg.display.flip()

    pg.quit()


if __name__ == '__main__':
    main()