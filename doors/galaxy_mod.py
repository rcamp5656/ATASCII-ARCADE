# --- File: doors/galaxy_mod.py (ATASCII Galaxy: Starship Crews) ---
import asyncio
import random
from utils import atascii_mod as utils

class TurnManager:
    """Manages the turn order for the 4 crew members."""
    def __init__(self, player_ids):
        self.player_ids = list(player_ids)
        self.current_turn_index = 0
        self.current_player_id = self.player_ids[0] if self.player_ids else None

    def next_turn(self):
        if not self.player_ids: return
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]

class GameState:
    """Manages the entire co-op starship adventure."""
    def __init__(self, players, player_readers):
        self.players = players
        self.player_readers = player_readers
        self.active_players = list(players.keys())
        self.turn_manager = TurnManager(self.active_players)
        
        roles = ["Captain", "Engineer", "Tactical", "Science"]
        random.shuffle(roles)
        self.player_roles = {pid: roles.pop() for pid in self.active_players}
        self.roles_to_pids = {v.lower(): k for k, v in self.player_roles.items()}
        
        self.ship = {
            "hull": 100, "shields": 100, "power_total": 12,
            "subsystems": {"engines": 100, "weapons": 100, "sensors": 100},
            "power_alloc": {"engines": 4, "shields": 4, "weapons": 4},
            "torpedoes": {"loaded": False, "count": 3}
        }
        
        self.mission_log = ["Mission Start: Explore the unknown nebula."]
        self.event = None
        self.game_over_message = ""

    async def broadcast(self, message, inverse=False, delay=1.0):
        for pid in self.active_players:
            writer = self.players.get(pid)
            if writer and not writer.is_closing():
                utils.write_line_socket(writer, message, inverse)
        if delay > 0: await asyncio.sleep(delay)
    
    def get_initial_status(self):
        initial_msg = "All stations report green. The A.S.V. Odyssey is ready."
        for pid, role in self.player_roles.items():
            utils.write_line_socket(self.players[pid], f"You are the {role} Officer. Good luck.", inverse=True)
        return initial_msg

    def is_game_over(self):
        if self.ship["hull"] <= 0:
            self.game_over_message = "Hull integrity failure! The Odyssey is lost with all hands..."
            return True
        if "MISSION COMPLETE" in self.mission_log[-1]:
            self.game_over_message = "You have successfully completed your mission and returned to starbase. Congratulations!"
            return True
        return False

    def get_status_for_player(self, player_id):
        role = self.player_roles[player_id]
        s = self.ship
        status = f"\n--- {role.upper()} STATION --- HULL: {s['hull']}% | SHIELDS: {s['shields']}% | POWER: {s['power_total']}\n"
        
        if role == "Captain":
            status += "LOG: " + self.mission_log[-1] + "\n"
            status += "COMMANDS: status, log, hail, order <role> <cmd>"
            if self.event and self.event['type'] == 'choice':
                status += f"\nDECISION REQUIRED: {self.event['prompt']}"
                for i, option in enumerate(self.event['options']):
                    status += f"\n  - choice {i+1}: {option['desc']}"
        elif role == "Engineer":
            pa = s['power_alloc']
            ss = s['subsystems']
            status += f"GRID: ENG({pa['engines']}) SHD({pa['shields']}) WPN({pa['weapons']}) | SYSTEMS: ENG({ss['engines']}) WPN({ss['weapons']}) SNS({ss['sensors']})\n"
            status += "COMMANDS: divert <amt> from <sys> to <sys>, repair <system>"
        elif role == "Tactical":
            torpedo_status = 'LOADED' if s['torpedoes']['loaded'] else f"{s['torpedoes']['count']} available"
            status += f"WEAPONS: {s['subsystems']['weapons']}% | TORPEDOES: {torpedo_status} | SHIELDS AT {s['power_alloc']['shields'] * 10}%\n"
            status += "COMMANDS: fire phasers, load torpedo, fire torpedo, charge shields"
        elif role == "Science":
            status += f"SENSORS: {s['subsystems']['sensors']}% | EVENT: {self.event.get('type', 'None')}\n"
            if self.event and 'scan_data' in self.event:
                status += f"SCAN DATA: {self.event['scan_data']}\n"
            status += "COMMANDS: scan, jam"
        return status
    
    def process_command(self, player_id, command_str):
        role = self.player_roles[player_id]
        parts = command_str.lower().split()
        if not parts: return ["No command given."]
        verb, args = parts[0], parts[1:]
        s = self.ship
        
        # Captain Commands
        if role == "Captain":
            if verb == "status": return [f"Captain requests a status report."]
            if verb == "log": return [f"LOG: {'; '.join(self.mission_log)}"]
            if verb == "order" and len(args) >= 2: return [f"Captain to {args[0].capitalize()}: '{' '.join(args[1:])}'"]
            if verb == "choice" and args and self.event and self.event['type'] == 'choice':
                try: choice_idx = int(args[0]) - 1
                except ValueError: return ["Invalid choice index."]
                if 0 <= choice_idx < len(self.event['options']):
                    choice = self.event['options'][choice_idx]
                    self.event['resolved'] = True
                    self.event['choice_made'] = choice['result_event']
                    return [f"Captain's Choice: '{choice['desc']}'. Executing..."]
                return ["Invalid choice index."]
            return ["Invalid Captain command."]
        
        # Engineer Commands
        elif role == "Engineer":
            if verb == "repair" and args and args[0] in s['subsystems']:
                system = args[0]
                if s['subsystems'][system] < 100:
                    s['subsystems'][system] = min(100, s['subsystems'][system] + random.randint(15, 25))
                    return [f"Engineering teams patch up the {system}. It's now at {s['subsystems'][system]}% efficiency."]
                return [f"{system.capitalize()} is not damaged."]
            if verb == "divert" and len(args) == 5 and args[1] == "from" and args[3] == "to":
                try: amount, sys_from, sys_to = int(args[0]), args[2], args[4]
                except (ValueError, IndexError): return ["Invalid command syntax."]
                if sys_from in s['power_alloc'] and sys_to in s['power_alloc'] and s['power_alloc'][sys_from] >= amount:
                    s['power_alloc'][sys_from] -= amount; s['power_alloc'][sys_to] += amount
                    return [f"Power diverted. Grid is now: ENG({s['power_alloc']['engines']}) SHD({s['power_alloc']['shields']}) WPN({s['power_alloc']['weapons']})"]
                return ["Invalid systems or not enough power to divert."]
            return ["Invalid Engineer command."]
            
        # Tactical Commands
        elif role == "Tactical":
            if not self.event or self.event['type'] != 'combat': return ["Tactical systems are idle. No hostiles detected."]
            if verb == "fire" and args and args[0] == "phasers":
                if s['subsystems']['weapons'] < 50: return ["Weapons are too damaged to fire phasers!"]
                if s['power_alloc']['weapons'] > 0:
                    damage = s['power_alloc']['weapons'] * random.randint(3, 5) * (s['subsystems']['weapons']/100)
                    self.event['enemy_shields'] -= int(damage)
                    if self.event['enemy_shields'] < 0:
                        self.event['enemy_hull'] += self.event['enemy_shields']; self.event['enemy_shields'] = 0
                    return [f"Phasers fire, striking the enemy! Their shields drop to {self.event['enemy_shields']}%."]
                return ["Weapons are offline! No power!"]
            if verb == "load" and args and args[0] == "torpedo":
                if s['torpedoes']['loaded']: return ["A torpedo is already in the tube!"]
                if s['torpedoes']['count'] <= 0: return ["We are out of torpedoes!"]
                s['torpedoes']['loaded'] = True; return ["Loading a quantum torpedo into the launch tube."]
            if verb == "fire" and args and args[0] == "torpedo":
                if not s['torpedoes']['loaded']: return ["No torpedo is loaded!"]
                s['torpedoes']['loaded'] = False; s['torpedoes']['count'] -= 1; damage = 50 + random.randint(0, 25)
                self.event['enemy_hull'] -= damage
                return [f"Torpedo away! Direct hit on their hull! Hull integrity is now {self.event['enemy_hull']}%."]
            return ["Invalid Tactical command."]
            
        # Science Commands
        elif role == "Science":
            if verb == "scan":
                if self.event and self.event['type'] == 'combat':
                    self.event['scan_data'] = f"K'tarr Raider. Hull seems vulnerable to torpedoes. Weapons targeting our engines."
                    return [f"Scan complete: Enemy ship is a K'tarr Raider. Hull is vulnerable to torpedoes. They are targeting our engines."]
                return ["Long-range scan reveals nothing unusual in this sector."]
            return ["Invalid Science command."]
            
        return ["Command not recognized for your role."]
        
    async def play_cinematic(self, lines):
        for line, delay, inverse in lines:
            await self.broadcast(line, inverse=inverse, delay=delay)

    async def run_game(self):
        """The main, self-contained game loop for the starship mission."""
        await self.broadcast(self.get_initial_status(), delay=2)
        
        # Opening cinematic
        self.mission_log.append("Distress call detected.")
        self.event = {
            "type": "choice", "resolved": False, "choice_made": None,
            "prompt": "We're picking up a distress call from a freighter inside the nebula. It could be a trap.",
            "options": [{"desc": "Investigate the call. We must help.", "result_event": "trap"}, {"desc": "Ignore the call. The mission comes first.", "result_event": "mission_complete"}]
        }
        
        # The Captain must make the first decision
        captain_pid = self.roles_to_pids.get('captain')
        if not captain_pid:
            self.game_over_message = "Critical error: No captain assigned."
            self.ship['hull'] = 0
            return

        writer, reader = self.players[captain_pid], self.player_readers[captain_pid]
        while not self.event.get('resolved') and not self.is_game_over():
            if writer.is_closing(): self.ship['hull'] = 0; self.game_over_message = "The Captain has abandoned the bridge!"; break
            utils.write_line_socket(writer, self.get_status_for_player(captain_pid))
            command_str = await utils.get_input_socket(reader, writer, f"Orders, Captain > ")
            result_messages = self.process_command(captain_pid, command_str)
            for msg in result_messages: await self.broadcast(msg, delay=1)

        # Main game loop starts after the choice is made
        if self.event.get('choice_made') == "trap":
            self.event = {"type": "combat", "enemy_shields": 50, "enemy_hull": 100, "scan_data": "Unknown"}
            self.mission_log.append("The distress call was a pirate trap!")
            await self.play_cinematic([("[SOUND: Klaxons wail!]", 0.5, True), ("R E D   A L E R T", 1, True)])

            while self.event and self.event['type'] == 'combat' and not self.is_game_over():
                player_id = self.turn_manager.current_player_id
                writer, reader = self.players.get(player_id), self.player_readers.get(player_id)
                if not writer or writer.is_closing():
                    if player_id in self.active_players: self.active_players.remove(player_id)
                    await self.broadcast(f"Comms lost with the {self.player_roles[player_id]}! Post unmanned!", inverse=True)
                    self.turn_manager.next_turn(); continue

                utils.write_line_socket(writer, self.get_status_for_player(player_id))
                command_str = await utils.get_input_socket(reader, writer, f"Orders, {self.player_roles[player_id]} > ")
                result_messages = self.process_command(player_id, command_str)
                for msg in result_messages: await self.broadcast(msg, delay=1)
                
                if self.event.get('enemy_hull', 0) <= 0:
                    await self.play_cinematic([("The enemy vessel explodes in a silent flash of light!", 2, True)])
                    self.event = None; self.mission_log.append("Hostile neutralized.")
                    break
                
                # After the last player's turn, the enemy attacks
                if self.turn_manager.current_turn_index == len(self.turn_manager.player_ids) - 1:
                    await asyncio.sleep(1); enemy_damage = random.randint(10, 20); s = self.ship
                    s['shields'] -= enemy_damage
                    if s['shields'] < 0: s['hull'] += s['shields']; s['shields'] = 0
                    await self.broadcast(f"The enemy fires! Shields are down to {s['shields']}%!", inverse=True)
                    if random.random() < 0.3 and s['shields'] == 0:
                        damaged_sys = random.choice(list(s['subsystems'].keys()))
                        s['subsystems'][damaged_sys] = max(0, s['subsystems'][damaged_sys] - random.randint(20, 40))
                        await self.broadcast(f"A hit got through! {damaged_sys.capitalize()} took damage!", inverse=True)
                
                self.turn_manager.next_turn()

        if not self.is_game_over():
            self.mission_log.append("MISSION COMPLETE")