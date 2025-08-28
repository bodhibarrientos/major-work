import pygame
import random
import noise
import math
import json
from enum import Enum
from collections import deque, defaultdict

# Initialize pygame
pygame.init()
pygame.mixer.init()

# Constants
SCREEN_WIDTH, SCREEN_HEIGHT = 1280, 720
TILE_SIZE = 32
GRAVITY = 0.8
PLAYER_SPEED = 6
JUMP_FORCE = 15
MAX_LIGHT_RADIUS = 250
MIN_LIGHT_RADIUS = 80
INVENTORY_SIZE = 12
DAY_LENGTH = 120000  # 2 minutes per day
NIGHT_DANGER_MULTIPLIER = 2.0

# Colors
COLORS = {
    "BLACK": (0, 0, 0),
    "WHITE": (255, 255, 255),
    "RED": (255, 0, 0),
    "GREEN": (0, 255, 0),
    "BLUE": (0, 0, 255),
    "GRAY": (100, 100, 100),
    "BROWN": (139, 69, 19),
    "DARK_GREEN": (0, 100, 0),
    "YELLOW": (255, 255, 0),
    "PURPLE": (128, 0, 128),
    "ORANGE": (255, 165, 0),
    "DARK_BLUE": (0, 0, 139),
    "PINK": (255, 192, 203),
}

# Enums
class GameState(Enum):
    MENU = 0
    PLAYING = 1
    INVENTORY = 2
    CRAFTING = 3
    GAME_OVER = 4
    PAUSE = 5

class TileType(Enum):
    EMPTY = 0
    DIRT = 1
    STONE = 2
    GRASS = 3
    WOOD = 4
    LEAVES = 5
    CORRUPTION = 6
    ORE = 7
    WATER = 8
    COAL = 9
    IRON = 10

class ItemType(Enum):
    NONE = 0
    WOODEN_SWORD = 1
    STONE_SWORD = 2
    IRON_SWORD = 3
    TORCH = 4
    HEALTH_POTION = 5
    DIRT_BLOCK = 6
    STONE_BLOCK = 7
    WOOD_BLOCK = 8
    BOW = 9
    ARROW = 10
    COAL = 11
    IRON_INGOT = 12
    WORKBENCH = 13
    FURNACE = 14
    LANTERN = 15
    ORE = 16 

class EnemyType(Enum):
    SLIME = 0
    ZOMBIE = 1
    GHOST = 2
    SHADOW = 3
    BOSS = 4
    SPIDER = 5
    WRAITH = 6

class WeaponType(Enum):
    MELEE = 0
    RANGED = 1
    MAGIC = 2

# Crafting recipes
CRAFTING_RECIPES = {
    ItemType.WOODEN_SWORD: {
        "ingredients": {ItemType.WOOD_BLOCK: 3},
        "station": None
    },
    ItemType.STONE_SWORD: {
        "ingredients": {ItemType.STONE_BLOCK: 2, ItemType.WOOD_BLOCK: 1},
        "station": None
    },
    ItemType.IRON_SWORD: {
        "ingredients": {ItemType.IRON_INGOT: 3, ItemType.WOOD_BLOCK: 1},
        "station": ItemType.WORKBENCH
    },
    ItemType.BOW: {
        "ingredients": {ItemType.WOOD_BLOCK: 3},
        "station": None
    },
    ItemType.ARROW: {
        "ingredients": {ItemType.WOOD_BLOCK: 1, ItemType.STONE_BLOCK: 1},
        "station": None,
        "quantity": 5
    },
    ItemType.WORKBENCH: {
        "ingredients": {ItemType.WOOD_BLOCK: 4},
        "station": None
    },
    ItemType.FURNACE: {
        "ingredients": {ItemType.STONE_BLOCK: 8},
        "station": None
    },
    ItemType.IRON_INGOT: {
        "ingredients": {ItemType.ORE: 1, ItemType.COAL: 1},
        "station": ItemType.FURNACE
    },
    ItemType.LANTERN: {
        "ingredients": {ItemType.IRON_INGOT: 1, ItemType.TORCH: 1},
        "station": ItemType.WORKBENCH
    }
}

# GameObject base class
class GameObject:
    def __init__(self, x, y, width=TILE_SIZE, height=TILE_SIZE):
        self.x = x
        self.y = y
        self.width = width
        self.height = height

    def get_rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def update(self, dt, world=None):
        pass

    def draw(self, surface, camera_offset):
        raise NotImplementedError

# Enhanced Particle System
class Particle:
    def __init__(self, x, y, color, velocity, life=1.0, size=5, gravity=False):
        self.x = x
        self.y = y
        self.color = color
        self.velocity = velocity
        self.life = life
        self.original_life = life
        self.size = size
        self.gravity = gravity

    def update(self, dt):
        self.x += self.velocity[0] * dt / 16.67
        self.y += self.velocity[1] * dt / 16.67
        if self.gravity:
            self.velocity = (self.velocity[0], self.velocity[1] + 0.2)
        self.life -= dt / 1000.0
        return self.life > 0

    def draw(self, surface, offset):
        if self.life <= 0:
            return
        alpha = int(255 * (self.life / self.original_life))
        size = max(1, int(self.size * (self.life / self.original_life)))
        color = self.color + (min(255, alpha),)
        surf = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
        pygame.draw.circle(surf, color, (size, size), size)
        surface.blit(surf, (self.x - offset[0] - size, self.y - offset[1] - size))

class ParticleSystem:
    def __init__(self):
        self.particles = []

    def add_particles(self, x, y, color, count=5, velocity_range=3, life=1.0, size=3, gravity=False):
        for _ in range(count):
            vel = (random.uniform(-velocity_range, velocity_range), 
                   random.uniform(-velocity_range, velocity_range))
            self.particles.append(Particle(x, y, color, vel, 
                                         random.uniform(life * 0.5, life), size, gravity))

    def update(self, dt):
        self.particles = [p for p in self.particles if p.update(dt)]

    def draw(self, surface, offset):
        for particle in self.particles:
            particle.draw(surface, offset)

# Enhanced Sound Manager
class SoundManager:
    def __init__(self):
        self.sounds = {}
        self.music_playing = False
        self.ambient_timer = 0
        
    def load_sound(self, name, frequency=44100, duration=0.1):
        """Generate simple sound effects"""
        try:
            samples = int(frequency * duration)
            if name == "jump":
                wave = [4096 * math.sin(2 * math.pi * 440 * i / frequency) * (1 - i/samples) 
                       for i in range(samples)]
            elif name == "attack":
                wave = [4096 * random.uniform(-1, 1) * (1 - i/samples) 
                       for i in range(samples)]
            elif name == "hurt":
                wave = [4096 * math.sin(2 * math.pi * 220 * i / frequency) * (1 - i/samples) 
                       for i in range(samples)]
            else:
                wave = [2048 * math.sin(2 * math.pi * 330 * i / frequency) * (1 - i/samples) 
                       for i in range(samples)]
            
            sound = pygame.sndarray.make_sound(pygame.array.array('h', wave))
            self.sounds[name] = sound
        except:
            self.sounds[name] = None

    def play(self, name):
        if name in self.sounds and self.sounds[name]:
            self.sounds[name].play()

    def update(self, dt, time_of_day):
        self.ambient_timer += dt
        if self.ambient_timer > 15000:  # Every 15 seconds
            self.ambient_timer = 0
            if time_of_day < 0.3 or time_of_day > 0.7:  # Night sounds
                if random.random() < 0.3:
                    self.play("ambient_night")

# Projectile class
class Projectile(GameObject):
    def __init__(self, x, y, velocity, damage, owner_type="player"):
        super().__init__(x, y, 8, 8)
        self.velocity = velocity
        self.damage = damage
        self.owner_type = owner_type
        self.lifetime = 3000  # 3 seconds
        self.age = 0

    def update(self, dt, world):
        self.age += dt
        if self.age > self.lifetime:
            return False
            
        self.x += self.velocity[0] * dt / 16.67
        self.y += self.velocity[1] * dt / 16.67
        
        # Check collision with world
        if world.is_solid(self.x, self.y):
            return False
            
        return True

    def draw(self, surface, offset):
        sx, sy = int(self.x - offset[0]), int(self.y - offset[1])
        pygame.draw.circle(surface, COLORS["YELLOW"], (sx + 4, sy + 4), 4)

# Enhanced Enemy with better AI
class Enemy(GameObject):
    def __init__(self, x, y, enemy_type):
        height = TILE_SIZE * 2 if enemy_type == EnemyType.ZOMBIE else TILE_SIZE
        super().__init__(x, y, TILE_SIZE, height)
        self.type = enemy_type
        self.vx = 0
        self.vy = 0
        self.dir = 1
        self.state = "idle"
        self.health = self.max_health()
        self.damage = self.base_damage()
        self.ai_timer = 0
        self.attack_cooldown = 0
        self.hurt_timer = 0
        self.detection_range = self.get_detection_range()
        self.attack_range = 50
        self.speed = self.get_speed()
        self.visible = True
        self.spawn_timer = random.uniform(5000, 15000)
        self.target = None
        self.path = []
        self.path_timer = 0

    def max_health(self):
        return {
            EnemyType.SLIME: 25,
            EnemyType.ZOMBIE: 50,
            EnemyType.GHOST: 35,
            EnemyType.SHADOW: 60,
            EnemyType.BOSS: 300,
            EnemyType.SPIDER: 30,
            EnemyType.WRAITH: 80
        }.get(self.type, 25)

    def base_damage(self):
        return {
            EnemyType.SLIME: 8,
            EnemyType.ZOMBIE: 15,
            EnemyType.GHOST: 12,
            EnemyType.SHADOW: 18,
            EnemyType.BOSS: 30,
            EnemyType.SPIDER: 10,
            EnemyType.WRAITH: 22
        }.get(self.type, 8)

    def get_detection_range(self):
        return {
            EnemyType.SLIME: 150,
            EnemyType.ZOMBIE: 200,
            EnemyType.GHOST: 300,
            EnemyType.SHADOW: 350,
            EnemyType.BOSS: 500,
            EnemyType.SPIDER: 180,
            EnemyType.WRAITH: 400
        }.get(self.type, 150)

    def get_speed(self):
        return {
            EnemyType.SLIME: 1.5,
            EnemyType.ZOMBIE: 2.0,
            EnemyType.GHOST: 2.5,
            EnemyType.SHADOW: 3.0,
            EnemyType.BOSS: 1.8,
            EnemyType.SPIDER: 3.5,
            EnemyType.WRAITH: 2.8
        }.get(self.type, 1.5)

    def update(self, dt, world):
        if not self.visible:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.visible = True
                self.spawn_timer = random.uniform(10000, 20000)
            return

        # Apply gravity for ground enemies
        if self.type not in [EnemyType.GHOST, EnemyType.WRAITH]:
            if not world.is_solid(self.x, self.y + self.height):
                self.vy += GRAVITY * dt / 16.67
            else:
                if self.vy > 0:
                    tile_y = int((self.y + self.height) // TILE_SIZE)
                    self.y = tile_y * TILE_SIZE - self.height
                    self.vy = 0

        # AI behavior
        self.ai_timer += dt
        if self.ai_timer > 500:  # Update AI every 0.5 seconds
            self.ai_timer = 0
            self._update_ai(world)

        # Movement
        self.x += self.vx * dt / 16.67
        self.y += self.vy * dt / 16.67

        # Collision with world
        if self.type not in [EnemyType.GHOST, EnemyType.WRAITH]:
            if self.vx > 0 and world.is_solid(self.x + self.width, self.y):
                self.vx = 0
            elif self.vx < 0 and world.is_solid(self.x, self.y):
                self.vx = 0

        # Update timers
        self.attack_cooldown = max(0, self.attack_cooldown - dt)
        self.hurt_timer = max(0, self.hurt_timer - dt)

    def _update_ai(self, world):
        # Find player
        player_dist = float('inf')
        if world.player:
            dx = world.player.x - self.x
            dy = world.player.y - self.y
            player_dist = math.sqrt(dx*dx + dy*dy)

        if player_dist <= self.detection_range:
            self.target = world.player
            self.state = "chasing"
            
            # Move towards player
            if abs(dx) > self.attack_range:
                self.vx = self.speed if dx > 0 else -self.speed
                self.dir = 1 if dx > 0 else -1
            else:
                self.vx = 0
                
            # Special abilities
            if self.type == EnemyType.SPIDER and player_dist < 100:
                if random.random() < 0.3:
                    self.vy = -8  # Jump attack
            elif self.type == EnemyType.GHOST:
                # Ghosts can move through walls
                self.vx = (self.speed * 0.7) if dx > 0 else (-self.speed * 0.7)
                self.vy = (self.speed * 0.7) if dy > 0 else (-self.speed * 0.7)
                
        else:
            self.target = None
            self.state = "wandering"
            # Random movement
            if random.random() < 0.3:
                self.vx = random.uniform(-self.speed * 0.5, self.speed * 0.5)
                self.dir = 1 if self.vx > 0 else -1

    def take_damage(self, amount, knockback_force=None):
        if self.hurt_timer <= 0:
            self.health -= amount
            self.hurt_timer = 500
            if knockback_force and self.type not in [EnemyType.GHOST, EnemyType.WRAITH]:
                self.vx = knockback_force[0] * 2
                self.vy = knockback_force[1] * 2
            return True
        return False

    def draw(self, surface, offset):
        if not self.visible:
            return

        sx, sy = int(self.x - offset[0]), int(self.y - offset[1])
        
        # Enemy colors
        color_map = {
            EnemyType.SLIME: COLORS["GREEN"],
            EnemyType.ZOMBIE: COLORS["DARK_GREEN"],
            EnemyType.GHOST: (200, 200, 255, 150),
            EnemyType.SHADOW: (40, 40, 80),
            EnemyType.BOSS: COLORS["PURPLE"],
            EnemyType.SPIDER: (80, 40, 20),
            EnemyType.WRAITH: (150, 100, 200)
        }
        
        color = color_map.get(self.type, COLORS["WHITE"])
        if self.hurt_timer > 0:
            color = COLORS["RED"]

        # Draw enemy
        if self.type == EnemyType.GHOST:
            ghost_surface = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            pygame.draw.ellipse(ghost_surface, color, (0, 0, self.width, self.height))
            surface.blit(ghost_surface, (sx, sy))
        elif self.type == EnemyType.SPIDER:
            pygame.draw.ellipse(surface, color, (sx, sy, self.width, self.height))
            # Spider legs
            for i in range(4):
                leg_x = sx + (i * self.width // 4)
                pygame.draw.line(surface, color, (leg_x, sy), (leg_x - 5, sy - 8), 2)
                pygame.draw.line(surface, color, (leg_x, sy + self.height), (leg_x + 5, sy + self.height + 8), 2)
        else:
            pygame.draw.rect(surface, color, (sx, sy, self.width, self.height))

        # Health bar
        if self.health < self.max_health():
            bar_width = int(self.width * self.health / self.max_health())
            pygame.draw.rect(surface, COLORS["RED"], (sx, sy - 12, self.width, 6))
            pygame.draw.rect(surface, COLORS["GREEN"], (sx, sy - 12, bar_width, 6))

# Enhanced Player class
class Player(GameObject):
    def __init__(self, x, y):
        super().__init__(x, y, TILE_SIZE - 4, TILE_SIZE * 2 - 4)
        self.vx = 0
        self.vy = 0
        self.dir = 1
        self.state = "idle"
        self.on_ground = False
        self.can_jump = True
        self.jump_timer = 0
        
        # Stats
        self.health = self.max_health = 100
        self.sanity = self.max_sanity = 100
        self.stamina = self.max_stamina = 100
        self.defense = 0
        self.base_attack = 12
        self.attack_speed = 600
        
        # Combat
        self.attack_cooldown = 0
        self.hurt_timer = 0
        self.equipped_weapon = None
        self.weapon_type = WeaponType.MELEE
        
        # Inventory and items
        self.inventory = [None] * INVENTORY_SIZE
        self.selected = 0
        
        # Animation
        self.animation_timer = 0
        self.animation_frame = 0
        
        # Experience and progression
        self.experience = 0
        self.level = 1

    def update(self, dt, keys, world, sound_manager):
        # Movement input
        self.vx = 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            self.vx = -PLAYER_SPEED
            self.dir = -1
            self.state = "walking"
        elif keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            self.vx = PLAYER_SPEED
            self.dir = 1
            self.state = "walking"
        else:
            self.state = "idle"

        # Jumping
        if keys[pygame.K_SPACE] or keys[pygame.K_w] or keys[pygame.K_UP]:
            if self.on_ground and self.can_jump:
                self.vy = -JUMP_FORCE
                self.can_jump = False
                self.jump_timer = 200
                sound_manager.play("jump")

        if self.jump_timer > 0:
            self.jump_timer -= dt
        else:
            self.can_jump = True

        # Apply gravity
        if not self.on_ground:
            self.vy += GRAVITY * dt / 16.67
            self.state = "jumping"

        self.on_ground = False

        # Update position
        self.x += self.vx * dt / 16.67
        self.y += self.vy * dt / 16.67

        # Handle collisions
        self._handle_collisions(world)

        # Update timers
        if self.attack_cooldown > 0:
            self.attack_cooldown -= dt
        if self.hurt_timer > 0:
            self.hurt_timer -= dt

        # Update animation
        self._update_animation(dt)
        
        # Environmental effects
        self._update_environmental_effects(world)
        
        # Check item pickups
        self._check_item_pickup(world, sound_manager)

    def _handle_collisions(self, world):
        # Horizontal collision
        if self.vx > 0:
            if (world.is_solid(self.x + self.width, self.y) or
                world.is_solid(self.x + self.width, self.y + self.height - 1)):
                self.x = int((self.x + self.width) // TILE_SIZE) * TILE_SIZE - self.width
        elif self.vx < 0:
            if (world.is_solid(self.x, self.y) or
                world.is_solid(self.x, self.y + self.height - 1)):
                self.x = int(self.x // TILE_SIZE + 1) * TILE_SIZE

        # Vertical collision
        if self.vy > 0:
            if (world.is_solid(self.x, self.y + self.height) or
                world.is_solid(self.x + self.width - 1, self.y + self.height)):
                self.vy = 0
                self.y = int((self.y + self.height) // TILE_SIZE) * TILE_SIZE - self.height
                self.on_ground = True
        elif self.vy < 0:
            if (world.is_solid(self.x, self.y) or
                world.is_solid(self.x + self.width - 1, self.y)):
                self.vy = 0
                self.y = int(self.y // TILE_SIZE + 1) * TILE_SIZE

    def _update_animation(self, dt):
        self.animation_timer += dt
        if self.animation_timer > 150:
            self.animation_timer = 0
            self.animation_frame = (self.animation_frame + 1) % 4

    def _update_environmental_effects(self, world):
        # Sanity effects based on light and environment
        tx = int(self.x // TILE_SIZE)
        ty = int(self.y // TILE_SIZE)
        
        if 0 <= tx < world.width and 0 <= ty < world.height:
            light_level = world.light_map[tx][ty]
            
            # Darkness affects sanity
            if light_level < 0.2:
                self.sanity = max(0, self.sanity - 0.08)
            elif light_level > 0.6:
                self.sanity = min(self.max_sanity, self.sanity + 0.02)
            
            # Corruption affects sanity more severely
            if world.tiles[tx][ty] == TileType.CORRUPTION:
                self.sanity = max(0, self.sanity - 0.15)
                if random.random() < 0.05:
                    world.particle_system.add_particles(
                        self.x + self.width // 2, self.y + self.height // 2,
                        COLORS["PURPLE"], count=3, life=0.8, size=2
                    )

    def _check_item_pickup(self, world, sound_manager):
        player_rect = self.get_rect()
        for item in world.items[:]:
            if item.pickup_delay <= 0 and player_rect.colliderect(item.get_rect()):
                # Try to add to inventory
                for i in range(INVENTORY_SIZE):
                    if self.inventory[i] is None:
                        self.inventory[i] = item.type
                        world.items.remove(item)
                        sound_manager.play("pickup")
                        
                        # Pickup particles
                        world.particle_system.add_particles(
                            item.x + item.width // 2, item.y + item.height // 2,
                            COLORS["YELLOW"], count=8, velocity_range=2, life=0.6, size=3
                        )
                        break

    def attack(self, world, sound_manager, mouse_pos=None, camera_offset=(0, 0)):
        if self.attack_cooldown <= 0:
            self.state = "attacking"
            self.attack_cooldown = self.attack_speed
            sound_manager.play("attack")
            
            # Get weapon stats
            damage = self.base_attack
            weapon = self.inventory[self.selected] if self.selected < len(self.inventory) else None
            
            if weapon == ItemType.WOODEN_SWORD:
                damage = 20
                self.weapon_type = WeaponType.MELEE
            elif weapon == ItemType.STONE_SWORD:
                damage = 35
                self.weapon_type = WeaponType.MELEE
            elif weapon == ItemType.IRON_SWORD:
                damage = 50
                self.weapon_type = WeaponType.MELEE
            elif weapon == ItemType.BOW:
                self.weapon_type = WeaponType.RANGED
                if self._has_item(ItemType.ARROW):
                    self._fire_arrow(world, mouse_pos, camera_offset)
                    self._remove_item(ItemType.ARROW, 1)
                return
            
            # Melee attack
            if self.weapon_type == WeaponType.MELEE:
                # Attack particles
                world.particle_system.add_particles(
                    self.x + (self.width if self.dir > 0 else 0),
                    self.y + self.height // 2,
                    COLORS["WHITE"], count=15, velocity_range=4, life=0.4, size=3
                )
                
                # Attack hitbox
                attack_rect = pygame.Rect(
                    self.x + (self.width if self.dir > 0 else -TILE_SIZE),
                    self.y, TILE_SIZE * 1.5, self.height
                )
                
                # Check enemy collisions
                for enemy in world.enemies[:]:
                    if enemy.visible and attack_rect.colliderect(enemy.get_rect()):
                        knockback = (self.dir * 5, -3)
                        if enemy.take_damage(damage, knockback):
                            # Hit particles
                            world.particle_system.add_particles(
                                enemy.x + enemy.width // 2,
                                enemy.y + enemy.height // 2,
                                COLORS["RED"], count=12, velocity_range=3, life=0.7, size=4
                            )

    def _fire_arrow(self, world, mouse_pos, camera_offset):
        if mouse_pos:
            # Calculate arrow direction
            start_x = self.x + self.width // 2
            start_y = self.y + self.height // 2
            target_x = mouse_pos[0] + camera_offset[0]
            target_y = mouse_pos[1] + camera_offset[1]
            
            dx = target_x - start_x
            dy = target_y - start_y
            distance = math.sqrt(dx*dx + dy*dy)
            
            if distance > 0:
                speed = 8
                vel_x = (dx / distance) * speed
                vel_y = (dy / distance) * speed
                
                arrow = Projectile(start_x, start_y, (vel_x, vel_y), 25, "player")
                world.projectiles.append(arrow)

    def _has_item(self, item_type):
        return item_type in self.inventory

    def _remove_item(self, item_type, quantity=1):
        removed = 0
        for i in range(len(self.inventory)):
            if self.inventory[i] == item_type and removed < quantity:
                self.inventory[i] = None
                removed += 1
        return removed

    def use_item(self, world, sound_manager):
        item = self.inventory[self.selected] if self.selected < len(self.inventory) else None
        
        if item == ItemType.HEALTH_POTION and self.health < self.max_health:
            self.health = min(self.max_health, self.health + 60)
            self.inventory[self.selected] = None
            sound_manager.play("pickup")
            
            # Healing particles
            world.particle_system.add_particles(
                self.x + self.width // 2, self.y + self.height // 2,
                (255, 100, 100), count=20, velocity_range=3, life=1.2, size=4
            )

    def place_block(self, world, sound_manager, mouse_pos, camera_offset):
        world_x = mouse_pos[0] + camera_offset[0]
        world_y = mouse_pos[1] + camera_offset[1]
        tx, ty = int(world_x // TILE_SIZE), int(world_y // TILE_SIZE)
        px, py = int(self.x // TILE_SIZE), int(self.y // TILE_SIZE)
        
        # Check range
        if abs(tx - px) <= 6 and abs(ty - py) <= 6:
            if 0 <= tx < world.width and 0 <= ty < world.height:
                if world.tiles[tx][ty] == TileType.EMPTY:
                    item = self.inventory[self.selected] if self.selected < len(self.inventory) else None
                    
                    # Block placement
                    tile_map = {
                        ItemType.DIRT_BLOCK: TileType.DIRT,
                        ItemType.STONE_BLOCK: TileType.STONE,
                        ItemType.WOOD_BLOCK: TileType.WOOD
                    }
                    
                    if item in tile_map:
                        world.tiles[tx][ty] = tile_map[item]
                        self.inventory[self.selected] = None
                        sound_manager.play("place")
                    elif item == ItemType.TORCH:
                        world.add_light_source(tx * TILE_SIZE + TILE_SIZE//2, ty * TILE_SIZE + TILE_SIZE//2, 
                                             7, COLORS["YELLOW"], True)
                        self.inventory[self.selected] = None
                        sound_manager.play("place")
                    elif item == ItemType.LANTERN:
                        world.add_light_source(tx * TILE_SIZE + TILE_SIZE//2, ty * TILE_SIZE + TILE_SIZE//2, 
                                             10, COLORS["WHITE"], True)
                        self.inventory[self.selected] = None
                        sound_manager.play("place")
                    
                    # Place particles
                    world.particle_system.add_particles(
                        tx * TILE_SIZE + TILE_SIZE // 2, ty * TILE_SIZE + TILE_SIZE // 2,
                        COLORS["GRAY"], count=8, velocity_range=1.5, life=0.6, size=2
                    )

    def mine_block(self, world, sound_manager, mouse_pos, camera_offset):
        world_x = mouse_pos[0] + camera_offset[0]
        world_y = mouse_pos[1] + camera_offset[1]
        tx, ty = int(world_x // TILE_SIZE), int(world_y // TILE_SIZE)
        px, py = int(self.x // TILE_SIZE), int(self.y // TILE_SIZE)
        
        if abs(tx - px) <= 6 and abs(ty - py) <= 6:
            if 0 <= tx < world.width and 0 <= ty < world.height:
                tile = world.tiles[tx][ty]
                if tile != TileType.EMPTY:
                    # Mining successful
                    world.tiles[tx][ty] = TileType.EMPTY
                    sound_manager.play("attack")
                    
                    # Mine particles
                    color_map = {
                        TileType.DIRT: COLORS["BROWN"],
                        TileType.STONE: COLORS["GRAY"],
                        TileType.GRASS: COLORS["DARK_GREEN"],
                        TileType.WOOD: (139, 69, 19),
                        TileType.LEAVES: COLORS["GREEN"],
                        TileType.ORE: (180, 180, 220),
                        TileType.COAL: (50, 50, 50),
                        TileType.IRON: (150, 150, 150)
                    }
                    
                    color = color_map.get(tile, COLORS["GRAY"])
                    world.particle_system.add_particles(
                        tx * TILE_SIZE + TILE_SIZE // 2, ty * TILE_SIZE + TILE_SIZE // 2,
                        color, count=12, velocity_range=3, life=1.0, size=3, gravity=True
                    )
                    
                    # Drop items
                    drop_map = {
                        TileType.DIRT: ItemType.DIRT_BLOCK,
                        TileType.GRASS: ItemType.DIRT_BLOCK,
                        TileType.STONE: ItemType.STONE_BLOCK,
                        TileType.WOOD: ItemType.WOOD_BLOCK,
                        TileType.ORE: ItemType.ORE,
                        TileType.COAL: ItemType.COAL,
                        TileType.IRON: ItemType.IRON_INGOT
                    }
                    
                    if tile in drop_map:
                        world.add_item(tx * TILE_SIZE, ty * TILE_SIZE, drop_map[tile])

    def take_damage(self, amount, world, knockback=None):
        if self.hurt_timer <= 0:
            damage_dealt = max(1, amount - self.defense)
            self.health -= damage_dealt
            self.hurt_timer = 1000
            
            if knockback:
                self.vx = knockback[0]
                self.vy = knockback[1]
            else:
                self.vy = -8
            
            # Damage particles
            world.particle_system.add_particles(
                self.x + self.width // 2, self.y + self.height // 2,
                COLORS["RED"], count=20, velocity_range=4, life=1.0, size=3
            )
            
            # Screen shake could be added here
            return True
        return False

    def gain_experience(self, amount):
        self.experience += amount
        xp_needed = self.level * 100
        if self.experience >= xp_needed:
            self.level += 1
            self.experience -= xp_needed
            self.max_health += 20
            self.health = self.max_health
            return True
        return False

    def draw(self, surface, offset):
        sx, sy = int(self.x - offset[0]), int(self.y - offset[1])
        
        # Player color based on state
        if self.hurt_timer > 0:
            color = COLORS["RED"]
        elif self.sanity < 30:
            color = (200, 150, 200)  # Slightly purple when insane
        else:
            color = COLORS["WHITE"]
        
        # Draw player body
        pygame.draw.rect(surface, color, (sx, sy, self.width, self.height))
        
        # Draw eye (direction indicator)
        eye_x = sx + (self.width // 4 * 3 if self.dir > 0 else self.width // 4)
        eye_color = COLORS["BLUE"] if self.sanity > 30 else COLORS["RED"]
        pygame.draw.rect(surface, eye_color, (eye_x, sy + self.height // 4, 4, 4))
        
        # Health bar above player
        if self.health < self.max_health:
            bar_width = int((self.health / self.max_health) * self.width)
            pygame.draw.rect(surface, COLORS["RED"], (sx, sy - 15, self.width, 6))
            pygame.draw.rect(surface, COLORS["GREEN"], (sx, sy - 15, bar_width, 6))

# Item class
class Item(GameObject):
    def __init__(self, x, y, item_type, quantity=1):
        super().__init__(x, y)
        self.type = item_type
        self.quantity = quantity
        self.vy = 0
        self.bounce = 0
        self.bounce_dir = 1
        self.pickup_delay = 30
        self.lifetime = 30000  # Items despawn after 30 seconds
        self.age = 0

    def update(self, dt, world):
        self.age += dt
        if self.age > self.lifetime:
            return False
            
        self.pickup_delay = max(0, self.pickup_delay - 1)
        
        # Physics
        if not world.is_solid(self.x, self.y + self.height):
            self.vy += GRAVITY * dt / 16.67
            self.y += self.vy * dt / 16.67
        else:
            self.vy = 0
            tile_y = int((self.y + self.height) // TILE_SIZE)
            self.y = tile_y * TILE_SIZE - self.height
        
        # Bounce animation
        self.bounce += 0.15 * self.bounce_dir * dt / 16.67
        if abs(self.bounce) > 6:
            self.bounce_dir *= -1
            
        return True

    def draw(self, surface, offset):
        item_colors = {
            ItemType.WOODEN_SWORD: COLORS["BROWN"],
            ItemType.STONE_SWORD: COLORS["GRAY"],
            ItemType.IRON_SWORD: COLORS["WHITE"],
            ItemType.BOW: (139, 69, 19),
            ItemType.ARROW: (200, 150, 100),
            ItemType.TORCH: COLORS["YELLOW"],
            ItemType.LANTERN: COLORS["ORANGE"],
            ItemType.HEALTH_POTION: COLORS["RED"],
            ItemType.DIRT_BLOCK: COLORS["BROWN"],
            ItemType.STONE_BLOCK: COLORS["GRAY"],
            ItemType.WOOD_BLOCK: (139, 69, 19),
            ItemType.COAL: (50, 50, 50),
            ItemType.IRON_INGOT: (150, 150, 150),
            ItemType.ORE: (180, 180, 220)
        }
        
        color = item_colors.get(self.type, COLORS["YELLOW"])
        rect = pygame.Rect(
            int(self.x - offset[0]),
            int(self.y - offset[1] + self.bounce),
            self.width, self.height
        )
        
        pygame.draw.rect(surface, color, rect)
        pygame.draw.rect(surface, (color[0] // 2, color[1] // 2, color[2] // 2), rect, 2)
        
        # Draw quantity if > 1
        if self.quantity > 1:
            font = pygame.font.Font(None, 20)
            text = font.render(str(self.quantity), True, COLORS["WHITE"])
            surface.blit(text, (rect.x + 2, rect.y + 2))

# Enhanced World class
class World:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.tiles = [[TileType.EMPTY for _ in range(height)] for _ in range(width)]
        self.light_map = [[0.0 for _ in range(height)] for _ in range(width)]
        self.seed = random.randint(0, 9999)
        
        # Game entities
        self.player = None
        self.items = []
        self.enemies = []
        self.projectiles = []
        self.light_sources = []
        self.crafting_stations = {}
        
        # Systems
        self.particle_system = ParticleSystem()
        
        # Time and environment
        self.time = 0
        self.day_cycle = 0  # 0-1, where 0.5 is noon
        self.danger_level = 1.0
        
        # Generation
        self.corruption_centers = []
        self.caves = []
        
        self._generate_world()

    def _generate_world(self):
        """Generate the world with improved terrain generation"""
        
        # Generate base terrain
        for x in range(self.width):
            # Multiple octaves for more interesting terrain
            height_noise = noise.pnoise1(x * 0.05, octaves=6, persistence=0.6, lacunarity=2.0, base=self.seed)
            cave_noise = noise.pnoise1(x * 0.08, octaves=4, persistence=0.4, lacunarity=1.8, base=self.seed + 1000)
            
            surface_height = int(self.height * 0.4 + height_noise * 30)
            
            for y in range(self.height):
                if y > surface_height:
                    depth = y - surface_height
                    
                    # Surface layer
                    if depth == 1:
                        self.tiles[x][y] = TileType.GRASS
                    elif depth < 4:
                        self.tiles[x][y] = TileType.DIRT
                    elif depth < 20:
                        if random.random() < 0.8:
                            self.tiles[x][y] = TileType.STONE
                        else:
                            self.tiles[x][y] = TileType.DIRT
                    else:
                        # Deep underground
                        self.tiles[x][y] = TileType.STONE
                        
                        # Ore generation
                        ore_chance = 0.02 + (depth - 20) * 0.001
                        if random.random() < ore_chance:
                            if random.random() < 0.3:
                                self.tiles[x][y] = TileType.IRON
                            elif random.random() < 0.6:
                                self.tiles[x][y] = TileType.COAL
                            else:
                                self.tiles[x][y] = TileType.ORE
                    
                    # Cave generation
                    if depth > 10 and cave_noise > 0.3:
                        self.tiles[x][y] = TileType.EMPTY

        # Generate trees
        self._generate_vegetation()
        
        # Generate corruption zones
        self._generate_corruption()
        
        # Generate underground structures
        self._generate_caves()
        
        # Place initial light source at spawn
        spawn_x = self.width // 2
        spawn_surface = self._find_surface(spawn_x)
        self.add_light_source(spawn_x * TILE_SIZE, (spawn_surface - 1) * TILE_SIZE, 8, COLORS["YELLOW"], True)

    def _generate_vegetation(self):
        """Generate trees and other vegetation"""
        for x in range(10, self.width - 10, 3):
            surface_y = self._find_surface(x)
            if surface_y and random.random() < 0.2:
                tree_height = random.randint(4, 8)
                
                # Tree trunk
                for ty in range(surface_y - tree_height, surface_y):
                    if ty >= 0:
                        self.tiles[x][ty] = TileType.WOOD
                
                # Tree crown
                crown_radius = random.randint(2, 3)
                crown_center_y = surface_y - tree_height
                
                for dx in range(-crown_radius, crown_radius + 1):
                    for dy in range(-crown_radius, crown_radius):
                        if dx*dx + dy*dy <= crown_radius*crown_radius:
                            lx, ly = x + dx, crown_center_y + dy
                            if (0 <= lx < self.width and 0 <= ly < self.height and 
                                self.tiles[lx][ly] == TileType.EMPTY):
                                self.tiles[lx][ly] = TileType.LEAVES

    def _generate_corruption(self):
        """Generate corruption zones"""
        num_corruption = random.randint(3, 6)
        
        for _ in range(num_corruption):
            cx = random.randint(50, self.width - 50)
            cy = random.randint(int(self.height * 0.3), int(self.height * 0.9))
            radius = random.randint(8, 20)
            
            self.corruption_centers.append((cx, cy, radius))
            
            # Spread corruption
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    nx, ny = cx + dx, cy + dy
                    if (0 <= nx < self.width and 0 <= ny < self.height):
                        distance = math.sqrt(dx*dx + dy*dy)
                        if distance <= radius:
                            corruption_chance = 1.0 - (distance / radius)
                            if random.random() < corruption_chance * 0.7:
                                if self.tiles[nx][ny] in [TileType.DIRT, TileType.STONE, TileType.GRASS]:
                                    self.tiles[nx][ny] = TileType.CORRUPTION

    def _generate_caves(self):
        """Generate cave systems"""
        num_caves = random.randint(2, 4)
        
        for _ in range(num_caves):
            start_x = random.randint(20, self.width - 20)
            start_y = random.randint(int(self.height * 0.5), int(self.height * 0.8))
            
            self._carve_cave(start_x, start_y, random.randint(20, 40))

    def _carve_cave(self, start_x, start_y, length):
        """Carve out a cave system"""
        x, y = start_x, start_y
        direction = random.uniform(0, 2 * math.pi)
        
        for i in range(length):
            # Carve cave
            radius = random.randint(2, 4)
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    if dx*dx + dy*dy <= radius*radius:
                        cx, cy = int(x + dx), int(y + dy)
                        if 0 <= cx < self.width and 0 <= cy < self.height:
                            if self.tiles[cx][cy] in [TileType.STONE, TileType.DIRT]:
                                self.tiles[cx][cy] = TileType.EMPTY
            
            # Random walk
            direction += random.uniform(-0.5, 0.5)
            x += math.cos(direction) * 2
            y += math.sin(direction) * 1.5
            
            # Bounds check
            if not (5 <= x < self.width - 5 and 5 <= y < self.height - 5):
                break

    def _find_surface(self, x):
        """Find the surface level at given x coordinate"""
        if not (0 <= x < self.width):
            return None
        for y in range(self.height):
            if self.tiles[x][y] != TileType.EMPTY:
                return y
        return self.height - 1

    def add_light_source(self, x, y, radius, color, permanent=False):
        """Add a light source to the world"""
        self.light_sources.append({
            "x": x,
            "y": y,
            "radius": radius,
            "color": color,
            "permanent": permanent,
            "flicker": random.random() < 0.4,
            "intensity": 1.0
        })

    def add_item(self, x, y, item_type, quantity=1):
        """Add an item to the world"""
        self.items.append(Item(x, y, item_type, quantity))

    def spawn_enemy(self, enemy_type, x=None, y=None):
        """Spawn an enemy at specified or random location"""
        if x is None or y is None:
            # Find a suitable spawn location
            attempts = 0
            while attempts < 100:
                x = random.randint(50, self.width - 50) * TILE_SIZE
                y = random.randint(10, self.height - 50) * TILE_SIZE
                if not self.is_solid(x, y):
                    break
                attempts += 1
        
        enemy = Enemy(x, y, enemy_type)
        # Scale enemy stats based on danger level
        enemy.health = int(enemy.health * self.danger_level)
        enemy.damage = int(enemy.damage * self.danger_level)
        self.enemies.append(enemy)

    def update_lighting(self):
        """Update the lighting system with optimization"""
        # Clear light map
        for x in range(self.width):
            for y in range(self.height):
                self.light_map[x][y] = 0.0
        
        # Day/night ambient light
        ambient_light = 0.8 if 0.25 < self.day_cycle < 0.75 else 0.1
        
        for light in self.light_sources:
            lx, ly = int(light["x"] // TILE_SIZE), int(light["y"] // TILE_SIZE)
            radius = light["radius"]
            
            # Flicker effect
            if light.get("flicker", False):
                radius += random.uniform(-1.0, 1.0)
                light["intensity"] = 0.8 + random.uniform(0, 0.4)
            
            # Light propagation using flood fill
            visited = set()
            queue = deque([(lx, ly, light["intensity"])])
            
            while queue:
                x, y, intensity = queue.popleft()
                
                if (x, y) in visited:
                    continue
                if x < 0 or x >= self.width or y < 0 or y >= self.height:
                    continue
                if intensity <= 0.05:
                    continue
                
                visited.add((x, y))
                self.light_map[x][y] = max(self.light_map[x][y], intensity)
                
                distance = math.sqrt((x - lx)**2 + (y - ly)**2)
                if distance < radius:
                    falloff = 0.85
                    if self.is_solid(x * TILE_SIZE, y * TILE_SIZE):
                        falloff = 0.2  # Light doesn't penetrate solid blocks well
                    
                    new_intensity = intensity * falloff
                    
                    # Add neighboring cells to queue
                    for dx, dy in [(0, 1), (1, 0), (0, -1), (-1, 0)]:
                        queue.append((x + dx, y + dy, new_intensity))
        
        # Apply ambient light
        for x in range(self.width):
            for y in range(self.height):
                self.light_map[x][y] = max(self.light_map[x][y], ambient_light)

    def is_solid(self, x, y):
        """Check if a position is solid"""
        tx, ty = int(x // TILE_SIZE), int(y // TILE_SIZE)
        if tx < 0 or tx >= self.width or ty < 0 or ty >= self.height:
            return True
        
        solid_tiles = {TileType.DIRT, TileType.STONE, TileType.GRASS, TileType.WOOD, 
                      TileType.CORRUPTION, TileType.ORE, TileType.COAL, TileType.IRON}
        return self.tiles[tx][ty] in solid_tiles

    def update(self, dt):
        """Update world systems"""
        self.time += dt
        
        # Update day/night cycle
        self.day_cycle = (self.time / DAY_LENGTH) % 1.0
        
        # Update danger level based on time and location
        if self.day_cycle < 0.25 or self.day_cycle > 0.75:  # Night time
            self.danger_level = 1.5
        else:
            self.danger_level = 1.0
        
        # Update systems
        self.particle_system.update(dt)
        
        # Update items
        self.items = [item for item in self.items if item.update(dt, self)]
        
        # Update enemies
        for enemy in self.enemies[:]:
            enemy.update(dt, self)
            if enemy.health <= 0:
                # Drop loot
                if random.random() < 0.4:
                    self.add_item(enemy.x, enemy.y, ItemType.HEALTH_POTION)
                if random.random() < 0.2:
                    weapons = [ItemType.WOODEN_SWORD, ItemType.STONE_SWORD]
                    self.add_item(enemy.x, enemy.y, random.choice(weapons))
                
                self.enemies.remove(enemy)
                
                # Player gains experience
                if self.player:
                    xp_gained = enemy.max_health() // 4
                    self.player.gain_experience(xp_gained)
        
        # Update projectiles
        for projectile in self.projectiles[:]:
            if not projectile.update(dt, self):
                self.projectiles.remove(projectile)
            else:
                # Check projectile vs enemy collisions
                proj_rect = projectile.get_rect()
                for enemy in self.enemies:
                    if enemy.visible and proj_rect.colliderect(enemy.get_rect()):
                        if enemy.take_damage(projectile.damage):
                            # Hit particles
                            self.particle_system.add_particles(
                                enemy.x + enemy.width // 2, enemy.y + enemy.height // 2,
                                COLORS["RED"], count=8, velocity_range=2, life=0.5, size=3
                            )
                        self.projectiles.remove(projectile)
                        break
        
        # Spawn enemies periodically
        if len(self.enemies) < 8 and random.random() < 0.0005 * self.danger_level:
            enemy_types = [EnemyType.SLIME, EnemyType.ZOMBIE, EnemyType.SPIDER]
            if self.day_cycle < 0.25 or self.day_cycle > 0.75:  # Night enemies
                enemy_types.extend([EnemyType.GHOST, EnemyType.SHADOW, EnemyType.WRAITH])
            
            self.spawn_enemy(random.choice(enemy_types))
        
        # Update lighting periodically
        if self.time % 1000 < dt:
            self.update_lighting()

    def get_tile_color(self, tile_type, light_level=1.0):
        """Get the color for a tile type with lighting applied"""
        base_colors = {
            TileType.DIRT: COLORS["BROWN"],
            TileType.STONE: COLORS["GRAY"],
            TileType.GRASS: COLORS["DARK_GREEN"],
            TileType.WOOD: (139, 69, 19),
            TileType.LEAVES: COLORS["GREEN"],
            TileType.CORRUPTION: COLORS["PURPLE"],
            TileType.ORE: (180, 180, 220),
            TileType.COAL: (50, 50, 50),
            TileType.IRON: (150, 150, 150),
            TileType.WATER: COLORS["BLUE"]
        }
        
        color = base_colors.get(tile_type, COLORS["WHITE"])
        
        # Apply lighting
        if light_level < 1.0:
            min_light = 0.15
            light_level = max(min_light, light_level)
            color = tuple(int(c * light_level) for c in color)
        
        return color

    def draw(self, surface, camera_offset):
        """Draw the world with optimized rendering"""
        start_x = max(0, int(camera_offset[0] // TILE_SIZE) - 1)
        end_x = min(self.width, int((camera_offset[0] + SCREEN_WIDTH) // TILE_SIZE) + 2)
        start_y = max(0, int(camera_offset[1] // TILE_SIZE) - 1)
        end_y = min(self.height, int((camera_offset[1] + SCREEN_HEIGHT) // TILE_SIZE) + 2)
        
        # Draw tiles
        for x in range(start_x, end_x):
            for y in range(start_y, end_y):
                tile = self.tiles[x][y]
                if tile == TileType.EMPTY:
                    continue
                
                screen_x = x * TILE_SIZE - camera_offset[0]
                screen_y = y * TILE_SIZE - camera_offset[1]
                
                # Skip tiles outside screen
                if (screen_x < -TILE_SIZE or screen_x > SCREEN_WIDTH or 
                    screen_y < -TILE_SIZE or screen_y > SCREEN_HEIGHT):
                    continue
                
                light_level = self.light_map[x][y]
                color = self.get_tile_color(tile, light_level)
                
                pygame.draw.rect(surface, color, (screen_x, screen_y, TILE_SIZE, TILE_SIZE))
                
                # Add texture/detail for some tiles
                if tile == TileType.STONE and light_level > 0.3:
                    detail_color = tuple(max(0, c - 30) for c in color)
                    pygame.draw.rect(surface, detail_color, (screen_x, screen_y, TILE_SIZE, TILE_SIZE), 1)
                elif tile == TileType.CORRUPTION:
                    # Pulsing corruption effect
                    pulse = abs(math.sin(self.time * 0.005)) * 0.3
                    pulse_color = tuple(min(255, int(c + c * pulse)) for c in color)
                    pygame.draw.rect(surface, pulse_color, (screen_x, screen_y, TILE_SIZE, TILE_SIZE))
        
        # Draw items
        for item in self.items:
            if self._is_on_screen(item, camera_offset):
                item.draw(surface, camera_offset)
        
        # Draw enemies
        for enemy in self.enemies:
            if enemy.visible and self._is_on_screen(enemy, camera_offset):
                enemy.draw(surface, camera_offset)
        
        # Draw projectiles
        for projectile in self.projectiles:
            if self._is_on_screen(projectile, camera_offset):
                projectile.draw(surface, camera_offset)
        
        # Draw light sources
        for light in self.light_sources:
            if light.get("permanent", False):
                lx = light["x"] - camera_offset[0]
                ly = light["y"] - camera_offset[1]
                if -50 < lx < SCREEN_WIDTH + 50 and -50 < ly < SCREEN_HEIGHT + 50:
                    # Draw flame effect
                    flame_size = int(8 + 4 * light["intensity"])
                    if light.get("flicker", False):
                        flame_size += random.randint(-2, 2)
                    
                    pygame.draw.circle(surface, light["color"], (int(lx), int(ly)), flame_size)
                    inner_color = tuple(min(255, c + 50) for c in light["color"])
                    pygame.draw.circle(surface, inner_color, (int(lx), int(ly)), flame_size // 2)
        
        # Draw particles
        self.particle_system.draw(surface, camera_offset)

    def _is_on_screen(self, obj, camera_offset):
        """Check if an object is visible on screen"""
        margin = 50
        return (obj.x - camera_offset[0] > -margin and 
                obj.x - camera_offset[0] < SCREEN_WIDTH + margin and
                obj.y - camera_offset[1] > -margin and 
                obj.y - camera_offset[1] < SCREEN_HEIGHT + margin)

# Crafting System
class CraftingSystem:
    def __init__(self):
        self.recipes = CRAFTING_RECIPES

    def can_craft(self, recipe_item, inventory, station_type=None):
        """Check if a recipe can be crafted"""
        if recipe_item not in self.recipes:
            return False

        recipe = self.recipes[recipe_item]

        # Check if correct crafting station is available
        if recipe.get("station") and recipe["station"] != station_type:
            return False

        # Check ingredients
        inventory_count = defaultdict(int)
        for item in inventory:
            if item:
                inventory_count[item] += 1

        for ingredient, needed in recipe["ingredients"].items():
            if inventory_count[ingredient] < needed:
                return False

        return True

    def craft_item(self, recipe_item, inventory):
        """Craft an item and remove ingredients from inventory.
        Places the crafted item in the first available slot."""
        if not self.can_craft(recipe_item, inventory):
            return False

        recipe = self.recipes[recipe_item]

        # Remove ingredients
        ingredients_copy = recipe["ingredients"].copy()
        for ingredient, needed in ingredients_copy.items():
            removed = 0
            for i in range(len(inventory)):
                if removed >= needed:
                    break
                if inventory[i] == ingredient:
                    inventory[i] = None
                    removed += 1

        # Add crafted item(s) to the first available slot
        quantity = recipe.get("quantity", 1)
        for _ in range(quantity):
            for i in range(len(inventory)):
                if inventory[i] is None:
                    inventory[i] = recipe_item
                    break

        return True

class Game:
    
    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Enhanced Horror Survival Game")
        self.clock = pygame.time.Clock()
        
        # Game state
        self.state = GameState.PLAYING
        self.font = pygame.font.Font(None, 24)
        self.small_font = pygame.font.Font(None, 18)
        
        # Systems
        self.sound_manager = SoundManager()
        self.crafting_system = CraftingSystem()
        
        # Load sounds
        for sound_name in ["jump", "attack", "hurt", "pickup", "place"]:
            self.sound_manager.load_sound(sound_name)
        
        # Initialize world
        self.world = World(500, 300)
        
        # Initialize player
        spawn_x = self.world.width // 2 * TILE_SIZE
        spawn_surface = self.world._find_surface(self.world.width // 2)
        spawn_y = (spawn_surface - 3) * TILE_SIZE if spawn_surface else TILE_SIZE * 50
        
        self.player = Player(spawn_x, spawn_y)
        self.world.player = self.player
        
        # Give player starting items
        self.player.inventory[0] = ItemType.WOODEN_SWORD
        self.player.inventory[1] = ItemType.TORCH
        self.player.inventory[2] = ItemType.HEALTH_POTION
        
        # Camera
        self.camera_x = 0
        self.camera_y = 0
        self.camera_shake = 0
        
        # UI state
        self.show_crafting = False
        self.crafting_scroll = 0
        
        # Performance tracking
        self.fps = 60
        self.frame_time = 0

    def handle_events(self):
        """Handle pygame events"""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.state == GameState.PLAYING:
                        self.state = GameState.PAUSE
                    elif self.state == GameState.PAUSE:
                        self.state = GameState.PLAYING
                    elif self.state == GameState.CRAFTING:
                        self.show_crafting = False
                        self.state = GameState.PLAYING
                
                elif event.key >= pygame.K_1 and event.key <= pygame.K_9:
                    slot = event.key - pygame.K_1
                    if slot < INVENTORY_SIZE:
                        self.player.selected = slot
                
                elif event.key == pygame.K_0:
                    self.player.selected = 9 if INVENTORY_SIZE > 9 else 0
                
                elif event.key == pygame.K_e:
                    self.player.use_item(self.world, self.sound_manager)
                
                elif event.key == pygame.K_c:
                    self.show_crafting = not self.show_crafting
                    self.state = GameState.CRAFTING if self.show_crafting else GameState.PLAYING
                
                elif event.key == pygame.K_i:
                    self.state = GameState.INVENTORY if self.state == GameState.PLAYING else GameState.PLAYING
            
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if self.state == GameState.PLAYING:
                    if event.button == 1:  # Left click - Attack
                        mouse_pos = pygame.mouse.get_pos()
                        self.player.attack(self.world, self.sound_manager, mouse_pos, (self.camera_x, self.camera_y))
                    
                    elif event.button == 3:  # Right click - Mine/Place
                        mouse_pos = pygame.mouse.get_pos()
                        keys = pygame.key.get_pressed()
                        
                        if keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]:
                            self.player.place_block(self.world, self.sound_manager, mouse_pos, (self.camera_x, self.camera_y))
                        else:
                            self.player.mine_block(self.world, self.sound_manager, mouse_pos, (self.camera_x, self.camera_y))
                
                elif self.state == GameState.CRAFTING:
                    # Handle crafting clicks
                    self._handle_crafting_click(event.pos)
            
            elif event.type == pygame.MOUSEWHEEL:
                if self.state == GameState.CRAFTING:
                    self.crafting_scroll -= event.y * 30
                    self.crafting_scroll = max(0, self.crafting_scroll)
                else:
                    # Scroll through inventory
                    if event.y > 0:
                        self.player.selected = (self.player.selected - 1) % INVENTORY_SIZE
                    else:
                        self.player.selected = (self.player.selected + 1) % INVENTORY_SIZE
        
        return True

    def _handle_crafting_click(self, pos):
        """Handle clicks in crafting menu"""
        craft_area_x, craft_area_y = SCREEN_WIDTH - 400, 100
        
        if pos[0] < craft_area_x:
            return
        
        y_offset = pos[1] - craft_area_y + self.crafting_scroll
        recipe_height = 60
        recipe_index = y_offset // recipe_height
        
        recipes = list(CRAFTING_RECIPES.keys())
        if 0 <= recipe_index < len(recipes):
            recipe_item = recipes[recipe_index]
            if self.crafting_system.can_craft(recipe_item, self.player.inventory):
                if self.crafting_system.craft_item(recipe_item, self.player.inventory):
                    self.sound_manager.play("pickup")

    def update(self, dt):
        """Update game state"""
        if self.state not in [GameState.PLAYING, GameState.CRAFTING]:
            return
        
        # Update player
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys, self.world, self.sound_manager)
        
        # Update world
        self.world.update(dt)
        
        # Update sound
        self.sound_manager.update(dt, self.world.day_cycle)
        
        # Update camera with smooth following
        target_x = self.player.x - SCREEN_WIDTH // 2
        target_y = self.player.y - SCREEN_HEIGHT // 2
        
        self.camera_x += (target_x - self.camera_x) * 0.1
        self.camera_y += (target_y - self.camera_y) * 0.1
        
        # Camera shake
        if self.camera_shake > 0:
            self.camera_shake -= dt
            shake_intensity = min(10, self.camera_shake / 10)
            self.camera_x += random.uniform(-shake_intensity, shake_intensity)
            self.camera_y += random.uniform(-shake_intensity, shake_intensity)
        
        # Bounds checking for camera
        self.camera_x = max(0, min(self.camera_x, self.world.width * TILE_SIZE - SCREEN_WIDTH))
        self.camera_y = max(0, min(self.camera_y, self.world.height * TILE_SIZE - SCREEN_HEIGHT))
        
        # Check game over
        if self.player.health <= 0:
            self.state = GameState.GAME_OVER
        
        # Track performance
        self.fps = self.clock.get_fps()

    def draw(self):
        """Draw the game"""
        self.screen.fill(COLORS["BLACK"])
        
        if self.state == GameState.PLAYING or self.state == GameState.CRAFTING:
            # Draw world
            self.world.draw(self.screen, (self.camera_x, self.camera_y))
            
            # Draw player
            self.player.draw(self.screen, (self.camera_x, self.camera_y))
            
            # Draw UI
            self._draw_ui()
            
            if self.state == GameState.CRAFTING:
                self._draw_crafting_menu()
        
        elif self.state == GameState.GAME_OVER:
            self._draw_game_over()
        
        elif self.state == GameState.PAUSE:
            self._draw_pause_menu()
        
        elif self.state == GameState.INVENTORY:
            self._draw_inventory()
        
        # Draw performance info
        if pygame.key.get_pressed()[pygame.K_F3]:
            self._draw_debug_info()
        
        pygame.display.flip()

    def _draw_ui(self):
        """Draw the main game UI"""
        # Health bar
        health_width = int(250 * (self.player.health / self.player.max_health))
        pygame.draw.rect(self.screen, COLORS["RED"], (20, 20, 250, 25))
        pygame.draw.rect(self.screen, COLORS["GREEN"], (20, 20, health_width, 25))
        health_text = self.font.render(f"Health: {self.player.health}/{self.player.max_health}", True, COLORS["WHITE"])
        self.screen.blit(health_text, (25, 25))
        
        # Sanity bar
        sanity_width = int(250 * (self.player.sanity / self.player.max_sanity))
        sanity_color = COLORS["BLUE"] if self.player.sanity > 30 else COLORS["PURPLE"]
        pygame.draw.rect(self.screen, COLORS["PURPLE"], (20, 50, 250, 25))
        pygame.draw.rect(self.screen, sanity_color, (20, 50, sanity_width, 25))
        sanity_text = self.font.render(f"Sanity: {int(self.player.sanity)}/{self.player.max_sanity}", True, COLORS["WHITE"])
        self.screen.blit(sanity_text, (25, 55))
        
        # Experience and level
        level_text = self.font.render(f"Level: {self.player.level}", True, COLORS["YELLOW"])
        self.screen.blit(level_text, (20, 85))
        
        xp_needed = self.player.level * 100
        xp_progress = int(250 * (self.player.experience / xp_needed))
        pygame.draw.rect(self.screen, COLORS["GRAY"], (20, 110, 250, 15))
        pygame.draw.rect(self.screen, COLORS["YELLOW"], (20, 110, xp_progress, 15))
        
        # Day/Night indicator
        time_text = "Day" if 0.25 < self.world.day_cycle < 0.75 else "Night"
        time_color = COLORS["YELLOW"] if time_text == "Day" else COLORS["BLUE"]
        time_surface = self.font.render(f"Time: {time_text}", True, time_color)
        self.screen.blit(time_surface, (SCREEN_WIDTH - 150, 20))
        
        # Danger level indicator
        danger_text = f"Danger: {self.world.danger_level:.1f}x"
        danger_color = COLORS["WHITE"] if self.world.danger_level <= 1.0 else COLORS["RED"]
        danger_surface = self.font.render(danger_text, True, danger_color)
        self.screen.blit(danger_surface, (SCREEN_WIDTH - 150, 50))
        
        # Enemy count
        enemy_text = f"Enemies: {len(self.world.enemies)}"
        enemy_surface = self.small_font.render(enemy_text, True, COLORS["WHITE"])
        self.screen.blit(enemy_surface, (SCREEN_WIDTH - 150, 80))
        
        # Inventory hotbar
        hotbar_start_x = (SCREEN_WIDTH - INVENTORY_SIZE * 40) // 2
        hotbar_y = SCREEN_HEIGHT - 60
        
        for i in range(INVENTORY_SIZE):
            x = hotbar_start_x + i * 40
            
            # Slot background
            slot_color = COLORS["YELLOW"] if i == self.player.selected else COLORS["GRAY"]
            pygame.draw.rect(self.screen, slot_color, (x, hotbar_y, 35, 35), 2)
            pygame.draw.rect(self.screen, COLORS["BLACK"], (x + 2, hotbar_y + 2, 31, 31))
            
            # Item
            item = self.player.inventory[i] if i < len(self.player.inventory) else None
            if item:
                item_colors = {
                    ItemType.WOODEN_SWORD: COLORS["BROWN"],
                    ItemType.STONE_SWORD: COLORS["GRAY"],
                    ItemType.IRON_SWORD: COLORS["WHITE"],
                    ItemType.BOW: (139, 69, 19),
                    ItemType.ARROW: (200, 150, 100),
                    ItemType.TORCH: COLORS["YELLOW"],
                    ItemType.LANTERN: COLORS["ORANGE"],
                    ItemType.HEALTH_POTION: COLORS["RED"],
                    ItemType.DIRT_BLOCK: COLORS["BROWN"],
                    ItemType.STONE_BLOCK: COLORS["GRAY"],
                    ItemType.WOOD_BLOCK: (139, 69, 19),
                    ItemType.COAL: (50, 50, 50),
                    ItemType.IRON_INGOT: (150, 150, 150)
                }
                
                color = item_colors.get(item, COLORS["WHITE"])
                pygame.draw.rect(self.screen, color, (x + 5, hotbar_y + 5, 25, 25))
                
                # Item number
                number = str((i + 1) % 10)
                num_surface = self.small_font.render(number, True, COLORS["WHITE"])
                self.screen.blit(num_surface, (x + 2, hotbar_y - 15))
        
        # Instructions
        instructions = [
            "WASD/Arrows: Move | Space: Jump | Mouse: Attack/Mine",
            "Shift+Right Click: Place | E: Use Item | C: Crafting",
            "1-9,0: Select Item | I: Inventory | F3: Debug | ESC: Pause"
        ]
        
        for i, instruction in enumerate(instructions):
            text = self.small_font.render(instruction, True, COLORS["WHITE"])
            self.screen.blit(text, (10, SCREEN_HEIGHT - 100 + i * 20))

    def _draw_crafting_menu(self):
        """Draw crafting interface"""
        # Semi-transparent overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 128))
        self.screen.blit(overlay, (0, 0))
        
        # Crafting panel
        panel_x, panel_y = SCREEN_WIDTH - 450, 50
        panel_width, panel_height = 400, SCREEN_HEIGHT - 100
        
        pygame.draw.rect(self.screen, COLORS["GRAY"], (panel_x, panel_y, panel_width, panel_height))
        pygame.draw.rect(self.screen, COLORS["WHITE"], (panel_x, panel_y, panel_width, panel_height), 3)
        
        # Title
        title = self.font.render("CRAFTING", True, COLORS["WHITE"])
        self.screen.blit(title, (panel_x + 20, panel_y + 20))
        
        # Recipe list
        recipe_y = panel_y + 60
        visible_height = panel_height - 100
        
        for i, (recipe_item, recipe) in enumerate(CRAFTING_RECIPES.items()):
            y = recipe_y + i * 60 - self.crafting_scroll
            
            if y < panel_y + 50 or y > panel_y + visible_height:
                continue
            
            # Can craft check
            can_craft = self.crafting_system.can_craft(recipe_item, self.player.inventory)
            bg_color = COLORS["DARK_GREEN"] if can_craft else COLORS["BROWN"]
            text_color = COLORS["WHITE"] if can_craft else COLORS["GRAY"]
            
            # Recipe background
            pygame.draw.rect(self.screen, bg_color, (panel_x + 10, y, panel_width - 20, 50))
            pygame.draw.rect(self.screen, COLORS["WHITE"], (panel_x + 10, y, panel_width - 20, 50), 1)
            
            # Recipe name
            item_name = recipe_item.name.replace("_", " ").title()
            name_surface = self.font.render(item_name, True, text_color)
            self.screen.blit(name_surface, (panel_x + 20, y + 5))
            
            # Ingredients
            ingredients_text = " + ".join([f"{count}x {item.name.replace('_', ' ')}" 
                                         for item, count in recipe["ingredients"].items()])
            ingredients_surface = self.small_font.render(ingredients_text, True, text_color)
            self.screen.blit(ingredients_surface, (panel_x + 20, y + 25))
            
            # Station requirement
            if recipe.get("station"):
                station_text = f"Requires: {recipe['station'].name.replace('_', ' ')}"
                station_surface = self.small_font.render(station_text, True, COLORS["ORANGE"])
                self.screen.blit(station_surface, (panel_x + 20, y + 40))
        
        # Instructions
        instr_text = "Click recipe to craft | Mouse wheel to scroll | C or ESC to close"
        instr_surface = self.small_font.render(instr_text, True, COLORS["WHITE"])
        self.screen.blit(instr_surface, (panel_x + 20, panel_y + panel_height - 30))

    def _draw_game_over(self):
        """Draw game over screen"""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((100, 0, 0, 200))
        self.screen.blit(overlay, (0, 0))
        
        # Game over text
        game_over_font = pygame.font.Font(None, 72)
        game_over_text = game_over_font.render("GAME OVER", True, COLORS["RED"])
        text_rect = game_over_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 50))
        self.screen.blit(game_over_text, text_rect)
        
        # Stats
        stats = [
            f"Level Reached: {self.player.level}",
            f"Enemies Defeated: {self.player.experience // 25}",
            f"Time Survived: {int(self.world.time / 1000)}s"
        ]
        
        for i, stat in enumerate(stats):
            stat_surface = self.font.render(stat, True, COLORS["WHITE"])
            stat_rect = stat_surface.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + i * 30))
            self.screen.blit(stat_surface, stat_rect)
        
        # Instructions
        restart_text = self.font.render("Press ESC to exit", True, COLORS["YELLOW"])
        restart_rect = restart_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 100))
        self.screen.blit(restart_text, restart_rect)

    def _draw_pause_menu(self):
        """Draw pause menu"""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))
        
        pause_text = self.font.render("PAUSED", True, COLORS["WHITE"])
        text_rect = pause_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
        self.screen.blit(pause_text, text_rect)
        
        resume_text = self.small_font.render("Press ESC to resume", True, COLORS["YELLOW"])
        resume_rect = resume_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 30))
        self.screen.blit(resume_text, resume_rect)

    def _draw_inventory(self):
        """Draw full inventory screen"""
        # Similar to crafting menu but shows all items
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))
        
        # Inventory panel
        panel_x = SCREEN_WIDTH // 2 - 200
        panel_y = SCREEN_HEIGHT // 2 - 150
        panel_width, panel_height = 400, 300
        
        pygame.draw.rect(self.screen, COLORS["GRAY"], (panel_x, panel_y, panel_width, panel_height))
        pygame.draw.rect(self.screen, COLORS["WHITE"], (panel_x, panel_y, panel_width, panel_height), 3)
        
        title = self.font.render("INVENTORY", True, COLORS["WHITE"])
        self.screen.blit(title, (panel_x + 20, panel_y + 20))
        
        # Draw inventory grid
        for i in range(INVENTORY_SIZE):
            grid_x = i % 6
            grid_y = i // 6
            
            slot_x = panel_x + 50 + grid_x * 50
            slot_y = panel_y + 80 + grid_y * 50
            
            pygame.draw.rect(self.screen, COLORS["BLACK"], (slot_x, slot_y, 40, 40))
            pygame.draw.rect(self.screen, COLORS["WHITE"], (slot_x, slot_y, 40, 40), 2)
            
            item = self.player.inventory[i] if i < len(self.player.inventory) else None
            if item:
                # Draw item (simplified)
                pygame.draw.rect(self.screen, COLORS["YELLOW"], (slot_x + 5, slot_y + 5, 30, 30))

    def _draw_debug_info(self):
        """Draw debug information"""
        debug_info = [
            f"FPS: {self.fps:.1f}",
            f"Player Pos: ({int(self.player.x)}, {int(self.player.y)})",
            f"Camera: ({int(self.camera_x)}, {int(self.camera_y)})",
            f"Enemies: {len(self.world.enemies)}",
            f"Items: {len(self.world.items)}",
            f"Particles: {len(self.world.particle_system.particles)}",
            f"Light Sources: {len(self.world.light_sources)}",
            f"Day Cycle: {self.world.day_cycle:.2f}",
            f"Danger Level: {self.world.danger_level:.1f}"
        ]
        
        for i, info in enumerate(debug_info):
            text = self.small_font.render(info, True, COLORS["GREEN"])
            self.screen.blit(text, (SCREEN_WIDTH - 200, 10 + i * 20))
    
    def draw_item_icon(self, surface, item_type, x, y, size=25):
        """Draw a detailed icon for an item type"""
        center_x, center_y = x + size // 2, y + size // 2
        
        if item_type == ItemType.WOODEN_SWORD:
            # Brown handle + light brown blade
            pygame.draw.rect(surface, (139, 69, 19), (x + size//3, y + size//4, size//6, size//2))
            pygame.draw.polygon(surface, (200, 150, 100), [
                (center_x, y + 2), (x + size//3, y + size//4), (x + 2*size//3, y + size//4)
            ])
        
        elif item_type == ItemType.STONE_SWORD:
            # Brown handle + gray blade
            pygame.draw.rect(surface, (139, 69, 19), (x + size//3, y + size//2, size//6, size//3))
            pygame.draw.polygon(surface, COLORS["GRAY"], [
                (center_x, y + 2), (x + size//4, y + size//2), (x + 3*size//4, y + size//2)
            ])
        
        elif item_type == ItemType.IRON_SWORD:
            # Dark handle + silver blade
            pygame.draw.rect(surface, (80, 40, 20), (x + size//3, y + size//2, size//6, size//3))
            pygame.draw.polygon(surface, (200, 200, 200), [
                (center_x, y + 2), (x + size//4, y + size//2), (x + 3*size//4, y + size//2)
            ])
        
        elif item_type == ItemType.BOW:
            # Curved bow shape
            pygame.draw.arc(surface, (139, 69, 19), (x + 2, y + 2, size - 4, size - 4), 0.5, 2.6, 3)
            pygame.draw.line(surface, (200, 180, 140), (x + 4, y + 6), (x + size - 4, y + size - 6), 1)
        
        elif item_type == ItemType.ARROW:
            # Arrow shaft + head + fletching
            pygame.draw.line(surface, (139, 69, 19), (x + 3, center_y), (x + size - 5, center_y), 2)
            pygame.draw.polygon(surface, COLORS["GRAY"], [
                (x + size - 3, center_y), (x + size - 8, center_y - 2), (x + size - 8, center_y + 2)
            ])
            pygame.draw.lines(surface, COLORS["RED"], False, [
                (x + 3, center_y - 2), (x + 6, center_y), (x + 3, center_y + 2)
            ], 1)
        
        elif item_type == ItemType.TORCH:
            # Stick + flame
            pygame.draw.rect(surface, (139, 69, 19), (center_x - 1, y + 8, 3, size - 8))
            pygame.draw.circle(surface, COLORS["ORANGE"], (center_x, y + 6), 4)
            pygame.draw.circle(surface, COLORS["YELLOW"], (center_x, y + 6), 2)
        
        elif item_type == ItemType.LANTERN:
            # Lantern frame + light
            pygame.draw.rect(surface, (100, 100, 100), (x + 6, y + 4, size - 12, size - 8), 2)
            pygame.draw.circle(surface, COLORS["YELLOW"], (center_x, center_y), 6)
            pygame.draw.circle(surface, COLORS["WHITE"], (center_x, center_y), 3)
        
        elif item_type == ItemType.HEALTH_POTION:
            # Bottle + red liquid + cork
            pygame.draw.rect(surface, (150, 150, 150), (x + 8, y + 6, size - 16, size - 10), 1)
            pygame.draw.rect(surface, COLORS["RED"], (x + 9, y + 10, size - 18, size - 16))
            pygame.draw.rect(surface, (139, 69, 19), (x + 10, y + 4, size - 20, 4))
        
        elif item_type == ItemType.COAL:
            # Irregular black chunks
            points = [(x + 3, y + 8), (x + 8, y + 4), (x + size - 5, y + 7), 
                      (x + size - 3, y + size - 6), (x + 6, y + size - 4)]
            pygame.draw.polygon(surface, (30, 30, 30), points)
            pygame.draw.polygon(surface, (60, 60, 60), points, 1)
        
        elif item_type == ItemType.ORE:
            # Crystalline structure
            pygame.draw.polygon(surface, (100, 100, 120), [
                (center_x, y + 3), (x + size - 4, y + 8), (x + size - 6, y + size - 4), 
                (x + 4, y + size - 4), (x + 6, y + 8)
            ])
            pygame.draw.polygon(surface, (180, 180, 220), [
                (center_x, y + 5), (x + size - 6, y + 10), (x + 6, y + 10)
            ])
        
        elif item_type == ItemType.IRON_INGOT:
            # Metallic bar
            pygame.draw.rect(surface, (120, 120, 120), (x + 4, y + 8, size - 8, size - 16))
            pygame.draw.rect(surface, (180, 180, 180), (x + 5, y + 9, size - 10, 4))
            pygame.draw.rect(surface, (80, 80, 80), (x + 4, y + size - 8, size - 8, 1))
        
        elif item_type in [ItemType.DIRT_BLOCK, ItemType.STONE_BLOCK, ItemType.WOOD_BLOCK]:
            # Block shapes with textures
            base_color = {
                ItemType.DIRT_BLOCK: (139, 69, 19),
                ItemType.STONE_BLOCK: (120, 120, 120),
                ItemType.WOOD_BLOCK: (160, 82, 45)
            }[item_type]
            
            pygame.draw.rect(surface, base_color, (x + 3, y + 3, size - 6, size - 6))
            # Add texture lines
            darker = tuple(max(0, c - 40) for c in base_color)
            pygame.draw.line(surface, darker, (x + 3, y + 8), (x + size - 3, y + 8), 1)
            pygame.draw.line(surface, darker, (x + 8, y + 3), (x + 8, y + size - 3), 1)
        
        elif item_type == ItemType.WORKBENCH:
            # Table with tools
            pygame.draw.rect(surface, (139, 69, 19), (x + 2, y + 4, size - 4, size - 8))
            pygame.draw.rect(surface, (100, 50, 0), (x + 2, y + size - 6, size - 4, 2))
            # Small hammer
            pygame.draw.line(surface, COLORS["GRAY"], (x + 6, y + 8), (x + 10, y + 12), 2)
        
        elif item_type == ItemType.FURNACE:
            # Furnace with opening
            pygame.draw.rect(surface, (80, 80, 80), (x + 3, y + 3, size - 6, size - 6))
            pygame.draw.rect(surface, COLORS["RED"], (x + 6, y + 8, size - 12, size - 14))
            pygame.draw.rect(surface, COLORS["ORANGE"], (x + 8, y + 10, size - 16, size - 18))
        
        else:
            # Default fallback - simple colored square
            pygame.draw.rect(surface, COLORS["WHITE"], (x + 3, y + 3, size - 6, size - 6))
            pygame.draw.rect(surface, COLORS["GRAY"], (x + 3, y + 3, size - 6, size - 6), 2)

    def run(self):
        """Main game loop"""
        running = True
        
        while running:
            dt = self.clock.tick(60)
            
            running = self.handle_events()
            self.update(dt)
            self.draw()
        
        pygame.quit()
    
# Main execution
if __name__ == "__main__":
    game = Game()
    game.run()