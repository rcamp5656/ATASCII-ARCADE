# --- File: doors/labyrinth_mod.py (The Labyrinth of Logic) ---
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
    """Manages the 4-player co-op puzzle adventure inside the Logic Core."""
    def __init__(self, players, player_readers):
        self.players = players
        self.player_readers = player_readers
        self.active_players = list(players.keys())
        self.turn_manager = TurnManager(self.active_players)
        
        roles = ["Architect", "Conduit", "Analyst", "Bridge"]
        random.shuffle(roles)
        self.player_roles = {pid: roles.pop() for pid in self.active_players}
        
        # All players move together, so we only need one location tracker.
        self.team_location = "entry-hub"
        
        self.mission_stage = 0
        self.game_over_message = ""
        self._initialize_labyrinth()

    def _initialize_labyrinth(self):
        """Sets up the nodes, puzzles, and states for the adventure."""
        self.nodes = {
            "entry-hub": {
                "name": "Entry Hub",
                "desc": "You materialize in a vast, quiet space of glowing lines. A single, massive data-gate looms to the [north]. It is currently inert.",
                "exits": {"north": "firewall-node"},
                "puzzle_state": {"gate_powered": False}
            },
            "firewall-node": {
                "name": "Firewall Node",
                "desc": "This chamber is dominated by a shimmering wall of cryptographic light - a Firewall. Three colored energy conduits [red, green, blue] are on the floor. A gateway lies to the [north].",
                "exits": {"south": "entry-hub", "north": "core-chamber"},
                "puzzle_state": {
                    "pattern": random.sample(["red", "blue", "green"], 3), # Randomize the pattern each game
                    "input_sequence": [],
                    "solved": False,
                    "analyst_scan_data": "Firewall integrity is 100%. Requires a sequential three-color energy input to disarm.",
                    "architect_scan_data": "The northern gateway is locked by the Firewall. The southern exit is stable."
                }
            },
            "core-chamber": {
                "name": "Logic Core Chamber",
                "desc": "You've reached the heart of the Labyrinth. A colossal, pulsating crystal of pure data floats in the center. It seems stable... for now.",
                "exits": {},
                "puzzle_state": {}
            }
        }

    async def broadcast(self, message, inverse=False, delay=0.5):
        for pid in self.active_players:
            writer = self.players.get(pid)
            if writer and not writer.is_closing():
                utils.write_line_socket(writer, message, inverse)
        if delay > 0: await asyncio.sleep(delay)

    def get_initial_status(self):
        initial_msg = "Connection established. Welcome, Shapers. The Logic Core requires stabilization."
        for pid, role in self.player_roles.items():
            utils.write_line_socket(self.players[pid], f"Your assigned function is: {role}.", inverse=True)
        return initial_msg

    def is_game_over(self):
        if self.mission_stage == -1:
            self.game_over_message = "Critical logic failure. The Core has collapsed. Mission failed."
            return True
        if self.mission_stage == 99:
            self.game_over_message = "The Logic Core is stabilized. Your work is done, Shapers. Excellent work."
            return True
        return False

    def get_status_for_player(self, player_id):
        role = self.player_roles[player_id]
        location_key = self.team_location
        node = self.nodes[location_key]
        
        status = f"\n--- {role.upper()} INTERFACE --- LOCATION: {node['name']} ---\n{node['desc']}\n"
        
        if role == "Architect":
            exits_info = [f"[{d.upper()}] to {self.nodes[k]['name']}" for d, k in node['exits'].items()]
            status += "Architect Scan: Exits are -> " + ", ".join(exits_info) + "\n"
            if "architect_scan_data" in node.get("puzzle_state", {}):
                status += f"Analysis: {node['puzzle_state']['architect_scan_data']}\n"
            status += "COMMANDS: scan, go <dir>"
        elif role == "Conduit":
            if location_key == "firewall-node": status += "Energy Flow: Conduits for [RED], [GREEN], [BLUE] are active.\n"
            elif location_key == "entry-hub": status += "Energy Flow: A raw energy stream is available to be channeled.\n"
            status += "COMMANDS: channel <color> into <object>, go <dir>"
        elif role == "Analyst":
            if "analyst_scan_data" in node.get('puzzle_state', {}):
                status += f"Analysis: {node['puzzle_state']['analyst_scan_data']}\n"
            status += "COMMANDS: decompile <object>, go <dir>"
        elif role == "Bridge":
            # The Bridge role is simpler in this implementation, focusing on movement.
            status += "COMMANDS: go <dir>"

        return status
        
    def process_command(self, player_id, command_str):
        role = self.player_roles[player_id]
        parts = command_str.lower().split()
        if not parts: return ["Null command received."]
        verb, args = parts[0], parts[1:]
        location = self.team_location
        node = self.nodes[location]

        # Universal command for all roles
        if verb == "go" and args:
            direction = args[0]
            if direction in node["exits"]:
                dest_key = node['exits'][direction]
                # Check for puzzle locks before allowing movement
                if location == "entry-hub" and not node['puzzle_state']['gate_powered']:
                    return ["The data-gate to the north is inert. The Conduit must power it."]
                if location == "firewall-node" and not node['puzzle_state']['solved']:
                    return ["The gateway to the Core Chamber is locked by the Firewall."]
                
                self.team_location = dest_key
                return [f"The entire team transits {direction.upper()} to the {self.nodes[dest_key]['name']}."]
            return ["Invalid exit."]

        # Role-specific commands
        if role == "Architect":
            if verb == "scan": return ["Scanning... Map data refreshed."]
        elif role == "Conduit":
            if verb == "channel" and len(args) >= 3 and args[1] == "into":
                color, obj = args[0], args[2]
                if location == "entry-hub" and obj == "gate":
                    node["puzzle_state"]["gate_powered"] = True
                    return ["The Conduit channels raw energy into the data-gate... It hums to life and opens!"]
                if location == "firewall-node" and obj == "firewall":
                    if color not in ["red", "green", "blue"]: return ["Invalid energy color."]
                    
                    ps = node['puzzle_state']
                    ps['input_sequence'].append(color)
                    messages = [f"Conduit channels [{color.upper()}] energy into the Firewall. It hums expectantly."]
                    
                    if ps['input_sequence'] == ps['pattern'][:len(ps['input_sequence'])]:
                        messages.append("The Firewall emits a positive chime.")
                        if len(ps['input_sequence']) == len(ps['pattern']):
                            ps['solved'] = True
                            messages.append("SEQUENCE ACCEPTED! The Firewall dissolves! The path north is open!")
                    else:
                        messages.append("SEQUENCE REJECTED! The Firewall buzzes harshly and resets!"); ps['input_sequence'] = []
                    return messages
                return ["Cannot channel energy into that object here."]
        elif role == "Analyst":
            if verb == "decompile" and args and location == "firewall-node" and args[0] == "firewall":
                pattern_str = "-".join(node['puzzle_state']['pattern']).upper()
                return [f"Decompiling the Firewall encryption... Pattern found! The required sequence is: [{pattern_str}]"]
            return ["That object has no data to decompile."]
            
        return [f"Invalid command for your role ({role})."]

    async def run_game(self):
        """The main, self-contained game loop for the Labyrinth mission."""
        await self.broadcast(self.get_initial_status(), delay=2)
        
        while not self.is_game_over():
            player_id = self.turn_manager.current_player_id
            writer = self.players.get(player_id)
            reader = self.player_readers.get(player_id)

            if not writer or writer.is_closing():
                # If one player disconnects, the mission fails
                self.mission_stage = -1
                await self.broadcast("A Shaper has disconnected. The link is unstable... Core collapse is imminent!", inverse=True)
                continue
            
            utils.write_line_socket(writer, self.get_status_for_player(player_id))
            command_str = await utils.get_input_socket(reader, writer, f"Action, {self.player_roles[player_id]} > ")
            result_messages = self.process_command(player_id, command_str)
            for msg in result_messages:
                await self.broadcast(msg)
            
            # Check for win condition after a command is processed
            if self.team_location == "core-chamber":
                self.mission_stage = 99
                await self.broadcast("You have reached the Logic Core.", delay=2)
                await self.broadcast("LOGIC CORE: Stability reached. System integrity at 100%.", True, 2)
            
            self.turn_manager.next_turn()