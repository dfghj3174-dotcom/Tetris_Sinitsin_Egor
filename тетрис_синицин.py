import arcade
import random
import sqlite3

SCREEN_WIDTH = 450
SCREEN_HEIGHT = 600
TITLE = "Tetris"

ROWS = 20
COLS = 10
CELL = 30

FIELD_WIDTH = COLS * CELL
FIELD_HEIGHT = ROWS * CELL

SHAPES = [
    [[1, 1, 1, 1]],
    [[1, 1], [1, 1]],
    [[0, 1, 0], [1, 1, 1]],
    [[1, 0, 0], [1, 1, 1]],
    [[0, 0, 1], [1, 1, 1]],
    [[0, 1, 1], [1, 1, 0]],
    [[1, 1, 0], [0, 1, 1]]
]

COLORS = [
    arcade.color.CYAN,
    arcade.color.YELLOW,
    arcade.color.PURPLE,
    arcade.color.BLUE,
    arcade.color.ORANGE,
    arcade.color.GREEN,
    arcade.color.RED
]


class Piece:

    def __init__(self):
        i = random.randrange(len(SHAPES))
        self.shape = SHAPES[i]
        self.color = COLORS[i]
        self.x = COLS // 2 - len(self.shape[0]) // 2
        self.y = ROWS - len(self.shape)


class Tetris(arcade.Window):

    def init_db(self):

        self.conn = sqlite3.connect("tetris_records.db")
        self.cursor = self.conn.cursor()

        # таблица рекордов
        self.cursor.execute("""
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            score INTEGER
        )
        """)

        # таблица сохранения игры
        self.cursor.execute("""
        CREATE TABLE IF NOT EXISTS save_data (
            id INTEGER PRIMARY KEY,
            coins INTEGER,
            gold_border INTEGER,
            slow_fall INTEGER,
            extra_life INTEGER,
            grid TEXT,
            score INTEGER,
            exp INTEGER
        )
        """)

        self.conn.commit()

    def __init__(self):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, TITLE)

        arcade.set_background_color(arcade.color.BLACK)

        self.grid = [[0 for _ in range(COLS)] for _ in range(ROWS)]

        self.piece = Piece()
        self.next_piece = Piece()

        self.has_game = False

        self.timer = 0
        self.speed = 0.5
        self.time_exp_timer = 0

        self.score = 0
        self.coins = 0
        self.exp = 0

        self.prev_state = "menu"

        self.reward_multiplier = 1
        self.reward_timer = 0

        self.extra_life = 1

        self.game_over = False
        self.paused = False

        self.game_over_alpha = 0

        # состояние игры
        self.state = "menu"

        # кнопки меню
        self.menu_play_y = 380
        self.menu_shop_y = 320
        self.menu_records_y = 260

        # кнопки
        self.pause_x = 360
        self.pause_y = 340

        self.restart_x = 360
        self.restart_y = 280

        self.home_x = 360
        self.home_y = 230

        self.button_w = 90
        self.button_h = 40

        self.button_w = 90
        self.button_h = 40

        self.continue_x = SCREEN_WIDTH // 2
        self.continue_y = 250
        self.continue_w = 180
        self.continue_h = 50

        # состояние экрана
        self.state = "menu"  # menu / game / shop / records

        # магазин
        self.shop_items = {
            "gold_border": False,
            "slow_fall": False,
            "extra_life": 0
        }

        self.init_db()
        self.load_save()

        # анимация очистки линий
        self.lines_to_clear = []
        self.clear_timer = 0
        self.clearing = False

    def save_game(self):

        import json

        grid_data = json.dumps(self.grid)

        self.cursor.execute("""
        INSERT OR REPLACE INTO save_data
        (id, coins, gold_border, slow_fall, extra_life, grid, score, exp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            1,
            self.coins,
            int(self.shop_items["gold_border"]),
            int(self.shop_items["slow_fall"]),
            self.shop_items["extra_life"],
            grid_data,
            self.score,
            self.exp
        ))

        self.conn.commit()

    def save_record(self):

        self.cursor.execute(
            "INSERT INTO records (score) VALUES (?)",
            (self.score,)
        )

        self.conn.commit()

    def get_top_records(self):

        self.cursor.execute("""
        SELECT score FROM records
        ORDER BY score DESC
        LIMIT 10
        """)

        return self.cursor.fetchall()

    def on_key_press(self, key, modifiers):

        if self.game_over or self.paused:
            return

        # влево
        if key == arcade.key.LEFT:
            if not self.collide(dx=-1):
                self.piece.x -= 1

        # вправо
        elif key == arcade.key.RIGHT:
            if not self.collide(dx=1):
                self.piece.x += 1

        # вниз
        elif key == arcade.key.DOWN:
            if not self.collide(dy=-1):
                self.piece.y -= 1

        # вращение
        elif key == arcade.key.UP:

            rotated = [list(row) for row in zip(*self.piece.shape[::-1])]

            if not self.collide(shape=rotated):
                self.piece.shape = rotated

        # быстрое падение
        elif key == arcade.key.SPACE:

            while not self.collide(dy=-1):
                self.piece.y -= 1

            self.freeze()

    def restart(self):

        self.grid = [[0 for _ in range(COLS)] for _ in range(ROWS)]

        self.piece = Piece()
        self.next_piece = Piece()

        self.timer = 0
        self.score = 0
        self.coins = 0

        self.game_over = False
        self.paused = False
        self.record_saved = False

        # сброс затемнения
        self.game_over_alpha = 0

    # закруглённая кнопка
    def draw_round_button(self, x, y, w, h, color):

        r = 12

        # основной прямоугольник
        arcade.draw_rect_filled(
            arcade.XYWH(x, y, w - r * 2, h),
            color
        )

        arcade.draw_rect_filled(
            arcade.XYWH(x, y, w, h - r * 2),
            color
        )

        # углы (сдвинуты внутрь)
        arcade.draw_circle_filled(x - w / 2 + r, y - h / 2 + r, r, color)
        arcade.draw_circle_filled(x + w / 2 - r, y - h / 2 + r, r, color)
        arcade.draw_circle_filled(x - w / 2 + r, y + h / 2 - r, r, color)
        arcade.draw_circle_filled(x + w / 2 - r, y + h / 2 - r, r, color)

    def load_save(self):

        import json

        self.cursor.execute("SELECT * FROM save_data WHERE id = 1")
        data = self.cursor.fetchone()

        if data:

            self.coins = data[1]
            self.shop_items["gold_border"] = bool(data[2])
            self.shop_items["slow_fall"] = bool(data[3])
            self.shop_items["extra_life"] = data[4]

            if data[5]:
                self.grid = json.loads(data[5])

            if data[6]:
                self.score = data[6]

            if data[7]:
                self.exp = data[7]

            self.has_game = True

    def get_ghost_y(self):

        ghost_y = self.piece.y

        while True:

            for py, row in enumerate(self.piece.shape):
                for px, val in enumerate(row):

                    if not val:
                        continue

                    x = self.piece.x + px
                    y = ghost_y + py - 1

                    if y < 0 or self.grid[y][x]:
                        return ghost_y

            ghost_y -= 1

    def on_draw(self):

        self.clear()

        # ================= RECORDS =================
        if self.state == "records":

            arcade.draw_text(
                "TOP 10",
                SCREEN_WIDTH // 2,
                520,
                arcade.color.YELLOW,
                40,
                anchor_x="center"
            )

            records = self.get_top_records()

            y = 460

            for i, rec in enumerate(records):
                arcade.draw_text(
                    f"{i + 1}. {rec[0]}",
                    SCREEN_WIDTH // 2,
                    y,
                    arcade.color.WHITE,
                    18,
                    anchor_x="center"
                )

                y -= 40

            # BACK
            self.draw_round_button(
                SCREEN_WIDTH // 2,
                100,
                120,
                40,
                arcade.color.RED
            )

            arcade.draw_text(
                "BACK",
                SCREEN_WIDTH // 2,
                100,
                arcade.color.WHITE,
                14,
                anchor_x="center",
                anchor_y="center"
            )

            return

        # ================= SHOP =================
        if self.state == "shop":
            arcade.draw_text(
                "SHOP",
                SCREEN_WIDTH / 2,
                520,
                arcade.color.YELLOW,
                40,
                anchor_x="center"
            )

            arcade.draw_text(
                f"Coins: {self.coins}",
                SCREEN_WIDTH / 2,
                480,
                arcade.color.GOLD,
                20,
                anchor_x="center"
            )

            # GOLD BORDER
            self.draw_round_button(225, 400, 220, 50, arcade.color.ORANGE)
            arcade.draw_text(
                "Gold Border - 10",
                225, 400,
                arcade.color.WHITE, 16,
                anchor_x="center",
                anchor_y="center"
            )

            # SLOW FALL
            self.draw_round_button(225, 320, 220, 50, arcade.color.BLUE)
            arcade.draw_text(
                "Slow Fall - 15",
                225, 320,
                arcade.color.WHITE, 16,
                anchor_x="center",
                anchor_y="center"
            )

            # EXTRA LIFE
            self.draw_round_button(225, 240, 220, 50, arcade.color.DARK_GREEN)
            arcade.draw_text(
                "Extra Life - 20",
                225, 240,
                arcade.color.WHITE, 16,
                anchor_x="center",
                anchor_y="center"
            )

            # HOME
            self.draw_round_button(225, 160, 120, 40, arcade.color.RED)
            arcade.draw_text(
                "HOME",
                225, 160,
                arcade.color.WHITE, 14,
                anchor_x="center",
                anchor_y="center"
            )

            return

        # ================= MENU =================
        if self.state == "menu":
            arcade.draw_text(
                "TETRIS",
                SCREEN_WIDTH // 2,
                500,
                arcade.color.WHITE,
                48,
                anchor_x="center"
            )

            # PLAY
            self.draw_round_button(
                SCREEN_WIDTH // 2,
                self.menu_play_y,
                150,
                50,
                arcade.color.GREEN
            )

            arcade.draw_text(
                "PLAY",
                SCREEN_WIDTH // 2,
                self.menu_play_y,
                arcade.color.WHITE,
                18,
                anchor_x="center",
                anchor_y="center"
            )

            # SHOP
            self.draw_round_button(
                SCREEN_WIDTH // 2,
                self.menu_shop_y,
                150,
                50,
                arcade.color.BLUE
            )

            arcade.draw_text(
                "SHOP",
                SCREEN_WIDTH // 2,
                self.menu_shop_y,
                arcade.color.WHITE,
                18,
                anchor_x="center",
                anchor_y="center"
            )

            # RECORDS
            self.draw_round_button(
                SCREEN_WIDTH // 2,
                self.menu_records_y,
                150,
                50,
                arcade.color.ORANGE
            )

            arcade.draw_text(
                "RECORDS",
                SCREEN_WIDTH // 2,
                self.menu_records_y,
                arcade.color.WHITE,
                18,
                anchor_x="center",
                anchor_y="center"
            )

            return

        # ================= START SCREEN =================
        if self.state == "start":

            arcade.draw_text(
                "READY?",
                SCREEN_WIDTH // 2,
                420,
                arcade.color.WHITE,
                40,
                anchor_x="center"
            )

            # координаты кнопок
            start_x = SCREEN_WIDTH // 2
            start_y = 320
            start_w = 180
            start_h = 60

            continue_x = SCREEN_WIDTH // 2
            continue_y = 250
            continue_w = 180
            continue_h = 50

            back_x = SCREEN_WIDTH // 2
            back_y = 170
            back_w = 120
            back_h = 40

            # START
            self.draw_round_button(start_x, start_y, start_w, start_h, arcade.color.GREEN)

            arcade.draw_text(
                "START",
                start_x,
                start_y,
                arcade.color.WHITE,
                22,
                anchor_x="center",
                anchor_y="center"
            )

            # CONTINUE
            if self.has_game:
                self.draw_round_button(
                    continue_x,
                    continue_y,
                    continue_w,
                    continue_h,
                    arcade.color.DARK_GREEN
                )

                arcade.draw_text(
                    "CONTINUE",
                    continue_x,
                    continue_y,
                    arcade.color.WHITE,
                    18,
                    anchor_x="center",
                    anchor_y="center"
                )

            # BACK
            self.draw_round_button(
                back_x,
                back_y,
                back_w,
                back_h,
                arcade.color.RED
            )

            arcade.draw_text(
                "BACK",
                back_x,
                back_y,
                arcade.color.WHITE,
                14,
                anchor_x="center",
                anchor_y="center"
            )

            return

        # ================= GAME =================

        rect = arcade.XYWH(
            FIELD_WIDTH // 2,
            FIELD_HEIGHT // 2,
            FIELD_WIDTH,
            FIELD_HEIGHT
        )

        border_color = arcade.color.WHITE

        if self.shop_items["gold_border"]:
            border_color = arcade.color.GOLD

        if self.reward_multiplier == 2:
            border_color = arcade.color.YELLOW
        elif self.reward_multiplier == 3:
            border_color = arcade.color.ORANGE
        elif self.reward_multiplier >= 4:
            border_color = arcade.color.RED

        arcade.draw_rect_outline(rect, border_color, 3)

        # GRID
        for y in range(ROWS):
            for x in range(COLS):

                if self.grid[y][x]:

                    color = self.grid[y][x]

                    if self.clearing and y in self.lines_to_clear:
                        color = arcade.color.WHITE

                    rect = arcade.XYWH(
                        x * CELL + CELL // 2,
                        y * CELL + CELL // 2,
                        CELL - 2,
                        CELL - 2
                    )

                    arcade.draw_rect_filled(rect, color)

        # GHOST PIECE
        ghost_y = self.get_ghost_y()

        for py, row in enumerate(self.piece.shape):
            for px, val in enumerate(row):

                if val:
                    rect = arcade.XYWH(
                        (self.piece.x + px) * CELL + CELL // 2,
                        (ghost_y + py) * CELL + CELL // 2,
                        CELL - 2,
                        CELL - 2
                    )

                    arcade.draw_rect_outline(rect, arcade.color.LIGHT_GRAY, 2)

        # PIECE
        for py, row in enumerate(self.piece.shape):
            for px, val in enumerate(row):

                if val:
                    rect = arcade.XYWH(
                        (self.piece.x + px) * CELL + CELL // 2,
                        (self.piece.y + py) * CELL + CELL // 2,
                        CELL - 2,
                        CELL - 2
                    )

                    arcade.draw_rect_filled(rect, self.piece.color)

        # NEXT
        arcade.draw_text("NEXT", 330, 520, arcade.color.WHITE, 16)

        for py, row in enumerate(self.next_piece.shape):
            for px, val in enumerate(row):

                if val:
                    rect = arcade.XYWH(
                        330 + px * CELL,
                        480 - py * CELL,
                        CELL - 2,
                        CELL - 2
                    )

                    arcade.draw_rect_filled(rect, self.next_piece.color)

        # BUTTONS
        self.draw_round_button(self.pause_x, self.pause_y,
                               self.button_w, self.button_h,
                               arcade.color.DARK_BLUE)

        arcade.draw_text("PAUSE",
                         self.pause_x,
                         self.pause_y,
                         arcade.color.WHITE,
                         14,
                         anchor_x="center",
                         anchor_y="center")

        self.draw_round_button(self.restart_x, self.restart_y,
                               self.button_w, self.button_h,
                               arcade.color.DARK_RED)

        arcade.draw_text("RESTART",
                         self.restart_x,
                         self.restart_y,
                         arcade.color.WHITE,
                         12,
                         anchor_x="center",
                         anchor_y="center")

        self.draw_round_button(self.home_x, self.home_y,
                               self.button_w * 0.7,
                               self.button_h * 0.7,
                               arcade.color.RED)

        arcade.draw_text("HOME",
                         self.home_x,
                         self.home_y,
                         arcade.color.WHITE,
                         12,
                         anchor_x="center",
                         anchor_y="center")

        # STATS
        arcade.draw_text(f"Score: {self.score}", 330, 170, arcade.color.WHITE, 14)
        arcade.draw_text(f"Coins: {self.coins}", 330, 140, arcade.color.GOLD, 14)
        arcade.draw_text(f"Speed Lv: {int(self.exp / 5) + 1}", 330, 110, arcade.color.CYAN, 14)

        # BONUS
        if self.reward_multiplier > 1:
            arcade.draw_text(
                f"BONUS x{self.reward_multiplier}",
                330,
                90,
                arcade.color.ORANGE,
                16
            )

            arcade.draw_text(
                f"{round(self.reward_timer, 1)} sec",
                330,
                70,
                arcade.color.YELLOW,
                12
            )

        # PAUSE SCREEN
        if self.paused:
            arcade.draw_rect_filled(
                arcade.XYWH(FIELD_WIDTH // 2, FIELD_HEIGHT // 2, FIELD_WIDTH, 120),
                (0, 0, 0, 200)
            )

            arcade.draw_text(
                "PAUSE",
                FIELD_WIDTH // 2,
                FIELD_HEIGHT // 2,
                arcade.color.YELLOW,
                40,
                anchor_x="center",
                anchor_y="center"
            )

        # сохранение рекорда
        if self.game_over and not self.record_saved:
            self.save_record()
            self.record_saved = True

        # GAME OVER
        if self.game_over:

            # затемнение
            arcade.draw_rect_filled(
                arcade.XYWH(
                    SCREEN_WIDTH // 2,
                    SCREEN_HEIGHT // 2,
                    SCREEN_WIDTH,
                    SCREEN_HEIGHT
                ),
                (0, 0, 0, int(self.game_over_alpha))
            )

            # текст
            arcade.draw_text(
                "GAME OVER",
                SCREEN_WIDTH // 2,
                SCREEN_HEIGHT // 2 + 40,
                arcade.color.RED,
                40,
                anchor_x="center"
            )

            # CONTINUE
            if self.shop_items["extra_life"] > 0:
                self.draw_round_button(
                    SCREEN_WIDTH // 2,
                    SCREEN_HEIGHT // 2 - 20,
                    160,
                    40,
                    arcade.color.DARK_GREEN
                )

                arcade.draw_text(
                    "CONTINUE",
                    SCREEN_WIDTH // 2,
                    SCREEN_HEIGHT // 2 - 20,
                    arcade.color.WHITE,
                    16,
                    anchor_x="center",
                    anchor_y="center"
                )

            # HOME
            self.draw_round_button(
                SCREEN_WIDTH // 2,
                SCREEN_HEIGHT // 2 - 80,
                140,
                40,
                arcade.color.RED
            )

            arcade.draw_text(
                "HOME",
                SCREEN_WIDTH // 2,
                SCREEN_HEIGHT // 2 - 80,
                arcade.color.WHITE,
                16,
                anchor_x="center",
                anchor_y="center"
            )

    def collide(self, dx=0, dy=0, shape=None):

        shape = shape or self.piece.shape

        for y, row in enumerate(shape):
            for x, cell in enumerate(row):

                if not cell:
                    continue

                nx = self.piece.x + x + dx
                ny = self.piece.y + y + dy

                if nx < 0 or nx >= COLS or ny < 0:
                    return True

                if ny < ROWS and self.grid[ny][nx]:
                    return True

        return False

    def freeze(self):

        for y, row in enumerate(self.piece.shape):
            for x, cell in enumerate(row):

                if cell:
                    self.grid[self.piece.y + y][self.piece.x + x] = self.piece.color

        self.clear_lines()

        self.piece = self.next_piece
        self.piece.x = COLS // 2 - len(self.piece.shape[0]) // 2
        self.piece.y = ROWS - len(self.piece.shape)

        self.next_piece = Piece()

        if self.collide():
            self.game_over = True

        self.save_game()

    def clear_lines(self):

        self.lines_to_clear = []

        for i, row in enumerate(self.grid):
            if all(row):
                self.lines_to_clear.append(i)

        if self.lines_to_clear:
            self.clearing = True
            self.clear_timer = 0.25

    def on_update(self, delta_time):

        if self.state != "game":
            return

        # -----------------------------
        # анимация очистки линий
        # -----------------------------
        if self.clearing:

            self.clear_timer -= delta_time

            if self.clear_timer <= 0:

                for row in sorted(self.lines_to_clear, reverse=True):
                    del self.grid[row]
                    self.grid.append([0] * COLS)

                cleared = len(self.lines_to_clear)

                if cleared > 1:
                    self.reward_multiplier = cleared
                    self.reward_timer = 20

                reward = cleared * self.reward_multiplier

                self.coins += reward
                self.exp += reward
                self.score += cleared * 100

                self.lines_to_clear = []
                self.clearing = False

            return

        # -----------------------------
        # Game Over fade
        # -----------------------------
        if self.game_over:
            if self.game_over_alpha < 200:
                self.game_over_alpha += 200 * delta_time
            return

        if self.paused:
            return

        # -----------------------------
        # таймер бонуса
        # -----------------------------
        if self.reward_timer > 0:
            self.reward_timer -= delta_time
        else:
            self.reward_multiplier = 1

        # -----------------------------
        # скорость падения
        # -----------------------------
        base_speed = max(0.1, 0.5 - self.exp * 0.005)

        if self.shop_items["slow_fall"]:
            base_speed += 0.1

        self.speed = base_speed

        self.timer += delta_time

        # -----------------------------
        # EXP за время
        # -----------------------------
        self.time_exp_timer += delta_time

        if self.time_exp_timer >= 10:
            self.exp += 1
            self.time_exp_timer = 0

        # -----------------------------
        # падение фигуры
        # -----------------------------
        if self.timer > self.speed:

            self.timer = 0

            if not self.collide(dy=-1):
                self.piece.y -= 1
            else:
                self.freeze()

    def on_mouse_press(self, x, y, button, modifiers):

        print("CLICK", x, y, self.state)

        # ---------- MENU ----------
        if self.state == "menu":

            if SCREEN_WIDTH // 2 - 75 <= x <= SCREEN_WIDTH // 2 + 75:

                if self.menu_play_y - 25 <= y <= self.menu_play_y + 25:
                    self.state = "start"
                    return

                if self.menu_shop_y - 25 <= y <= self.menu_shop_y + 25:
                    self.state = "shop"
                    return

                if self.menu_records_y - 25 <= y <= self.menu_records_y + 25:
                    self.state = "records"
                    return

        # ---------- SHOP ----------
        elif self.state == "shop":

            # GOLD BORDER
            if 115 <= x <= 335 and 375 <= y <= 425:
                if self.coins >= 10 and not self.shop_items["gold_border"]:
                    self.coins -= 10
                    self.shop_items["gold_border"] = True
                    self.save_game()
                return

            # SLOW FALL
            if 115 <= x <= 335 and 295 <= y <= 345:
                if self.coins >= 15 and not self.shop_items["slow_fall"]:
                    self.coins -= 15
                    self.shop_items["slow_fall"] = True
                    self.save_game()
                return

            # EXTRA LIFE
            if 115 <= x <= 335 and 215 <= y <= 265:
                if self.coins >= 20:
                    self.coins -= 20
                    self.shop_items["extra_life"] += 1
                    self.save_game()
                return

            # HOME
            if 165 <= x <= 285 and 140 <= y <= 180:
                self.state = "menu"
                return

        # ---------- START ----------
        elif self.state == "start":

            # START
            if (
                    SCREEN_WIDTH // 2 - 90 <= x <= SCREEN_WIDTH // 2 + 90
                    and 290 <= y <= 350
            ):
                self.restart()
                self.state = "game"
                self.has_game = True
                return

            # CONTINUE
            if self.has_game:
                if (
                        self.continue_x - self.continue_w / 2 <= x <= self.continue_x + self.continue_w / 2
                        and self.continue_y - self.continue_h / 2 <= y <= self.continue_y + self.continue_h / 2
                ):
                    self.state = "game"
                    return

            # BACK
            if (
                    SCREEN_WIDTH // 2 - 60 <= x <= SCREEN_WIDTH // 2 + 60
                    and 150 <= y <= 190
            ):
                self.state = "menu"
                return

        # ---------- GAME ----------
        elif self.state == "game":

            # PAUSE
            if (
                    self.pause_x - self.button_w / 2 <= x <= self.pause_x + self.button_w / 2
                    and self.pause_y - self.button_h / 2 <= y <= self.pause_y + self.button_h / 2
            ):
                self.paused = not self.paused
                return

            # RESTART
            if (
                    self.restart_x - self.button_w / 2 <= x <= self.restart_x + self.button_w / 2
                    and self.restart_y - self.button_h / 2 <= y <= self.restart_y + self.button_h / 2
            ):
                self.restart()
                return

            # HOME
            if (
                    self.home_x - (self.button_w * 0.7) / 2 <= x <= self.home_x + (self.button_w * 0.7) / 2
                    and self.home_y - (self.button_h * 0.7) / 2 <= y <= self.home_y + (self.button_h * 0.7) / 2
            ):
                self.save_game()
                self.state = "menu"
                self.has_game = True
                return

            # GAME OVER
            if self.game_over:

                # CONTINUE
                if (
                        SCREEN_WIDTH // 2 - 80 <= x <= SCREEN_WIDTH // 2 + 80
                        and SCREEN_HEIGHT // 2 - 40 <= y <= SCREEN_HEIGHT // 2
                ):

                    if self.shop_items["extra_life"] > 0:
                        self.shop_items["extra_life"] -= 1
                        self.game_over = False
                        self.piece = Piece()
                        self.next_piece = Piece()

                    return

                # HOME
                if (
                        SCREEN_WIDTH // 2 - 70 <= x <= SCREEN_WIDTH // 2 + 70
                        and SCREEN_HEIGHT // 2 - 100 <= y <= SCREEN_HEIGHT // 2 - 60
                ):
                    self.save_game()
                    self.state = "menu"
                    self.has_game = True
                    return

        # ---------- RECORDS ----------
        elif self.state == "records":

            if (
                    SCREEN_WIDTH // 2 - 60 <= x <= SCREEN_WIDTH // 2 + 60
                    and 80 <= y <= 120
            ):
                self.state = "menu"


def main():
    game = Tetris()

    arcade.run()


if __name__ == "__main__":
    main()