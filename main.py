import os
import sys
import math
import json
import time
import random
import pygame

os.environ["SDL_VIDEO_CENTERED"] = "1"
pygame.init()
pygame.mixer.init()
pygame.display.set_caption("Mine Kub")
pygame.display.set_mode((1, 1))

os.chdir(os.path.dirname(os.path.abspath(__file__)))

WIDTH, HEIGHT = 1280, 720
TILE = 40
TOOL_W, TOOL_H = 40, 40

CHUNK_ROWS = 25
COLS = WIDTH // TILE
SURFACE_Y = HEIGHT // 2

SKY = (120, 167, 225)
CAVE = (20, 20, 20)
UI_BG = (30, 30, 30)
BUTTON_BG = (60, 60, 60)
BUTTON_HOVER = (95, 95, 95)
BUTTON_BORDER = (200, 200, 200)

WHITE = (255, 255, 255)
GREEN = (30, 180, 30)

GRAVITY = 0.65
MAX_FALL = 200
MOVE_SPEED = 5
PUSH_COOLDOWN = 150

INITIAL_CHUNKS = 3
CHUNK_LOOKAHEAD = 2

FONT = pygame.font.Font("assets/fonts/Minecraft.ttf", 24)
BIG_FONT = pygame.font.Font("assets/fonts/Minecraft.ttf", 32)


def draw_text_outline(surf, text, font, x, y, color, outline=(0, 0, 0)):
    t = font.render(text, True, color)
    o = font.render(text, True, outline)

    surf.blit(o, (x - 1, y))
    surf.blit(o, (x + 1, y))
    surf.blit(o, (x, y - 1))
    surf.blit(o, (x, y + 1))
    surf.blit(t, (x, y))


def load_img(name, size):
    path = os.path.join("assets", name)
    if os.path.exists(path):
        img = pygame.image.load(path).convert_alpha()
        return pygame.transform.scale(img, size)
    return None


def load_sfx(path, volume=1.0):
    if os.path.exists(path):
        s = pygame.mixer.Sound(path)
        s.set_volume(volume)
        return s
    return None


SFX_BLOCK_BREAK = load_sfx("assets/sfx/block_break.mp3", 0.2)
SFX_REPAIR = load_sfx("assets/sfx/repair.mp3", 0.2)

pygame.mixer.music.load("assets/music/bg_music.mp3")
pygame.mixer.music.set_volume(0.40)

IMG = {}

for k in [
    "grass", "dirt", "stone", "coal", "copper", "iron", "lapis",
    "redstone", "gold", "emerald", "diamond", "bedrock"
]:
    IMG[k] = load_img(f"{k}.png", (TILE, TILE))

IMG["tool"] = load_img("pickaxe.png", (TOOL_W, TOOL_H))
IMG["fuel_top"] = load_img("fuel_top.png", (TILE, TILE))
IMG["fuel_bottom"] = load_img("fuel_bottom.png", (TILE, TILE))
IMG["repair_table"] = load_img("repair_table.png", (TILE, TILE))
IMG["coin"] = load_img("coin.png", (32, 32))
IMG["bag"] = load_img("bag.png", (32, 32))

DESTROY_STAGES = [
    load_img(f"destroy_stage_{i}.png", (TILE, TILE))
    for i in range(10)
]

pickaxe_names = [
    "wood", "stone", "copper", "iron",
    "gold", "diamond", "netherite"
]

pickaxe_imgs = {
    name: load_img(f"{name}_pickaxe.png", (32, 32))
    for name in pickaxe_names
}


ORES_SPEC = {
    "coal": {
        "min_depth": 5,
        "max_depth": 40,
        "chance": 0.025,
        "value": 10,
    },
    "copper": {
        "min_depth": 10,
        "max_depth": 50,
        "chance": 0.020,
        "value": 15,
    },
    "iron": {
        "min_depth": 15,
        "max_depth": 60,
        "chance": 0.015,
        "value": 25,
    },
    "lapis": {
        "min_depth": 20,
        "max_depth": 70,
        "chance": 0.010,
        "value": 40,
    },
    "redstone": {
        "min_depth": 25,
        "max_depth": 80,
        "chance": 0.010,
        "value": 35,
    },
    "gold": {
        "min_depth": 25,
        "max_depth": 100,
        "chance": 0.008,
        "value": 80,
    },
    "emerald": {
        "min_depth": 30,
        "max_depth": 120,
        "chance": 0.006,
        "value": 300,
    },
    "diamond": {
        "min_depth": 35,
        "max_depth": 140,
        "chance": 0.005,
        "value": 700,
    },
}

ORE_ORDER = [
    "diamond",
    "emerald",
    "gold",
    "redstone",
    "lapis",
    "iron",
    "copper",
    "coal",
]


def pick_ore(depth):
    for k in ORE_ORDER:
        spec = ORES_SPEC[k]
        if spec["min_depth"] <= depth <= spec["max_depth"]:
            if random.random() < spec["chance"]:
                return k
    return None


BASE_COST = {
    "dirt": 1,
    "stone": 2,
    "coal": 3,
    "copper": 4,
    "iron": 5,
    "lapis": 6,
    "redstone": 7,
    "gold": 8,
    "emerald": 10,
    "diamond": 12,
}

PUMP_TIMES = [10.0, 7.0, 5.0, 3.0, 1.0]

STATION_COL = max(0, COLS - 2)

HARDNESS = {
    "grass": 0.8,
    "dirt": 1.0,
    "stone": 1.6,
    "coal": 1.8,
    "copper": 2.0,
    "iron": 2.4,
    "lapis": 2.2,
    "redstone": 2.5,
    "gold": 2.0,
    "emerald": 2.8,
    "diamond": 3.5,
    "bedrock": 999999.0,
}

PICKAXE_POWER = {
    "wood": 2.0,
    "stone": 4.0,
    "copper": 6.0,
    "iron": 9.0,
    "gold": 13.0,
    "diamond": 18.0,
    "netherite": 26.0,
}

EFFICIENCY_MULT = {
    "wood": 1.00,
    "stone": 0.90,
    "copper": 0.80,
    "iron": 0.70,
    "gold": 0.60,
    "diamond": 0.50,
    "netherite": 0.40,
}

prices_pickaxe = [200, 500, 1200, 2500, 5000, 9000]
prices_repair = [300, 800, 1500, 2800, 4500]

max_durability_table = {
    "wood": 100,
    "stone": 150,
    "copper": 220,
    "iron": 300,
    "gold": 420,
    "diamond": 600,
    "netherite": 900,
}

BACKPACK_CAPACITY = [20, 45, 75, 110, 150, 200, 260]
backpack_prices = [200, 450, 900, 1500, 2500, 3800]


class Button:
    def __init__(self, rect, text, font=BIG_FONT):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.font = font
        self.hover = False

    def draw(self, surf):
        color = BUTTON_HOVER if self.hover else BUTTON_BG
        pygame.draw.rect(surf, color, self.rect)
        pygame.draw.rect(surf, BUTTON_BORDER, self.rect, 2)

        text_surf = self.font.render(self.text, True, WHITE)
        surf.blit(
            text_surf,
            (
                self.rect.centerx - text_surf.get_width() // 2,
                self.rect.centery - text_surf.get_height() // 2,
            ),
        )

    def is_hover(self, pos):
        return self.rect.collidepoint(pos)

    def is_clicked(self, pos, down):
        return self.rect.collidepoint(pos) and down


class Block:
    def __init__(self, x, y, kind):
        self.rect = pygame.Rect(x, y, TILE, TILE)
        self.kind = kind
        self.visible = True
        self.unbreakable = False


class Player:
    def __init__(self):
        self.rect = pygame.Rect(WIDTH // 2 - TOOL_W // 2, SURFACE_Y - 100, TOOL_W, TOOL_H)

        self.vel = 0
        self.last = 0

        self.coins = 0
        self.inventory = {k: 0 for k in ORE_ORDER}

        self.repair_tier = 0
        self.pickaxe_idx = 0
        self.pickaxe_name = pickaxe_names[self.pickaxe_idx]
        self.backpack_idx = 0

        self.max_durability = float(max_durability_table[self.pickaxe_name])
        self.durability = float(self.max_durability)

        self.rising = False
        self.repairing = False

        self.mining_block = None
        self.mining_progress = 0.0

        self.rise_start = 0
        self.start_x = 0
        self.start_y = 0
        self.target_x = 0
        self.target_y = 0
        self.rise_duration = 450

        self.can_jump = False
        self.jump_strength = -8
        self.facing = "right"

    def current_power(self):
        return PICKAXE_POWER[self.pickaxe_name]

    def current_efficiency(self):
        return EFFICIENCY_MULT[self.pickaxe_name]

    def recompute_max_dur(self):
        self.max_durability = float(max_durability_table[self.pickaxe_name])
        self.durability = min(self.durability, self.max_durability)

    def refill_on_upgrade(self):
        self.max_durability = float(max_durability_table[self.pickaxe_name])
        self.durability = float(self.max_durability)

    def can_mine(self):
        return self.durability > 0 and not self.rising and not self.repairing

    def current_bag_total(self):
        return sum(self.inventory.values())

    def bag_capacity(self):
        return BACKPACK_CAPACITY[self.backpack_idx]

    def finish_break(self, block):
        base_cost = BASE_COST.get(block.kind, 2)
        cost = base_cost * self.current_efficiency()
        cost = min(cost, self.durability)
        self.durability -= cost

        if block.kind in ORE_ORDER:
            if self.current_bag_total() < self.bag_capacity():
                self.inventory[block.kind] += 1

        block.visible = False

        if SFX_BLOCK_BREAK:
            SFX_BLOCK_BREAK.play()

    def update_mining(self, keys, game, dt):
        if self.rising or self.repairing:
            self.mining_block = None
            self.mining_progress = 0.0
            return

        dx = (-MOVE_SPEED if keys[pygame.K_a] else 0) + (MOVE_SPEED if keys[pygame.K_d] else 0)

        left_col = self.rect.left // TILE
        right_col = (self.rect.right - 1) // TILE
        top_row = self.rect.top // TILE
        bottom_row = (self.rect.bottom - 1) // TILE

        target = None

        def at(col, row):
            return game.block_map.get((col * TILE, row * TILE))

        if keys[pygame.K_w] and keys[pygame.K_a]:
            target = at(left_col - 1, top_row - 1)

        elif keys[pygame.K_w] and keys[pygame.K_d]:
            target = at(right_col + 1, top_row - 1)

        elif keys[pygame.K_w] and not keys[pygame.K_a] and not keys[pygame.K_d]:
            for c in range(left_col, right_col + 1):
                blk = at(c, top_row - 1)
                if blk and blk.visible and not blk.unbreakable:
                    target = blk
                    break

        elif keys[pygame.K_s]:
            for c in range(left_col, right_col + 1):
                blk = at(c, bottom_row + 1)
                if blk and blk.visible and not blk.unbreakable:
                    target = blk
                    break

        else:
            if dx > 0:
                for r in range(top_row, bottom_row + 1):
                    blk = at(right_col + 1, r)
                    if blk and blk.visible and not blk.unbreakable:
                        target = blk
                        break

            elif dx < 0:
                for r in range(top_row, bottom_row + 1):
                    blk = at(left_col - 1, r)
                    if blk and blk.visible and not blk.unbreakable:
                        target = blk
                        break

        if target is None:
            self.mining_block = None
            self.mining_progress = 0.0
            return

        if not self.can_mine():
            self.mining_block = None
            self.mining_progress = 0.0
            return

        if self.mining_block is not target:
            self.mining_block = target
            self.mining_progress = 0.0

        if self.mining_block.kind in ORE_ORDER and self.current_bag_total() >= self.bag_capacity():
            return

        hardness = HARDNESS.get(self.mining_block.kind, 1.0)
        rate = self.current_power() / hardness

        self.mining_progress += rate * dt

        if self.mining_progress >= 1.0:
            self.finish_break(self.mining_block)
            self.mining_block = None
            self.mining_progress = 0.0

    def move(self, keys, game):
        if self.rising or self.repairing:
            return

        dx = (-MOVE_SPEED if keys[pygame.K_a] else 0) + (MOVE_SPEED if keys[pygame.K_d] else 0)

        self.vel = min(self.vel + GRAVITY, MAX_FALL)
        dy = self.vel

        if keys[pygame.K_a]:
            self.facing = "left"
        if keys[pygame.K_d]:
            self.facing = "right"

        on_ground = False

        if dx != 0:
            self.rect.x += dx
            for b in game.get_nearby_blocks(self):
                if b.visible and self.rect.colliderect(b.rect):
                    if dx > 0:
                        self.rect.right = b.rect.left
                    else:
                        self.rect.left = b.rect.right
                    break

        self.rect.y += dy

        for b in game.get_nearby_blocks(self):
            if b.visible and self.rect.colliderect(b.rect):
                if dy > 0:
                    self.rect.bottom = b.rect.top
                    self.vel = 0
                    on_ground = True
                elif dy < 0:
                    self.rect.top = b.rect.bottom
                    self.vel = 0

        self.can_jump = on_ground
        self.rect.x = max(0, min(WIDTH - self.rect.width, self.rect.x))

    def start_rise(self, target_x):
        self.rising = True
        self.repairing = False

        self.rise_start = pygame.time.get_ticks()
        self.start_x = self.rect.centerx
        self.start_y = self.rect.y

        self.target_x = target_x
        self.target_y = SURFACE_Y - self.rect.height - 40
        self.rise_duration = 450

    def update_rise(self):
        if not self.rising:
            return

        now = pygame.time.get_ticks()
        t = (now - self.rise_start) / self.rise_duration
        if t > 1:
            t = 1

        arc = -80 * (1 - (2 * t - 1) ** 2)

        self.rect.centerx = int(self.start_x + (self.target_x - self.start_x) * t)
        self.rect.y = int(self.start_y + (self.target_y - self.start_y) * t + arc)

        if t >= 1:
            self.rising = False
            self.vel = 0


class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()

        self.player = Player()
        self.blocks = []
        self.block_map = {}

        self.camera_y = 0
        self.generated_chunks = 0
        self.max_y = SURFACE_Y

        self.show_shop = False
        self.paused = False

        self.station_col = STATION_COL
        self.platform_cols = self._compute_platform_cols(self.station_col)

        self.shop_tab = "Pickaxe"
        self.tab_buttons = []

        self._build_shop_ui()

        for _ in range(INITIAL_CHUNKS):
            self.gen_chunk()

    def _compute_platform_cols(self, station_col):
        left = max(0, station_col - 1)
        right = min(COLS - 1, station_col + 1)
        cols = [left, station_col, right]

        if right - left < 2:
            cols = [max(0, station_col - 2), max(0, station_col - 1), station_col]

        return cols

    def get_nearby_blocks(self, player):
        col = player.rect.centerx // TILE
        row = player.rect.centery // TILE

        nearby = []

        for r in range(row - 2, row + 3):
            for c in range(col - 2, col + 3):
                blk = self.block_map.get((c * TILE, r * TILE))
                if blk:
                    nearby.append(blk)

        return nearby

    def _build_shop_ui(self):
        center_x = WIDTH // 2
        y = 40

        tab_w = 220
        tab_h = 48
        gap = 8

        tabs = ["Pickaxe", "Backpack", "Repair", "Sell"]
        self.tab_buttons = []

        total_w = len(tabs) * tab_w + (len(tabs) - 1) * gap
        start_x = center_x - total_w // 2

        for i, t in enumerate(tabs):
            rect = (start_x + i * (tab_w + gap), y, tab_w, tab_h)
            self.tab_buttons.append((t, Button(rect, t)))

        bx = center_x - 150
        by = 140
        bw = 300
        bh = 60

        self.pick_upgrade_btn = Button((bx, by + 60, bw, bh), "Upgrade Pickaxe")
        self.backpack_upgrade_btn = Button((bx, by + 60, bw, bh), "Upgrade Backpack")
        self.pump_upgrade_btn = Button((bx, by + 60, bw, bh), "Upgrade Repair")
        self.sell_all_btn = Button((bx, by + 300, 220, 60), "Sell All")

    def make_vein(self, base_x, base_y, ore, blocks, mode, size_min, size_max):
        size = random.randint(size_min, size_max)
        dirs = [(40, 0), (-40, 0), (0, 40), (0, -40)]

        queue = [(base_x, base_y)]
        visited = set(queue)
        placed = 0

        while queue and placed < size:
            x, y = queue.pop()

            for b in blocks:
                if b.rect.x == x and b.rect.y == y and b.visible and b.kind == "stone":
                    b.kind = ore
                    placed += 1
                    break

            if placed >= size:
                break

            if mode == "cluster":
                for _ in range(2):
                    dx, dy = random.choice(dirs)
                    nx, ny = x + dx, y + dy
                    if (nx, ny) not in visited:
                        visited.add((nx, ny))
                        queue.append((nx, ny))

            elif mode == "snake":
                dx, dy = random.choice(dirs)
                nx, ny = x + dx, y + dy
                if (nx, ny) not in visited:
                    visited.add((nx, ny))
                    queue.append((nx, ny))

    def make_cave_pocket(self, base_x, base_y, blocks, size_min, size_max):
        size = random.randint(size_min, size_max)
        dirs = [(40, 0), (-40, 0), (0, 40), (0, -40)]

        queue = [(base_x, base_y)]
        visited = set(queue)
        carved = 0

        while queue and carved < size:
            x, y = queue.pop()

            for b in blocks:
                if b.rect.x == x and b.rect.y == y and b.visible and b.kind == "stone":
                    b.visible = False
                    carved += 1
                    break

            if carved >= size:
                break

            for _ in range(2):
                dx, dy = random.choice(dirs)
                nx, ny = x + dx, y + dy
                if (nx, ny) not in visited:
                    visited.add((nx, ny))
                    queue.append((nx, ny))

    def make_cave_tunnel(self, base_x, base_y, blocks, length_min, length_max):
        length = random.randint(length_min, length_max)
        dirs = [(40, 0), (-40, 0), (0, 40), (0, -40)]

        x, y = base_x, base_y

        for _ in range(length):
            for b in blocks:
                if b.rect.x == x and b.rect.y == y and b.visible and b.kind == "stone":
                    b.visible = False
                    break

            dx, dy = random.choice(dirs)
            x += dx
            y += dy

    def default_kind(self, depth, col):
        if depth == 0:
            return "bedrock" if col in self.platform_cols else "grass"

        if 1 <= depth <= 3:
            return "dirt"

        if 4 <= depth <= 6:
            return "dirt" if random.random() < 0.5 else "stone"

        return "stone"

    def gen_chunk(self):
        sy = SURFACE_Y + self.generated_chunks * CHUNK_ROWS * TILE

        for r in range(CHUNK_ROWS):
            d = self.generated_chunks * CHUNK_ROWS + r

            for c in range(COLS):
                x = c * TILE
                y = sy + r * TILE

                if d == 0:
                    k = "bedrock" if c in self.platform_cols else "grass"
                    b = Block(x, y, k)

                elif 1 <= d <= 3:
                    b = Block(x, y, "dirt")

                elif 4 <= d <= 6:
                    k = "dirt" if random.random() < 0.5 else "stone"
                    b = Block(x, y, k)

                else:
                    ore = None
                    if c not in self.platform_cols:
                        ore = pick_ore(d)

                    if ore:
                        b = Block(x, y, ore)

                        if ore == "coal":
                            self.make_vein(x, y, ore, self.blocks, "cluster", 3, 6)
                        elif ore == "copper":
                            self.make_vein(x, y, ore, self.blocks, "cluster", 3, 7)
                        elif ore == "iron":
                            self.make_vein(x, y, ore, self.blocks, "cluster", 4, 8)
                        elif ore == "lapis":
                            if random.random() < 0.6:
                                self.make_vein(x, y, ore, self.blocks, "cluster", 4, 6)
                            else:
                                self.make_vein(x, y, ore, self.blocks, "snake", 5, 9)
                        elif ore == "redstone":
                            self.make_vein(x, y, ore, self.blocks, "snake", 5, 12)
                        elif ore == "gold":
                            self.make_vein(x, y, ore, self.blocks, "cluster", 2, 4)
                        elif ore == "emerald":
                            self.make_vein(x, y, ore, self.blocks, "cluster", 1, 2)
                        elif ore == "diamond":
                            self.make_vein(x, y, ore, self.blocks, "cluster", 1, 3)

                        self.blocks.append(b)
                        self.block_map[(x, y)] = b
                        continue

                    else:
                        b = Block(x, y, "stone")

                if d == 0 and c in self.platform_cols:
                    b.unbreakable = True

                self.blocks.append(b)
                self.block_map[(x, y)] = b

                if d > 20:
                    if random.random() < 0.004:
                        self.make_cave_pocket(x, y, self.blocks, 6, 14)
                    if random.random() < 0.003:
                        self.make_cave_tunnel(x, y, self.blocks, 8, 20)

        self.generated_chunks += 1
        self.max_y = SURFACE_Y + self.generated_chunks * CHUNK_ROWS * TILE

    def save_game(self, slot):
        path = f"save{slot}.json"

        data = {
            "meta": {
                "saved_at": time.time(),
                "max_y": self.max_y,
                "generated_chunks": self.generated_chunks,
            },
            "player": {
                "pickaxe_idx": self.player.pickaxe_idx,
                "backpack_idx": self.player.backpack_idx,
                "repair_tier": self.player.repair_tier,
                "backpack_tier": self.player.backpack_idx,
                "coins": self.player.coins,
                "durability": self.player.durability,
                "rect_x": self.player.rect.x,
                "rect_y": self.player.rect.y,
                "camera_y": self.camera_y,
            },
            "inventory": self.player.inventory,
        }

        world = []
        for b in self.blocks:
            world.append({
                "x": b.rect.x,
                "y": b.rect.y,
                "kind": b.kind,
                "visible": b.visible,
            })

        data["world"] = world

        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

        return True

    def load_game(self, slot):
        path = f"save{slot}.json"
        if not os.path.exists(path):
            return False

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.blocks = []
        self.block_map = {}

        self.max_y = data["meta"]["max_y"]
        self.generated_chunks = data["meta"]["generated_chunks"]

        for b in data["world"]:
            block = Block(b["x"], b["y"], b["kind"])
            block.visible = b["visible"]

            self.blocks.append(block)
            self.block_map[(b["x"], b["y"])] = block

        p = data["player"]

        self.player.pickaxe_idx = p.get("pickaxe_idx", self.player.pickaxe_idx)
        self.player.pickaxe_name = pickaxe_names[self.player.pickaxe_idx]
        self.player.recompute_max_dur()

        self.player.backpack_idx = p.get("backpack_idx", self.player.backpack_idx)
        self.player.repair_tier = p.get("repair_tier", self.player.repair_tier)

        self.player.coins = p.get("coins", self.player.coins)
        self.player.durability = p.get("durability", self.player.durability)

        self.player.rect.x = p.get("rect_x", self.player.rect.x)
        self.player.rect.y = p.get("rect_y", self.player.rect.y)

        self.camera_y = p.get("camera_y", self.camera_y)

        self.player.inventory = data["inventory"]

        while True:
            collided = False
            for b in self.blocks:
                if b.visible and self.player.rect.colliderect(b.rect):
                    self.player.rect.y -= TILE
                    collided = True
                    break
            if not collided:
                break

        return True

    def get_slot_info(self, slot):
        path = f"save{slot}.json"
        if not os.path.exists(path):
            return None

        try:
            with open(path, "r", encoding="utf-8") as f:
                d = json.load(f)
                ts = d.get("meta", {}).get("saved_at", None)
                if ts:
                    return time.strftime("%Y-%m-%d  %H:%M:%S", time.localtime(ts))
        except Exception:
            return None

        return None

    def instructions_menu(self, return_to_pause=False):
        center = WIDTH // 2
        y = 160
        bh = 44
        gap = 14

        lines = [
            "HOW TO PLAY",
            "",
            "Move: A / D",
            "Jump: SPACE",
            "Mine Up: W",
            "Mine Down: S",
            "Mine Diagonal: W+A / W+D",
            "Go Back To Repair Tool: R",
            "Repair Tool: F (stand near table)",
            "Open Shop: TAB",
            "",
            "Back",
        ]

        rendered_title = BIG_FONT.render(lines[0], True, WHITE)
        body = [FONT.render(t, True, WHITE) for t in lines[2:-1]]

        back_btn = Button(
            pygame.Rect(center - 200, HEIGHT - 100, 400, 52),
            "Back",
            BIG_FONT,
        )

        while True:
            mx, my = pygame.mouse.get_pos()
            down = False

            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                    return
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    down = True

            self.screen.fill((22, 22, 22))

            self.screen.blit(rendered_title, rendered_title.get_rect(center=(center, 80)))

            yy = y
            for t in body:
                self.screen.blit(t, t.get_rect(center=(center, yy)))
                yy += 32

            back_btn.hover = back_btn.is_hover((mx, my))
            back_btn.draw(self.screen)

            if down and back_btn.is_hover((mx, my)):
                if return_to_pause:
                    return
                else:
                    return

            pygame.display.flip()

    def main_menu(self):
        splash_list = [
            "100% Not Minecraft!",
            "Mining... but sideways!",
            "Steve not included!",
            "A crafting table? Never heard of him.",
            "Build? No. Dig? YES.",
        ]

        splash = random.choice(splash_list)

        bw = 360
        bh = 52
        center = WIDTH // 2
        y = 240
        gap = 16

        def make_btn(label):
            nonlocal y
            rect = pygame.Rect(center - bw // 2, y, bw, bh)
            y += bh + gap
            return Button(rect, label, BIG_FONT)

        btn_continue = make_btn("Continue")
        btn_new = make_btn("New Game")
        btn_load = make_btn("Load Game")
        btn_instruct = make_btn("How To Play")
        btn_quit = make_btn("Quit Game")

        buttons = [btn_continue, btn_new, btn_load, btn_instruct, btn_quit]

        while True:
            mx, my = pygame.mouse.get_pos()
            down = False

            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    down = True

            self.screen.fill((22, 22, 22))

            title = BIG_FONT.render("Mine Kub", True, WHITE)
            splash_t = FONT.render(splash, True, (255, 255, 64))

            self.screen.blit(title, title.get_rect(center=(center, 120)))
            self.screen.blit(splash_t, splash_t.get_rect(center=(center, 170)))

            for b in buttons:
                b.hover = b.is_hover((mx, my))
                b.draw(self.screen)

            if down:
                if btn_continue.is_hover((mx, my)):
                    slots = [i for i in range(1, 4) if self.get_slot_info(i)]
                    if slots:
                        latest = max(slots, key=lambda s: os.path.getmtime(f"save{s}.json"))
                        self.load_game(latest)
                    return

                if btn_new.is_hover((mx, my)):
                    self.__init__()
                    return

                if btn_load.is_hover((mx, my)):
                    self.load_menu()
                    return

                if btn_instruct.is_hover((mx, my)):
                    self.instructions_menu()
                    continue

                if btn_quit.is_hover((mx, my)):
                    pygame.quit()
                    sys.exit()

            pygame.display.flip()

    def load_menu(self):
        center = WIDTH // 2
        y = 240
        bh = 52
        gap = 16

        info1 = self.get_slot_info(1)
        info2 = self.get_slot_info(2)
        info3 = self.get_slot_info(3)

        labels = [
            f"Load Slot 1   ({info1 if info1 else 'Empty'})",
            f"Load Slot 2   ({info2 if info2 else 'Empty'})",
            f"Load Slot 3   ({info3 if info3 else 'Empty'})",
            "Back",
        ]

        widths = [BIG_FONT.render(t, True, WHITE).get_width() + 60 for t in labels]
        bw = max(widths)

        def make_btn(label):
            nonlocal y
            rect = pygame.Rect(center - bw // 2, y, bw, bh)
            y += bh + gap
            return Button(rect, label, BIG_FONT)

        btn1 = make_btn(labels[0])
        btn2 = make_btn(labels[1])
        btn3 = make_btn(labels[2])
        btn_back = make_btn(labels[3])

        buttons = [btn1, btn2, btn3, btn_back]

        while True:
            mx, my = pygame.mouse.get_pos()
            down = False

            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                    return
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    down = True

            self.screen.fill((22, 22, 22))

            title = BIG_FONT.render("LOAD GAME", True, WHITE)
            self.screen.blit(title, title.get_rect(center=(center, 150)))

            for b in buttons:
                b.hover = b.is_hover((mx, my))
                b.draw(self.screen)

            if down:
                if btn1.is_hover((mx, my)) and info1:
                    self.load_game(1)
                    return

                if btn2.is_hover((mx, my)) and info2:
                    self.load_game(2)
                    return

                if btn3.is_hover((mx, my)) and info3:
                    self.load_game(3)
                    return

                if btn_back.is_hover((mx, my)):
                    return

            pygame.display.flip()

    def pause_menu(self):
        center = WIDTH // 2
        y = 260
        bh = 52
        gap = 16

        labels = [
            "Resume",
            "Save Game",
            "How To Play",
            "Quit to Main Menu",
            "Quit Game",
        ]

        widths = [BIG_FONT.render(t, True, WHITE).get_width() + 60 for t in labels]
        bw = max(widths)

        def make_btn(label):
            nonlocal y
            rect = pygame.Rect(center - bw // 2, y, bw, bh)
            y += bh + gap
            return Button(rect, label, BIG_FONT)

        btn_resume = make_btn(labels[0])
        btn_save = make_btn(labels[1])
        btn_instruct = make_btn(labels[2])
        btn_main = make_btn(labels[3])
        btn_quit = make_btn(labels[4])

        buttons = [btn_resume, btn_save, btn_instruct, btn_main, btn_quit]

        while True:
            mx, my = pygame.mouse.get_pos()
            down = False

            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                    return "resume"
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    down = True

            self.screen.fill((22, 22, 22))

            title = BIG_FONT.render("PAUSED", True, WHITE)
            self.screen.blit(title, title.get_rect(center=(center, 150)))

            for b in buttons:
                b.hover = b.is_hover((mx, my))
                b.draw(self.screen)

            if down:
                if btn_resume.is_hover((mx, my)):
                    return "resume"

                if btn_save.is_hover((mx, my)):
                    self.pause_save_menu()
                    return "resume"

                if btn_instruct.is_hover((mx, my)):
                    self.instructions_menu(return_to_pause=True)
                    continue

                if btn_main.is_hover((mx, my)):
                    return "main_menu"

                if btn_quit.is_hover((mx, my)):
                    pygame.quit()
                    sys.exit()

            pygame.display.flip()

    def pause_save_menu(self):
        center = WIDTH // 2
        y = 260
        bh = 52
        gap = 16

        info1 = self.get_slot_info(1)
        info2 = self.get_slot_info(2)
        info3 = self.get_slot_info(3)

        labels = [
            f"Save Slot 1   ({info1 if info1 else 'Empty'})",
            f"Save Slot 2   ({info2 if info2 else 'Empty'})",
            f"Save Slot 3   ({info3 if info3 else 'Empty'})",
            "Back",
        ]

        widths = [BIG_FONT.render(t, True, WHITE).get_width() + 60 for t in labels]
        bw = max(widths)

        def make_btn(label):
            nonlocal y
            rect = pygame.Rect(center - bw // 2, y, bw, bh)
            y += bh + gap
            return Button(rect, label, BIG_FONT)

        btn1 = make_btn(labels[0])
        btn2 = make_btn(labels[1])
        btn3 = make_btn(labels[2])
        btn_back = make_btn(labels[3])

        buttons = [btn1, btn2, btn3, btn_back]

        while True:
            mx, my = pygame.mouse.get_pos()
            down = False

            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                    return
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    down = True

            self.screen.fill((22, 22, 22))

            title = BIG_FONT.render("SAVE GAME", True, WHITE)
            self.screen.blit(title, title.get_rect(center=(center, 150)))

            for b in buttons:
                b.hover = b.is_hover((mx, my))
                b.draw(self.screen)

            if down:
                if btn1.is_hover((mx, my)):
                    self.save_game(1)
                    return

                if btn2.is_hover((mx, my)):
                    self.save_game(2)
                    return

                if btn3.is_hover((mx, my)):
                    self.save_game(3)
                    return

                if btn_back.is_hover((mx, my)):
                    return

            pygame.display.flip()

    def update_chunks(self):
        dp = max(0, self.player.rect.bottom - SURFACE_Y)
        need = dp // (CHUNK_ROWS * TILE)

        while self.generated_chunks < need + CHUNK_LOOKAHEAD + 1:
            self.gen_chunk()

    def update_camera(self):
        t = self.player.rect.centery - HEIGHT // 2
        mn = SURFACE_Y - HEIGHT
        mx = max(SURFACE_Y, self.max_y - HEIGHT + TILE)

        t = max(mn, min(mx, t))
        self.camera_y += (t - self.camera_y) * 0.12
        self.camera_y = max(mn, min(mx, self.camera_y))

    def station_world_rect(self):
        x = self.station_col * TILE
        y = SURFACE_Y - TILE
        return pygame.Rect(x, y, TILE, TILE)

    def center_platform_x(self):
        col = self.platform_cols[1]
        return col * TILE + TILE // 2

    def is_player_near_station(self):
        px = self.player.rect.centerx
        sx = self.station_world_rect().centerx
        return abs(px - sx) <= 2 * TILE and self.player.rect.bottom <= SURFACE_Y

    def can_start_repair(self, keys):
        if self.player.repairing or self.player.rising:
            return False
        if self.player.durability >= self.player.max_durability:
            return False
        if self.player.rect.bottom > SURFACE_Y:
            return False
        if not self.is_player_near_station():
            return False
        if keys[pygame.K_a] or keys[pygame.K_d] or keys[pygame.K_w] or keys[pygame.K_s]:
            return False
        return True

    def current_repair_rate(self):
        cap = self.player.max_durability
        time_needed = PUMP_TIMES[self.player.repair_tier]
        return float(cap) / float(time_needed)

    def _draw_shop_tabs(self, mx, my):
        for name, btn in self.tab_buttons:
            btn.hover = btn.is_hover((mx, my))

            if name == self.shop_tab:
                pygame.draw.rect(self.screen, (80, 80, 80), btn.rect)
                pygame.draw.rect(self.screen, BUTTON_BORDER, btn.rect, 2)
                t = BIG_FONT.render(name, True, (255, 220, 120))
                self.screen.blit(t, t.get_rect(center=btn.rect.center))
            else:
                btn.draw(self.screen)

    def draw_shop(self, mx, my):
        self.screen.fill(UI_BG)
        self._draw_shop_tabs(mx, my)

        center = WIDTH // 2

        if self.shop_tab == "Pickaxe":
            title = BIG_FONT.render("Pickaxe Upgrade", True, WHITE)
            self.screen.blit(title, title.get_rect(center=(center, 140)))

            cur = self.player.pickaxe_idx
            cur_name = pickaxe_names[cur]

            line1 = FONT.render(
                f"Current: {cur_name.title()}   Power:{PICKAXE_POWER[cur_name]}   MaxDur:{max_durability_table[cur_name]}",
                True,
                WHITE,
            )
            self.screen.blit(line1, line1.get_rect(center=(center, 260)))

            nxt = cur + 1

            if nxt < len(pickaxe_names):
                next_name = pickaxe_names[nxt]
                price = prices_pickaxe[cur]

                line2 = FONT.render(
                    f"Next: {next_name.title()}   Power:{PICKAXE_POWER[next_name]}   MaxDur:{max_durability_table[next_name]}",
                    True,
                    WHITE,
                )
                self.screen.blit(line2, line2.get_rect(center=(center, 300)))

                label = f"Upgrade Pickaxe ({price})"
                t = BIG_FONT.render(label, True, WHITE)

                self.pick_upgrade_btn.rect.width = t.get_width() + 40
                self.pick_upgrade_btn.rect.height = t.get_height() + 18
                self.pick_upgrade_btn.rect.center = (center, 350)
                self.pick_upgrade_btn.text = label
                self.pick_upgrade_btn.hover = self.pick_upgrade_btn.is_hover((mx, my))
                self.pick_upgrade_btn.draw(self.screen)

            else:
                done = BIG_FONT.render("MAX TIER REACHED", True, (190, 190, 190))
                self.screen.blit(done, done.get_rect(center=(center, 330)))

        elif self.shop_tab == "Backpack":
            title = BIG_FONT.render("Backpack Upgrade", True, WHITE)
            self.screen.blit(title, title.get_rect(center=(center, 140)))

            cur = self.player.backpack_idx
            cur_cap = BACKPACK_CAPACITY[cur]

            line1 = FONT.render(
                f"Current: Tier {cur}   Capacity:{cur_cap}",
                True,
                WHITE,
            )
            self.screen.blit(line1, line1.get_rect(center=(center, 260)))

            nxt = cur + 1

            if nxt < len(BACKPACK_CAPACITY):
                next_cap = BACKPACK_CAPACITY[nxt]
                price = backpack_prices[cur]

                line2 = FONT.render(
                    f"Next: Tier {nxt}   Capacity:{next_cap}",
                    True,
                    WHITE,
                )
                self.screen.blit(line2, line2.get_rect(center=(center, 300)))

                label = f"Upgrade Backpack ({price})"
                t = BIG_FONT.render(label, True, WHITE)

                self.backpack_upgrade_btn.rect.width = t.get_width() + 40
                self.backpack_upgrade_btn.rect.height = t.get_height() + 18
                self.backpack_upgrade_btn.rect.center = (center, 350)
                self.backpack_upgrade_btn.text = label
                self.backpack_upgrade_btn.hover = self.backpack_upgrade_btn.is_hover((mx, my))
                self.backpack_upgrade_btn.draw(self.screen)

            else:
                done = BIG_FONT.render("MAX TIER REACHED", True, (190, 190, 190))
                self.screen.blit(done, done.get_rect(center=(center, 330)))

        elif self.shop_tab == "Repair":
            title = BIG_FONT.render("Repair Speed Upgrade", True, WHITE)
            self.screen.blit(title, title.get_rect(center=(center, 140)))

            cur = self.player.repair_tier
            cur_time = PUMP_TIMES[cur]

            line1 = FONT.render(
                f"Current Time: {cur_time:.1f}s",
                True,
                WHITE,
            )
            self.screen.blit(line1, line1.get_rect(center=(center, 260)))

            nxt = cur + 1

            if nxt < len(PUMP_TIMES):
                next_time = PUMP_TIMES[nxt]
                price = prices_repair[cur]

                line2 = FONT.render(
                    f"Next Time: {next_time:.1f}s",
                    True,
                    WHITE,
                )
                self.screen.blit(line2, line2.get_rect(center=(center, 300)))

                label = f"Upgrade Repair ({price})"
                t = BIG_FONT.render(label, True, WHITE)

                self.pump_upgrade_btn.rect.width = t.get_width() + 40
                self.pump_upgrade_btn.rect.height = t.get_height() + 18
                self.pump_upgrade_btn.rect.center = (center, 350)
                self.pump_upgrade_btn.text = label
                self.pump_upgrade_btn.hover = self.pump_upgrade_btn.is_hover((mx, my))
                self.pump_upgrade_btn.draw(self.screen)

            else:
                done = BIG_FONT.render("MAX TIER REACHED", True, (190, 190, 190))
                self.screen.blit(done, done.get_rect(center=(center, 300)))

        elif self.shop_tab == "Sell":
            title = BIG_FONT.render("Sell Inventory", True, WHITE)
            self.screen.blit(title, title.get_rect(center=(center, 130)))

            y = 180

            for ore in ORE_ORDER[::-1]:
                c = self.player.inventory[ore]
                v = ORES_SPEC[ore]["value"]

                name_text = FONT.render(f"{ore.title():<10}", True, WHITE)
                count_text = FONT.render(f"x{c:<3}", True, WHITE)
                value_text = FONT.render(f"{v}", True, WHITE)

                nx = center - 140
                cx = center - 20
                vx = center + 100

                self.screen.blit(name_text, name_text.get_rect(midleft=(nx, y)))
                self.screen.blit(count_text, count_text.get_rect(midleft=(cx, y)))
                self.screen.blit(value_text, value_text.get_rect(midleft=(vx, y)))

                y += 32

            label = "Sell All"
            t = BIG_FONT.render(label, True, WHITE)

            self.sell_all_btn.rect.width = t.get_width() + 40
            self.sell_all_btn.rect.height = t.get_height() + 20
            self.sell_all_btn.rect.center = (center, y + 40)
            self.sell_all_btn.text = label
            self.sell_all_btn.hover = self.sell_all_btn.is_hover((mx, my))
            self.sell_all_btn.draw(self.screen)

        coins = FONT.render(f"Coins: {self.player.coins}", True, WHITE)
        self.screen.blit(coins, (20, 20))

    def handle_shop_click(self, mx, my, down):
        for name, btn in self.tab_buttons:
            if btn.is_clicked((mx, my), down):
                self.shop_tab = name
                return

        if self.shop_tab == "Pickaxe":
            cur = self.player.pickaxe_idx
            if cur + 1 < len(pickaxe_names):
                price = prices_pickaxe[cur]
                if self.pick_upgrade_btn.is_clicked((mx, my), down):
                    if self.player.coins >= price:
                        self.player.coins -= price
                        self.player.pickaxe_idx += 1
                        self.player.pickaxe_name = pickaxe_names[self.player.pickaxe_idx]
                        self.player.refill_on_upgrade()

        if self.shop_tab == "Backpack":
            cur = self.player.backpack_idx
            if cur + 1 < len(BACKPACK_CAPACITY):
                price = backpack_prices[cur]
                if self.backpack_upgrade_btn.is_clicked((mx, my), down):
                    if self.player.coins >= price:
                        self.player.coins -= price
                        self.player.backpack_idx += 1

        if self.shop_tab == "Repair":
            cur = self.player.repair_tier
            if cur + 1 < len(PUMP_TIMES):
                price = prices_repair[cur]
                if self.pump_upgrade_btn.is_clicked((mx, my), down):
                    if self.player.coins >= price:
                        self.player.coins -= price
                        self.player.repair_tier += 1

        if self.shop_tab == "Sell":
            if self.sell_all_btn.is_clicked((mx, my), down):
                total = 0
                for ore in ORE_ORDER:
                    c = self.player.inventory[ore]
                    total += c * ORES_SPEC[ore]["value"]
                    self.player.inventory[ore] = 0
                self.player.coins += total

    def draw_ui(self):
        dur_w = 200
        dur_h = 18
        x = WIDTH - dur_w - 20
        y = 20

        pygame.draw.rect(self.screen, (60, 60, 60), (x - 2, y - 2, dur_w + 4, dur_h + 4))

        frac = max(0.0, self.player.durability) / self.player.max_durability
        pygame.draw.rect(self.screen, (30, 180, 30), (x, y, int(dur_w * frac), dur_h))

        draw_text_outline(
            self.screen,
            f"{int(self.player.durability)}/{int(self.player.max_durability)}",
            FONT,
            x,
            y + dur_h + 4,
            (255, 255, 255),
        )

        if IMG.get("coin"):
            self.screen.blit(IMG["coin"], (20, 20))

        draw_text_outline(
            self.screen,
            f"{self.player.coins}",
            BIG_FONT,
            60,
            22,
            (254, 231, 92),
        )

        if IMG.get("bag"):
            self.screen.blit(IMG["bag"], (20, 65))

        bag_text = f"{self.player.current_bag_total()} / {self.player.bag_capacity()}"
        draw_text_outline(self.screen, bag_text, BIG_FONT, 65, 67, (255, 255, 255))

        depth = max(0, (self.player.rect.bottom - SURFACE_Y) // TILE)
        draw_text_outline(self.screen, f"Y: -{depth}", BIG_FONT, 25, 115, (210, 210, 210))

        if self.player.repairing:
            table = self.station_world_rect()
            tx = table.centerx
            ty = table.top - 2

            small_font = pygame.font.Font("assets/fonts/Minecraft.ttf", 18)

            def outline_text(text, font, color, out_color):
                base = font.render(text, True, color)
                out = font.render(text, True, out_color)
                surf = pygame.Surface((base.get_width() + 2, base.get_height() + 2), pygame.SRCALPHA)
                for ox, oy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    surf.blit(out, (1 + ox, 1 + oy))
                surf.blit(base, (1, 1))
                return surf

            t = outline_text("Repairing...", small_font, (255, 255, 255), (0, 0, 0))
            self.screen.blit(t, (tx - t.get_width() // 2, ty - t.get_height()))

    def draw(self):
        surf_y = SURFACE_Y - self.camera_y
        sky_h = max(0, min(HEIGHT, int(surf_y)))

        if sky_h > 0:
            pygame.draw.rect(self.screen, SKY, (0, 0, WIDTH, sky_h))

        pygame.draw.rect(self.screen, CAVE, (0, sky_h, WIDTH, HEIGHT - sky_h))

        cam_off = int(self.camera_y)

        min_y = self.camera_y - TILE
        max_y = self.camera_y + HEIGHT + TILE

        for b in self.blocks:
            if b.rect.y < min_y or b.rect.y > max_y:
                continue

            r = b.rect.copy()
            r.y -= cam_off

            if b.visible:
                img = IMG.get(b.kind)
                if img:
                    self.screen.blit(img, r)
                else:
                    pygame.draw.rect(self.screen, (150, 150, 150), r)
            else:
                base_img = IMG.get("stone") if b.kind in ORE_ORDER else IMG.get(b.kind)
                if base_img:
                    shade = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
                    shade.fill((0, 0, 0, 160))
                    tmp = base_img.copy()
                    tmp.blit(shade, (0, 0))
                    self.screen.blit(tmp, r)
                else:
                    pygame.draw.rect(self.screen, (100, 100, 100), r)

        sr = self.station_world_rect()
        r_sr = sr.copy()
        r_sr.y -= cam_off

        if IMG.get("repair_table"):
            self.screen.blit(IMG["repair_table"], r_sr)
        else:
            pygame.draw.rect(self.screen, (200, 120, 40), r_sr)

        for col in self.platform_cols:
            br = pygame.Rect(col * TILE, SURFACE_Y, TILE, TILE)
            r = br.copy()
            r.y -= cam_off

            img = IMG.get("bedrock")
            if img:
                self.screen.blit(img, r)
            else:
                pygame.draw.rect(self.screen, (80, 80, 80), r)

        if self.player.mining_block and self.player.mining_block.visible:
            b = self.player.mining_block
            stage = int(self.player.mining_progress * 9)
            stage = max(0, min(9, stage))

            if len(DESTROY_STAGES) == 10:
                img = DESTROY_STAGES[stage]
                r = b.rect.copy()
                r.y -= cam_off
                self.screen.blit(img, r)

        pr = self.player.rect.copy()
        pr.y -= cam_off

        current_pick = pickaxe_imgs.get(self.player.pickaxe_name)
        if current_pick:
            img = current_pick
            if self.player.facing == "left":
                img = pygame.transform.flip(img, True, False)
            self.screen.blit(img, pr)
        else:
            pygame.draw.rect(self.screen, (255, 255, 0), pr)

        self.draw_ui()

    def run(self):
        pygame.mixer.music.play(-1)
        self.main_menu()

        mouse_clicked = False

        while True:
            ms = self.clock.tick(60)
            dt = ms / 1000

            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

                if e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_ESCAPE:
                        r = self.pause_menu()
                        if r == "resume":
                            continue
                        if r == "main_menu":
                            self.main_menu()
                            continue

                    if e.key == pygame.K_TAB:
                        self.show_shop = not self.show_shop

                    if e.key == pygame.K_r:
                        keys = pygame.key.get_pressed()
                        if self.player.rect.bottom > SURFACE_Y and not self.player.rising and not self.player.repairing:
                            if not (keys[pygame.K_a] or keys[pygame.K_d] or keys[pygame.K_s] or keys[pygame.K_w]):
                                cx = self.center_platform_x()
                                self.player.start_rise(cx)

                    if e.key == pygame.K_f:
                        keys = pygame.key.get_pressed()
                        if self.can_start_repair(keys):
                            self.player.repairing = True
                            if SFX_REPAIR:
                                SFX_REPAIR.play(-1)

                    if e.key == pygame.K_SPACE:
                        if self.player.can_jump:
                            self.player.vel = self.player.jump_strength

                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    mouse_clicked = True

                if e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                    mouse_clicked = False

            mx, my = pygame.mouse.get_pos()
            keys = pygame.key.get_pressed()

            if self.player.repairing:
                if keys[pygame.K_a] or keys[pygame.K_d] or keys[pygame.K_w] or keys[pygame.K_s]:
                    self.player.repairing = False
                    if SFX_REPAIR:
                        SFX_REPAIR.stop()
                else:
                    rate = self.current_repair_rate()
                    self.player.durability += rate * dt

                    if self.player.durability >= self.player.max_durability:
                        self.player.durability = self.player.max_durability
                        self.player.repairing = False
                        if SFX_REPAIR:
                            SFX_REPAIR.stop()

            if not self.show_shop:
                self.update_chunks()

                if self.player.rising:
                    self.player.update_rise()
                else:
                    if not self.player.repairing:
                        self.player.move(keys, self)
                        self.player.update_mining(keys, self, dt)

                    if self.player.rect.bottom < SURFACE_Y:
                        self.player.vel += GRAVITY
                        self.player.rect.y += self.player.vel

                        if self.player.rect.bottom >= SURFACE_Y:
                            self.player.rect.bottom = SURFACE_Y
                            self.player.vel = 0

                self.update_camera()
                self.screen.fill((0, 0, 0))
                self.draw()

            else:
                self.draw_shop(mx, my)
                if mouse_clicked:
                    self.handle_shop_click(mx, my, True)
                    mouse_clicked = False

            pygame.display.flip()


if __name__ == "__main__":
    Game().run()
