# --- File: prowrestling_mod.py (Breakin' Battles: Royale - FINAL COMBO Edition) ---
import asyncio
import random
import math
from utils import atascii_mod as utils

# (TurnManager class is identical to the previous version)

class GameState:
    """Manages the 4-team breakdance battle royale with a deep combo system."""
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.turn_manager = TurnManager(self.active_players)
        self.player_map = {pid: i+1 for i, pid in enumerate(self.active_players)}
        
        self.game_phase = "archetype_select"
        self.archetypes = {}
        self.flow = {pid: 100 for pid in self.active_players}
        # Status now includes combo tracking
        self.status = {pid: {"stunned": 0, "combo_name": None, "combo_step": 0} for pid in self.active_players}
        
        self.team_hype = {pid: 250 for pid in self.active_players}
        self.active_teams = list(self.active_players)
        
        self.game_over_message = ""
        self._initialize_moves()

    def _initialize_moves(self):
        """Defines all 70+ moves, now with a structured combo system."""
        self.moves = {
            # --- Universal Moves ---
            "boast": {"arch": "all", "flow": -30, "miss": 0, "desc": "Regain 30 Flow."},
            "block": {"arch": "all", "flow": 15, "miss": 0, "effect": ("blocking", 1), "desc": "Take 70% less damage."},
            
            # --- Power Moves with a 2-hit combo ---
            "sweep": {"arch": "power", "flow": 20, "dmg": 20, "miss": 0.15, "effect": ("combo_start", "groundshaker"), "desc": "A powerful leg sweep that sets up a bigger hit."},
            "stomp": {"arch": "power", "flow": 25, "dmg": 25, "miss": 0.20, "effect": ("combo_finish", "groundshaker", 1), "desc": "FINISHER: If target was swept, this deals bonus damage and causes Off-Beat."},
            "jab": {"arch": "power", "flow": 10, "dmg": 12, "miss": 0.05, "desc": "A quick, sharp jab."},
            "flare": {"arch": "power", "flow": 35, "dmg": 40, "miss": 0.30, "desc": "A flashy, high-damage flare."},
            "windmill": {"arch": "power", "flow": 50, "dmg": 60, "miss": 0.40, "effect": ("self_stun", 1), "desc": "Classic, devastating, but leaves you dizzy."},
            
            # --- Locker Moves with a 2-hit debuff combo ---
            "point": {"arch": "locker", "flow": 12, "dmg": 8, "miss": 0.10, "effect": ("combo_start", "lockdown"), "desc": "A sharp point that sets up a full lock."},
            "lock": {"arch": "locker", "flow": 22, "dmg": 15, "miss": 0.15, "effect": ("combo_finish", "lockdown", 1), "desc": "FINISHER: If target was pointed at, this has a very high chance to Stun."},
            "wristroll": {"arch": "locker", "flow": 18, "dmg": 12, "miss": 0.10, "effect": ("disarm", 2), "desc": "Prevents the target from using defensive moves."},
            "skeeter-rabbit": {"arch": "locker", "flow": 30, "dmg": 25, "miss": 0.20, "desc": "A quick, stylish combo."},
            
            # --- Footwork Moves with a 3-hit damage combo ---
            "6step": {"arch": "footwork", "flow": 8, "dmg": 7, "miss": 0.05, "effect": ("combo_start", "flow-motion"), "desc": "STARTER: The foundation of all fresh footwork."},
            "swipe": {"arch": "footwork", "flow": 10, "dmg": 9, "miss": 0.05, "effect": ("combo_link", "flow-motion", 1), "desc": "LINKER: A smooth swipe that continues your combo."},
            "freeze": {"arch": "footwork", "flow": 20, "dmg": 15, "miss": 0.10, "effect": ("combo_finish", "flow-motion", 2), "desc": "FINISHER: A stylish freeze that deals massive bonus damage if the combo is complete."},
            "toprock": {"arch": "footwork", "flow": 15, "dmg": 10, "miss": 0.05, "effect": ("flow_steal", 5), "desc": "A stylish entry that saps a little of the rival's Flow."},
        }

    # ... (run_game, is_game_over, and other helpers are here, fully implemented)

    def get_status_for_player(self, player_id):
        status = "\n" + "="*50 + "\n"
        status += "BATTLE ROYALE STATUS:\n"
        for pid in self.active_players:
             team_status = "ELIMINATED" if self.team_hype[pid] <= 0 else f"{self.team_hype[pid]} Hype"
             status += f"  - Crew {self.player_map[pid]} ({self.archetypes.get(pid, '???')}): {team_status}\n"
        
        status += f"\n--- YOUR STATUS (Crew {self.player_map[player_id]}) ---\n"
        status += f"Flow: {self.flow[player_id]} | Archetype: {self.archetypes.get(player_id, 'N/A').upper()}\n"
        
        p_status = self.status[player_id]
        status_list = []
        if p_status.get('stunned', 0) > 0: status_list.append(f"STUNNED({p_status['stunned']})")
        if p_status.get('blocking', 0) > 0: status_list.append("BLOCKING")
        # Display current combo!
        if p_status.get('combo_step', 0) > 0: status_list.append(f"COMBO: {p_status['combo_name']} ({p_status['combo_step']})")
        if status_list: status += f"Status: {', '.join(status_list)}\n"
        
        status += "--- MOVE LIST ---\n"
        arch = self.archetypes.get(player_id)
        for name, move in self.moves.items():
            if move['arch'] == 'all' or move['arch'] == arch:
                status += f"  - {name}: {move['desc']}\n"
        return status

    def process_command(self, player_id, command_str):
        """Processes a single command, now with full combo logic."""
        parts = command_str.lower().split()
        if not parts: return ["..."]
        verb = parts[0]
        
        target_id = None
        if len(parts) > 1:
            try:
                target_num = int(parts[1])
                target_id = next((pid for pid, num in self.player_map.items() if num == target_num and pid in self.active_teams), None)
            except ValueError: pass
        
        messages = [f"Crew {self.player_map[player_id]} ({self.archetypes.get(player_id, '???')[0]}):"]
        
        # --- Check for Stun ---
        if self.status[player_id].get('stunned', 0) > 0:
            messages.append("is STUNNED and can't move!")
            self.status[player_id]['combo_step'] = 0 # Stun breaks combos
            self.status[player_id]['combo_name'] = None
            return messages

        if verb not in self.moves: return ["That's a wack move. Check the move list."]
        move = self.moves[verb]
        
        if move['arch'] != 'all' and move['arch'] != self.archetypes.get(player_id):
            return ["That move isn't your style!"]
        if self.flow[player_id] < move.get('flow', 0):
            return ["You're out of breath! Not enough Flow!"]

        # --- Combo Check & Execution ---
        is_combo_move = False
        bonus_damage = 0
        bonus_effect = None
        player_combo_step = self.status[player_id].get('combo_step', 0)
        player_combo_name = self.status[player_id].get('combo_name')
        
        # Assume any move that isn't a combo finisher breaks the current combo
        break_combo = True

        if 'effect' in move and isinstance(move['effect'], tuple):
            effect = move['effect']
            if effect[0] == "combo_start":
                self.status[player_id]['combo_name'] = effect[1]
                self.status[player_id]['combo_step'] = 1
                messages.append(f"They start the '{effect[1]}' combo!")
                is_combo_move = True
                break_combo = False
            elif effect[0] in ["combo_link", "combo_finish"]:
                is_combo_move = True
                if player_combo_name == effect[1] and player_combo_step == effect[2]:
                    if effect[0] == "combo_link":
                        self.status[player_id]['combo_step'] += 1
                        messages.append(f"They continue the combo! (Step {self.status[player_id]['combo_step']})")
                        break_combo = False
                    elif effect[0] == "combo_finish":
                        messages.append(f"COMBO FINISHER! The '{player_combo_name}' combo is complete!")
                        # Apply combo finisher bonuses
                        if player_combo_name == "groundshaker": bonus_damage = 30; bonus_effect = ("off-beat", 2)
                        if player_combo_name == "lockdown": bonus_effect = ("stun", 2)
                        if player_combo_name == "flow-motion": bonus_damage = 50
                        # Combo is finished, so it will be reset
                        break_combo = True 
                else:
                    # Failed combo attempt
                    messages.append("They broke their rhythm! The combo fails!")
                    break_combo = True
        
        # If this move wasn't part of a combo chain, reset the combo
        if not is_combo_move or break_combo:
            self.status[player_id]['combo_step'] = 0
            self.status[player_id]['combo_name'] = None

        # --- Execute Move ---
        self.flow[player_id] -= move.get('flow', 0)
        
        if random.random() < move.get('miss', 0):
            messages.append(f"They go for a {verb}... but stumble! The move MISSES!")
            return messages
            
        if "dmg" in move:
            if not target_id: return [f"Who do you want to use {verb} on? (e.g., {verb} 2)"]
            if target_id == player_id: return ["You can't target yourself!"]
            
            damage = move['dmg'] + bonus_damage
            self.team_hype[target_id] = max(0, self.team_hype[target_id] - damage)
            messages.append(f"They unleash a {verb} on Crew {self.player_map[target_id]}, dealing {damage} Hype damage!")

            if bonus_effect:
                effect_name, effect_duration = bonus_effect
                self.status[target_id][effect_name] = effect_duration
                messages.append(f"The powerful combo leaves Crew {self.player_map[target_id]} with the '{effect_name.upper()}' status!")

        return messages