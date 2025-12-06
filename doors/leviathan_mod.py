# --- File: doors/prowrestling_mod.py (Breakin' Battles: Royale - MERGED Combo & Alliance Edition) ---
import asyncio
import random
from utils import atascii_mod as utils

class TurnManager:
    """Manages the turn order for active players."""
    def __init__(self, player_ids):
        self.player_ids = list(player_ids)
        self.current_turn_index = 0
        self.current_player_id = self.player_ids[0] if self.player_ids else None

    def next_turn(self):
        if not self.player_ids: return
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]
        
    def remove_player(self, player_id):
        if player_id in self.player_ids:
            if self.player_ids.index(player_id) < self.current_turn_index:
                self.current_turn_index -= 1
            self.player_ids.remove(player_id)
            if not self.player_ids:
                self.current_player_id = None
            else:
                self.current_turn_index %= len(self.player_ids)
                self.current_player_id = self.player_ids[self.current_turn_index]

class GameState:
    """Manages the 4-team breakdance battle with combos and alliances."""
    def __init__(self, players, player_readers):
        self.players = players
        self.player_readers = player_readers
        self.active_players = list(players.keys())
        self.turn_manager = TurnManager(self.active_players)
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        
        self.game_phase = "archetype_select"
        self.archetypes = {}
        self.flow = {pid: 100 for pid in self.active_players}
        self.status = {pid: {"stunned": 0, "combo_name": None, "combo_step": 0, "blocking": 0, "off-beat": 0} for pid in self.active_players}
        self.team_hype = {pid: 250 for pid in self.active_players}
        self.active_teams = list(self.active_players)
        
        # --- MERGED: Alliance Feature ---
        self.alliances = {pid: set() for pid in self.active_players}
        self.alliance_requests = {pid: set() for pid in self.active_players}
        
        self.game_over_message = ""
        self._initialize_moves()

    def _initialize_moves(self):
        """Defines all moves with the structured combo system."""
        self.moves = {
            "boast": {"arch": "all", "flow": -30, "desc": "Regain 30 Flow."},
            "block": {"arch": "all", "flow": 15, "effect": ("blocking", 1), "desc": "Take 70% less damage."},
            "sweep": {"arch": "power", "flow": 20, "dmg": 20, "miss": 0.15, "effect": ("combo_start", "groundshaker"), "desc": "STARTER: A powerful leg sweep."},
            "stomp": {"arch": "power", "flow": 25, "dmg": 25, "miss": 0.20, "effect": ("combo_finish", "groundshaker", 1), "desc": "FINISHER: Bonus damage and causes Off-Beat."},
            "windmill": {"arch": "power", "flow": 50, "dmg": 60, "miss": 0.40, "effect": ("self_stun", 1), "desc": "Devastating, but leaves you dizzy."},
            "point": {"arch": "locker", "flow": 12, "dmg": 8, "miss": 0.10, "effect": ("combo_start", "lockdown"), "desc": "STARTER: A sharp point to set up a lock."},
            "lock": {"arch": "locker", "flow": 22, "dmg": 15, "miss": 0.15, "effect": ("combo_finish", "lockdown", 1), "desc": "FINISHER: High chance to Stun."},
            "wristroll": {"arch": "locker", "flow": 18, "dmg": 12, "miss": 0.10, "desc": "A stylish, reliable hit."},
            "6step": {"arch": "footwork", "flow": 8, "dmg": 7, "miss": 0.05, "effect": ("combo_start", "flow-motion"), "desc": "STARTER: The foundation of all fresh footwork."},
            "swipe": {"arch": "footwork", "flow": 10, "dmg": 9, "miss": 0.05, "effect": ("combo_link", "flow-motion", 1), "desc": "LINKER: Continues your combo."},
            "freeze": {"arch": "footwork", "flow": 20, "dmg": 15, "miss": 0.10, "effect": ("combo_finish", "flow-motion", 2), "desc": "FINISHER: Massive bonus damage if combo is complete."},
        }

    async def broadcast(self, message, inverse=False, delay=0.5):
        for pid in self.active_teams:
            writer = self.players.get(pid)
            if writer and not writer.is_closing():
                utils.write_line_socket(writer, message, inverse)
        if delay > 0: await asyncio.sleep(delay)

    def is_game_over(self):
        """Checks for single winner or an alliance victory."""
        if len(self.active_teams) <= 1:
            winner = self.active_teams[0] if self.active_teams else None
            if winner: self.game_over_message = f"Crew {self.player_map[winner]} is the undisputed champion!"
            else: self.game_over_message = "All crews have been eliminated!"
            return True
        
        # --- MERGED: Alliance Feature ---
        first_survivor = self.active_teams[0]
        allies_of_first = self.alliances[first_survivor]
        is_alliance_victory = all(team_id == first_survivor or team_id in allies_of_first for team_id in self.active_teams)
        
        if is_alliance_victory:
            winner_names = ", ".join([f"Crew {self.player_map[pid]}" for pid in self.active_teams])
            self.game_over_message = f"The battle ends! The {winner_names} alliance reigns supreme!"
            return True
        return False
        
    def get_status_for_player(self, player_id):
        # Combined status display
        status_str = "\n" + "="*50 + "\nBATTLE ROYALE STATUS:\n"
        for pid in self.active_players:
             team_status = "ELIMINATED" if pid not in self.active_teams else f"{self.team_hype[pid]} Hype"
             status_str += f"  - Crew {self.player_map[pid]} ({self.archetypes.get(pid, '???').capitalize()}): {team_status}\n"
        
        status_str += f"\n--- YOUR STATUS (Crew {self.player_map[player_id]}) ---\n"
        status_str += f"Flow: {self.flow[player_id]} | Archetype: {self.archetypes.get(player_id, 'N/A').upper()}\n"
        
        # --- MERGED: Alliance Feature ---
        ally_nums = [str(self.player_map[ally_id]) for ally_id in self.alliances[player_id]]
        if ally_nums: status_str += f"Allies: Crew {', '.join(ally_nums)}\n"

        p_status = self.status[player_id]
        status_list = [s.upper() for s, v in p_status.items() if isinstance(v, int) and v > 0]
        if p_status.get('combo_step', 0) > 0: status_list.append(f"COMBO: {p_status['combo_name']} ({p_status['combo_step']})")
        if status_list: status_str += f"Status: {', '.join(status_list)}\n"
        
        status_str += "--- MOVE LIST ---\n"
        arch = self.archetypes.get(player_id)
        for name, move in self.moves.items():
            if move['arch'] == 'all' or move['arch'] == arch:
                status_str += f"  - {name}: (Cost:{move.get('flow', 0)}) {move['desc']}\n"
        
        status_str += "--- SOCIAL ---\n  - ally <crew_num>: Propose/Accept an alliance.\n  - betray <crew_num>: Break an alliance."
        return status_str

    def process_command(self, player_id, command_str):
        parts = command_str.lower().split()
        if not parts: return ["..."]
        verb = parts[0]
        
        target_pid = next((pid for pid, num in self.player_map.items() if len(parts) > 1 and str(num) == parts[1] and pid in self.active_teams), None)

        messages = [f"Crew {self.player_map[player_id]} ({self.archetypes.get(player_id, '???')[0]}):"]
        
        # --- MERGED: Alliance Feature ---
        if verb == 'ally':
            if not target_pid: return ["Who do you want to ally with?"]
            if target_pid == player_id: return ["You can't ally with yourself."]
            if target_pid in self.alliances[player_id]: return ["You are already allied."]
            
            if player_id in self.alliance_requests[target_pid]:
                self.alliances[player_id].add(target_pid); self.alliances[target_pid].add(player_id)
                self.alliance_requests[target_pid].remove(player_id)
                return [f"The alliance between Crew {self.player_map[player_id]} and Crew {self.player_map[target_pid]} is FORMED!"]
            else:
                self.alliance_requests[player_id].add(target_pid)
                return [f"sends an alliance request to Crew {self.player_map[target_pid]}. They must use 'ally {self.player_map[player_id]}' to accept."]

        if verb == 'betray':
            if not target_pid: return ["Who do you want to betray?"]
            if target_pid not in self.alliances[player_id]: return ["You can't betray someone you're not allied with."]
            self.alliances[player_id].remove(target_pid); self.alliances[target_pid].remove(player_id)
            return [f"In a shocking turn, Crew {self.player_map[player_id]} has BETRAYED Crew {self.player_map[target_pid]}!"]

        if self.status[player_id].get('stunned', 0) > 0:
            messages.append("is STUNNED and can't move!"); self.status[player_id]['combo_step'] = 0; self.status[player_id]['combo_name'] = None
            return messages

        if verb not in self.moves or (self.moves[verb]['arch'] != 'all' and self.moves[verb]['arch'] != self.archetypes.get(player_id)):
            return ["That's not your style! Check the move list."]
        
        move = self.moves[verb]
        if self.flow[player_id] < move.get('flow', 0): return ["Not enough Flow!"]

        # Combo Logic from Atari Age version
        bonus_damage, bonus_effect, break_combo = 0, None, True
        p_combo_name, p_combo_step = self.status[player_id]['combo_name'], self.status[player_id]['combo_step']
        if 'effect' in move and isinstance(move['effect'], tuple):
            effect, combo_name, *combo_req = move['effect']
            if effect == "combo_start":
                self.status[player_id]['combo_name'] = combo_name; self.status[player_id]['combo_step'] = 1
                messages.append(f"starts the '{combo_name}' combo!"); break_combo = False
            elif effect in ["combo_link", "combo_finish"] and p_combo_name == combo_name and p_combo_step == combo_req[0]:
                if effect == "combo_link":
                    self.status[player_id]['combo_step'] += 1; messages.append(f"continues the combo!"); break_combo = False
                else: # combo_finish
                    messages.append(f"COMBO FINISHER! The '{p_combo_name}' is complete!")
                    if p_combo_name == "groundshaker": bonus_damage = 30; bonus_effect = ("off-beat", 2)
                    if p_combo_name == "lockdown": bonus_effect = ("stunned", 2)
                    if p_combo_name == "flow-motion": bonus_damage = 50
        
        if break_combo: self.status[player_id]['combo_step'] = 0; self.status[player_id]['combo_name'] = None
        
        # Execute Move
        self.flow[player_id] -= move.get('flow', 0)
        
        if "dmg" in move:
            if not target_pid: return [f"Who do you want to use {verb} on? (e.g., {verb} 2)"]
            if target_pid == player_id: return ["Can't target yourself!"]
            # --- MERGED: Alliance Feature ---
            if target_pid in self.alliances[player_id]: return ["You cannot attack an ally!"]
            
            damage = move['dmg'] + bonus_damage
            if self.status[target_pid]['blocking'] > 0: damage = int(damage * 0.3)
            self.team_hype[target_pid] = max(0, self.team_hype[target_pid] - damage)
            messages.append(f"unleashes a {verb} on Crew {self.player_map[target_pid]}, dealing {damage} Hype damage!")

            if bonus_effect:
                self.status[target_pid][bonus_effect[0]] = bonus_effect[1]
                messages.append(f"The combo leaves Crew {self.player_map[target_pid]} {bonus_effect[0].upper()}!")
        else:
            if verb == "boast": self.flow[player_id] = min(100, self.flow[player_id] + 30)
            if 'effect' in move: self.status[player_id][move['effect'][0]] = move['effect'][1]
            messages.append(f"uses {verb}!")

        return messages
        
    async def select_archetype(self, player_id):
        # ... (This function can be copied from the previous version)
        writer, reader = self.players[player_id], self.player_readers[player_id]
        prompt = "Choose your crew's style: (P)ower, (L)ocker, or (F)ootwork > "
        utils.write_line_socket(writer, prompt)
        while player_id not in self.archetypes:
            choice = await utils.get_input_socket(reader, writer, "")
            choice = choice.lower()
            if choice.startswith('p'): self.archetypes[player_id] = 'power'
            elif choice.startswith('l'): self.archetypes[player_id] = 'locker'
            elif choice.startswith('f'): self.archetypes[player_id] = 'footwork'
            else: utils.write_line_socket(writer, "Invalid choice. P, L, or F?")
        utils.write_line_socket(writer, f"Your crew will battle with the '{self.archetypes[player_id].upper()}' style!", inverse=True)
        
    async def run_game(self):
        await self.broadcast("The DJ drops the needle... Let the battle begin!", inverse=True)
        selection_tasks = {pid: asyncio.create_task(self.select_archetype(pid)) for pid in self.active_players}
        await asyncio.wait(selection_tasks.values())
        
        await self.broadcast("All crews have chosen their style. It's time to battle!", delay=2)
        self.game_phase = "battle"
        
        while not self.is_game_over():
            player_id = self.turn_manager.current_player_id
            writer, reader = self.players[player_id], self.player_readers[player_id]

            if writer.is_closing() or player_id not in self.active_teams:
                # Handle disconnects
                if player_id in self.active_teams:
                    self.active_teams.remove(player_id)
                    await self.broadcast(f"Crew {self.player_map[player_id]} has left the battle!", inverse=True)
                    # Break alliances with the disconnected player
                    for ally_set in self.alliances.values(): ally_set.discard(player_id)
                self.turn_manager.remove_player(player_id)
                self.turn_manager.next_turn()
                continue
            
            # Tick down status effects
            for s in ["stunned", "blocking", "off-beat"]: self.status[player_id][s] = max(0, self.status[player_id][s] - 1)

            utils.write_line_socket(writer, self.get_status_for_player(player_id))
            command_str = await utils.get_input_socket(reader, writer, f"Action for Crew {self.player_map[player_id]} > ")
            result_messages = self.process_command(player_id, command_str)
            await self.broadcast(" ".join(result_messages))

            # Check for eliminations
            eliminated_teams = [pid for pid, hype in self.team_hype.items() if hype <= 0 and pid in self.active_teams]
            for team_id in eliminated_teams:
                self.active_teams.remove(team_id)
                self.turn_manager.remove_player(team_id)
                await self.broadcast(f"Crew {self.player_map[team_id]} has been eliminated from the battle!", inverse=True)
                for ally_set in self.alliances.values(): ally_set.discard(team_id)

            self.turn_manager.next_turn()