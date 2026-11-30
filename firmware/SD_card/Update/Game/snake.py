#VERSION: 4
#DATE: 2026-11-04
import random
import time
from memory import access_setting

COLS = 39
ROWS = 17

BONUS_CHANCE   = 4
BONUS_VALUE    = 5
BONUS_LIFETIME = 30

class Snake:
    def __init__(self):
        self.high_score = access_setting("snake_high_score") or 0
        random.seed(time.ticks_ms())
        self.reset()

    def reset(self):
        cx, cy = COLS // 2, ROWS // 2
        self.body       = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]
        self.body_set   = {(cx, cy), (cx - 1, cy), (cx - 2, cy)}
        self.direction  = (1, 0)
        self.next_dir   = (1, 0)
        self.food       = self._place_food()
        self.bonus      = None
        self.bonus_ttl  = 0
        self.bonus_eaten = False
        self.score      = 0
        self.alive      = True
        self.grew       = False

    def _place_food(self, avoid=None):
        while True:
            pos = (random.randint(0, COLS - 1), random.randint(0, ROWS - 1))
            if pos not in self.body_set and pos != avoid:   # O(1)
                return pos

    def set_direction(self, dx, dy):
        if (dx, dy) != (-self.direction[0], -self.direction[1]):
            self.next_dir = (dx, dy)

    def step(self):
        if not self.alive:
            return
        self.direction = self.next_dir
        hx, hy = self.body[0]
        dx, dy = self.direction
        new_head = (hx + dx, hy + dy)

        if not (0 <= new_head[0] < COLS and 0 <= new_head[1] < ROWS):
            self.alive = False
            self._check_high_score()
            return

        if new_head in self.body_set:      # O(1)
            self.alive = False
            self._check_high_score()
            return

        self.grew = (new_head == self.food)
        self.bonus_eaten = (self.bonus is not None and new_head == self.bonus)
        self.body_set.add(new_head)
        self.body.insert(0, new_head)

        if self.bonus_eaten:
            self.score += BONUS_VALUE
            self.bonus = None
            self.bonus_ttl = 0

        if self.grew:
            self.score += 1
            self.food = self._place_food()
            if self.bonus is None and random.randint(1, BONUS_CHANCE) == 1:
                self.bonus = self._place_food(avoid=self.food)
                self.bonus_ttl = BONUS_LIFETIME
        else:
            self.body_set.discard(self.body.pop())

        if self.bonus is not None and not self.bonus_eaten:
            self.bonus_ttl -= 1
            if self.bonus_ttl <= 0:
                self.bonus = None

    def _check_high_score(self):
        if self.score > self.high_score:
            self.high_score = self.score
            access_setting("snake_high_score", self.high_score)
