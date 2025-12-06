# --- File: doors/worldwar_mod.py (Beat Street: Turf War) ---
import asyncio
import random
import math
from utils import atascii_mod as utils

class Unit:
    """Represents a crew member with stats, progression, and abilities."""
    def __init__(self, owner_id, crew_num, unit_type, unit_id):
        self.owner_id, self.crew_num, self.unit_type, self.unit_id = owner_id, crew_num, unit_type, unit_id
        self.x, self.y = -1, -1
        self.moves_left = 1
        self.vibes = 0
        self.rank = "Rookie"
        self.health, self.max_health = self._get_base_stats()
        self.special_cooldown = 0
        self.is_invisible = False

    def _get_base_stats(self):
        stats = {'tagger': (10, 10), 'b-boy': (20, 20), 'lookout': (8, 8), 'train_car': (1, 1), 'legend': (40, 40)}
        return stats.get(self.unit_type, (1, 1))

    def set_position(self, x, y):
        self.x, self.y = x, y

    def gain_vibes(self, amount):
        if self.rank == "King" or self.rank == "Legend": return False, ""
        self.vibes += amount
        promo_msg = ""
        if self.rank == "Rookie" and self.vibes >= 10:
            self.rank = "Veteran"; self.max_health += 5; self.health = self.max_health
            promo_msg = f"{self!r} has earned enough respect to become a Veteran!"
        elif self.rank == "Veteran" and self.vibes >= 30:
            self.rank = "King" if self.unit_type == 'tagger' else "Legend"
            self.max_health += 10; self.health = self.max_health
            promo_msg = f"Word on the street is {self!r} is now a {self.rank}!"
        return True, promo_msg

    def __repr__(self):
        rank_char = f"({self.rank[0]})" if self.rank != "Rookie" else ""
        if self.owner_id == "neutral":
            if self.unit_type == "train_car": return "[TRAIN]"
            if self.unit_type == "legend": return "[TURBO]"
        return f"{self.crew_num}{self.unit_type[0].upper()}{self.unit_id[-1]}{rank_char}"

class Tile:
    def __init__(self, x, y, terrain='street'):
        self.x, self.y, self.terrain = x, y, terrain
        self.owner_id, self.crew_num, self.unit = None, None, None

    def get_display(self, player_id):
        if self.unit:
            if self.unit.is_invisible and self.unit.owner_id != player_id:
                 return f"({self.crew_num})" if self.crew_num else " . "
            return f"[{self.unit!r}]"
        if self.crew_num and self.terrain != 'hideout': return f"({self.crew_num})"
        if self.terrain == 'hideout': return f"<{self.crew_num}H>"
        if self.terrain == 'subway': return "=#="
        return " . "

class TurnManager:
    def __init__(self, player_ids, game_state, max_turns=60):
        self.player_ids, self.game_state = list(player_ids), game_state
        self.current_turn_index, self.current_player_id = 0, self.player_ids[0] if self.player_ids else None
        self.turns_left = max_turns

    def next_turn(self):
        if not self.player_ids: return
        self.game_state.reduce_cooldowns(self.current_player_id)
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]
        if self.current_turn_index == 0: self.turns_left -= 1

    def remove_player(self, player_id):
        if player_id in self.player_ids:
            if self.player_ids.index(player_id) < self.current_turn_index: self.current_turn_index -= 1
            self.player_ids.remove(player_id)
            if not self.player_ids: self.current_player_id = None
            else:
                self.current_turn_index %= len(self.player_ids)
                self.current_player_id = self.player_ids[self.current_turn_index]

class GameState:
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        self.turn_manager = TurnManager(self.active_players, self)
        self.game_over_message = ""
        self.unit_counter = 0

        self.BOARD_SIZE = 12
        self.board = [[Tile(x, y) for y in range(self.BOARD_SIZE)] for x in range(self.BOARD_SIZE)]
        self.units = {pid: [] for pid in self.active_players}
        self.rep = {pid: 100 for pid in self.active_players}
        self.hideouts = {}
        self.event_flags = {"train_spawned": False, "turbo_spawned": False, "crackdown_active": 0}
        self._setup_board()

    def _get_new_unit_id(self):
        self.unit_counter += 1; return f"u{self.unit_counter}"

    def _setup_board(self):
        corners = [(1, 1), (self.BOARD_SIZE-2, 1), (1, self.BOARD_SIZE-2), (self.BOARD_SIZE-2, self.BOARD_SIZE-2)]
        for i, player_id in enumerate(self.active_players):
            hx, hy = corners[i]
            self.hideouts[player_id] = (hx, hy)
            tile = self.board[hx][hy]; tile.terrain = 'hideout'; tile.owner_id = player_id; tile.crew_num = self.player_map[player_id]
            self.create_unit(player_id, 'tagger', hx + (1 if hx == 1 else -1), hy)
            self.create_unit(player_id, 'b-boy', hx, hy + (1 if hy == 1 else -1))
        
        for i in range(2, self.BOARD_SIZE - 2): self.board[self.BOARD_SIZE // 2][i].terrain = 'subway'

    def create_unit(self, owner_id, unit_type, x, y):
        crew_num = self.player_map.get(owner_id, 0)
        new_id = self._get_new_unit_id()
        unit = Unit(owner_id, crew_num, unit_type, new_id)
        if 0 <= x < self.BOARD_SIZE and 0 <= y < self.BOARD_SIZE and self.board[x][y].unit is None:
            unit.set_position(x, y)
            if owner_id != "neutral": self.units[owner_id].append(unit)
            self.board[x][y].unit = unit
            return unit
        return None
    
    async def broadcast(self, message, inverse=False, delay=0.5):
        active_writers = [self.players.get(pid) for pid in self.active_players if pid in self.players]
        for writer in active_writers:
            if writer and not writer.is_closing(): utils.write_line_socket(writer, message, inverse)
        if delay > 0: await asyncio.sleep(delay)

    def get_initial_status(self):
        return "A 4-way turf war ignites! Four crews, four corners of the city. Only one can be king. Let's get fresh!"

    def is_game_over(self):
        if len(self.active_players) <= 1:
            if self.active_players:
                winner = self.active_players[0]
                self.game_over_message = f"The dust settles... Crew {self.player_map[winner]} runs the city!"
            else: self.game_over_message = "Total chaos! All crews have been eliminated."
            return True
        if self.turn_manager.turns_left <= 0:
            self.game_over_message = "The sun comes up. The war ends in a bitter stalemate."
            return True
        return False

    def reduce_cooldowns(self, player_id):
        if player_id in self.units:
            for unit in self.units[player_id]:
                if unit.special_cooldown > 0: unit.special_cooldown -= 1

    async def check_for_events(self):
        if self.turn_manager.current_turn_index != 0: return
        turn = 60 - self.turn_manager.turns_left
        if self.event_flags["crackdown_active"] > 0: await self.handle_police_crackdown()
        if turn == 10 and not self.event_flags["train_spawned"]: await self.play_movie_midnight_train()
        if turn == 20 and not self.event_flags["turbo_spawned"]: await self.play_movie_turbo_challenge()
        if turn == 30 and self.event_flags["crackdown_active"] == 0: await self.play_movie_police_crackdown()

    async def play_movie_midnight_train(self):
        self.event_flags["train_spawned"] = True
        await self.broadcast(" ", delay=1); await self.broadcast("[EVENT] A distant horn echoes...", inverse=True, delay=1.5)
        await self.broadcast("The ALL-CITY EXPRESS rolls into view. First crew to tag it gets major props!", delay=2)
        x, y = self.BOARD_SIZE // 2, self.BOARD_SIZE // 2
        if self.board[x][y].unit is not None: self.board[x][y].unit = None
        self.create_unit("neutral", 'train_car', x, y)

    async def play_movie_turbo_challenge(self):
        self.event_flags["turbo_spawned"] = True
        await self.broadcast(" ", delay=1); await self.broadcast("[EVENT] A crowd gathers in the city center...", inverse=True, delay=1.5)
        await self.broadcast("It's TURBO, the unbeatable B-Boy legend! Defeat him to earn his loyalty.", delay=2)
        x, y = self.BOARD_SIZE // 2 - 1, self.BOARD_SIZE // 2 - 1
        if self.board[x][y].unit is not None: self.board[x][y].unit = None
        self.create_unit("neutral", 'legend', x, y)

    async def play_movie_police_crackdown(self):
        self.event_flags["crackdown_active"] = 5
        await self.broadcast(" ", delay=1); await self.broadcast("[EVENT] Wailing sirens! It's a city-wide police crackdown!", inverse=True, delay=1.5)
        await self.broadcast("For 5 turns, any crew on STREETS are at risk!", inverse=True, delay=1)

    async def handle_police_crackdown(self):
        self.event_flags["crackdown_active"] -= 1
        await self.broadcast(f"[CRACKDOWN] The heat is on! {self.event_flags['crackdown_active']} turns left to stay clear!", inverse=True, delay=1)
        for unit in [u for pid in self.active_players for u in self.units[pid] if self.board[u.x][u.y].terrain == 'street' and random.random() < 0.5]:
            await self.broadcast(f"[CRACKDOWN] {unit!r} gets chased off the streets by the cops!")
            self.board[unit.x][unit.y].unit = None
            if unit in self.units[unit.owner_id]: self.units[unit.owner_id].remove(unit)
        if self.event_flags["crackdown_active"] <= 0: await self.broadcast("The sirens fade. The crackdown is over.", inverse=True)
    
    def get_status_for_player(self, player_id):
        self.rep[player_id] += sum(1 for col in self.board for tile in col if tile.owner_id == player_id) * 2
        status = "\n" + "="*50 + "\n" + self.get_map_display(player_id) + "\n" + "-"*50 + "\n"
        status += f"Your Rep: {int(self.rep[player_id])} | Crew: {self.player_map[player_id]} | Turns Left: {int(self.turn_manager.turns_left)}\n"
        status += "Rival Crews: " + ", ".join([f"C{self.player_map[pid]}: {len(self.units[pid])}u" for pid in self.active_players if pid != player_id]) + "\n"
        status += "Your Crew:\n"
        for unit in self.units[player_id]: status += f"  - {unit!r} ({unit.rank} {unit.unit_type}) at {chr(65+unit.x)}{unit.y+1} | HP: {unit.health} | Moves: {unit.moves_left}\n"
        status += "COMMANDS: move <unit> <pos>, battle <attacker> <defender>, recruit <type>, fade <tagger>, pass\n"; status += "="*50
        return status
    
    def get_map_display(self, player_id):
        header = "   " + "".join([f" {chr(65+i)} " for i in range(self.BOARD_SIZE)])
        map_str = [header]
        for y in range(self.BOARD_SIZE):
            row_str = f" {y+1:<2}"; 
            for x in range(self.BOARD_SIZE): row_str += self.board[x][y].get_display(player_id)
            map_str.append(row_str)
        return "\n".join(map_str)

    async def eliminate_player(self, player_id, reason="eliminated"):
        if player_id in self.active_players:
            crew_num = self.player_map[player_id]
            self.turn_manager.remove_player(player_id)
            self.active_players.remove(player_id)
            for unit in self.units.pop(player_id, []):
                if self.board[unit.x][unit.y].unit == unit: self.board[unit.x][unit.y].unit = None
            await self.broadcast(f"\n[SYSTEM] Crew {crew_num} has been {reason} from the game!\n", inverse=True)

    async def check_for_eliminations(self):
        for player_id in list(self.active_players):
            if not self.units.get(player_id, []):
                hx, hy = self.hideouts[player_id]
                if self.board[hx][hy].owner_id != player_id: await self.eliminate_player(player_id, "wiped out and lost their hideout")

    def process_command(self, player_id, command_str):
        parts = command_str.lower().split(); verb, args = parts[0] if parts else ('',[]), parts[1:]
        # Reveal any invisible units at the start of the turn's action
        for u in self.units[player_id]: u.is_invisible = False
        
        if verb == 'pass': return [f"Crew {self.player_map[player_id]} holds their ground."]
        
        if verb == 'recruit':
            if not args: return ["Recruit what? (tagger, b-boy, lookout)"]
            unit_type = args[0]; costs = {'tagger': 50, 'b-boy': 100, 'lookout': 75}
            if unit_type not in costs or self.rep[player_id] < costs[unit_type]: return ["Unknown unit or not enough Rep."]
            hx, hy = self.hideouts[player_id]
            spawn_pos = next(((hx+dx, hy+dy) for dx, dy in [(0,1),(1,0),(-1,0),(0,-1)] if 0<=hx+dx<self.BOARD_SIZE and 0<=hy+dy<self.BOARD_SIZE and self.board[hx+dx][hy+dy].unit is None), None)
            if not spawn_pos: return ["Your hideout is blocked!"]
            self.rep[player_id] -= costs[unit_type]
            new_unit = self.create_unit(player_id, unit_type, spawn_pos[0], spawn_pos[1])
            return [f"A new {unit_type}, {new_unit!r}, joins your crew!"]
        
        unit = self.find_unit_by_repr(args[0]) if args else None
        if not unit or unit.owner_id != player_id: return ["Invalid unit specified."]
        if unit.moves_left <= 0: return [f"{unit!r} has already acted."]

        if verb == 'move':
            pos = self.parse_pos(args[1]) if len(args) > 1 else None
            if not pos or (abs(unit.x-pos[0])+abs(unit.y-pos[1]))!=1 or self.board[pos[0]][pos[1]].unit is not None: return ["Invalid or occupied position."]
            self.board[unit.x][unit.y].unit = None
            unit.set_position(pos[0], pos[1]); self.board[pos[0]][pos[1]].unit = unit; unit.moves_left -= 1
            msgs = [f"{unit!r} moves to {args[1].upper()}."]
            if unit.unit_type == 'tagger' and self.board[pos[0]][pos[1]].owner_id != player_id:
                vibes, promo = unit.gain_vibes(5 if self.board[pos[0]][pos[1]].owner_id else 2); msgs.extend([promo] if vibes else [])
                self.board[pos[0]][pos[1]].owner_id = player_id; self.board[pos[0]][pos[1]].crew_num = self.player_map[player_id]
                msgs.append(f"{unit!r} throws up a tag, claiming the district!")
            return msgs
        
        if verb == 'battle':
            defender = self.find_unit_by_repr(args[1]) if len(args) > 1 else None
            if not defender or defender.owner_id == player_id or unit.unit_type not in ['b-boy', 'legend'] or (abs(unit.x-defender.x)+abs(unit.y-defender.y))!=1: return ["Invalid battle command."]
            unit.moves_left -= 1
            msgs = [f"{unit!r} challenges {defender!r} to a battle!"]
            atk_p = {'b-boy': 12, 'legend': 18}[unit.unit_type] + (5 if unit.rank != "Rookie" else 0)
            def_p = {'tagger': 5, 'b-boy': 8, 'lookout': 3, 'legend': 15, 'train_car':0}[defender.unit_type] + (3 if defender.rank != "Rookie" else 0)
            damage = max(0, (atk_p + random.randint(1,6)) - (def_p + random.randint(1,6)))
            defender.health -= damage
            msgs.append(f"The clash is epic! {defender!r} takes {damage} damage.")
            if defender.health <= 0:
                msgs.append(f"{defender!r} is wiped out!")
                if defender.owner_id == "neutral":
                    if defender.unit_type == "train_car": msgs.append(f"Crew {self.player_map[player_id]} tags the All-City Express and earns 500 Rep!"); self.rep[player_id]+=500
                    if defender.unit_type == "legend": 
                        msgs.append(f"{unit!r} defeated the legend! TURBO is impressed and joins your crew!")
                        self.create_unit(player_id, 'legend', defender.x, defender.y)
                else: 
                    vibes, promo = unit.gain_vibes(10); msgs.extend([promo] if vibes else [])
                    self.units[defender.owner_id].remove(defender)
                self.board[defender.x][defender.y].unit = None
            return msgs
        
        if verb == 'fade' and unit.unit_type == 'tagger' and unit.special_cooldown == 0:
            unit.moves_left = 0; unit.special_cooldown = 3; unit.is_invisible = True
            return [f"{unit!r} melts into the shadows, becoming invisible!"]

        return ["Invalid command for that unit."]

    def find_unit_by_repr(self, r):
        for p_id in list(self.units.keys()):
            for unit in self.units.get(p_id, []):
                if repr(unit).lower() == r.lower(): return unit
        for tile in [t for row in self.board for t in row if t.unit and t.unit.owner_id == "neutral"]:
            if repr(tile.unit).lower() == r.lower(): return tile.unit
        return None

    def parse_pos(self, p):
        if len(p) < 2: return None
        try: x, y = ord(p[0].lower()) - ord('a'), int(p[1:]) - 1
        except (ValueError, TypeError): return None
        if 0 <= x < self.BOARD_SIZE and 0 <= y < self.BOARD_SIZE: return x, y
        return None
        
    async def run_game(self):
        await self.broadcast(self.get_initial_status())
        while not self.is_game_over():
            await self.check_for_events()
            if self.is_game_over(): break
            player_id = self.turn_manager.current_player_id
            if player_id not in self.active_players: self.turn_manager.next_turn(); continue
            for unit in self.units[player_id]: unit.moves_left = 1
            writer, reader = self.players[player_id], self.player_readers[player_id]
            if writer.is_closing(): await self.eliminate_player(player_id, "disconnected"); continue
            utils.write_line_socket(writer, self.get_status_for_player(player_id))
            command_str = await utils.get_input_socket(reader, writer, f"Orders for Crew {self.player_map[player_id]} > ")
            result_messages = self.process_command(player_id, command_str)
            for msg in result_messages: await self.broadcast(msg)
            await self.check_for_eliminations()
            self.turn_manager.next_turn()