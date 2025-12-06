# --- File: doors/cyberfunk_mod.py (Cyberfunk 2085: Corporate Takeover) ---
import asyncio
import random
from utils import atascii_mod as utils

class Agent:
    """Represents a corporate operative."""
    def __init__(self, owner_id, agent_type, agent_id):
        self.owner_id, self.agent_type, self.agent_id = owner_id, agent_type, agent_id
        self.location = "HQ" # District name

    def __repr__(self):
        return f"{self.agent_type.capitalize()}-{self.agent_id}"

class District:
    """Represents a city district on the map."""
    def __init__(self, name):
        self.name = name
        self.controller = None # Player ID of the controlling corp

class TurnManager:
    """Manages the turn order for the 4 players."""
    def __init__(self, player_ids, max_turns=20):
        self.player_ids, self.turns_left = list(player_ids), max_turns
        self.current_turn_index, self.current_player_id = 0, self.player_ids[0] if self.player_ids else None
    
    def next_turn(self):
        if not self.player_ids: return
        self.current_turn_index = (self.current_turn_index + 1) % len(self.player_ids)
        self.current_player_id = self.player_ids[self.current_turn_index]
        if self.current_turn_index == 0: self.turns_left -= 1

class GameState:
    """Manages the 4-way corporate war."""
    def __init__(self, players, player_readers):
        self.players, self.player_readers = players, player_readers
        self.active_players = list(players.keys())
        self.turn_manager = TurnManager(self.active_players)
        
        self.creds = {pid: 100 for pid in self.active_players}
        self.districts = {name.lower().replace(" ","-"): District(name) for name in ["Uptown", "Downtown", "The Docks", "Neon Alley", "Sub-Sector 9"]}
        self.agents = {pid: [] for pid in self.active_players}
        
        self.game_over_message = ""
        self.agent_counter = 0

    async def broadcast(self, message, inverse=False, delay=0.5):
        for pid in self.active_players:
            writer = self.players.get(pid)
            if writer and not writer.is_closing():
                utils.write_line_socket(writer, message, inverse)
        if delay > 0: await asyncio.sleep(delay)

    def get_initial_status(self):
        return "The board is set. The neon glow of Neo-Kyoto reflects in your chrome eyes. It's time for a hostile takeover."

    def is_game_over(self):
        for pid in self.active_players:
            controlled_districts = [d for d in self.districts.values() if d.controller == pid]
            if len(controlled_districts) >= 3:
                self.game_over_message = f"CEO {pid[:6]} has achieved a corporate monopoly, controlling a majority of Neo-Kyoto!"
                return True
        if self.turn_manager.turns_left <= 0:
            self.game_over_message = "The fiscal year ends in a stalemate. No single corporation reigns supreme."
            return True
        return False
        
    def get_status_for_player(self, player_id):
        status = f"\n--- CORP REPORT: CEO {player_id[:6]} --- Creds: {self.creds[player_id]} ---\n"
        status += "Districts of Neo-Kyoto:\n"
        for key, d in self.districts.items():
            control = f"Controlled by {d.controller[:6]}" if d.controller else "Uncontrolled"
            agents_here = [str(a) for pid in self.active_players for a in self.agents[pid] if a.location == key]
            status += f"  - {d.name} ({key}): {control}. Agents present: {', '.join(agents_here) or 'None'}\n"
        
        your_agents = [f"{a!r} (at {a.location})" for a in self.agents[player_id]]
        status += "Your Agents: " + (', '.join(your_agents) or "None") + "\n"
        status += "COMMANDS: hire <exec|netrunner|fixer>, deploy <agentID> to <district-key>, op <takeover|datamine|sabotage> on <target>"
        return status
        
    def process_command(self, player_id, command_str):
        parts = command_str.lower().split()
        if not parts: return ["Invalid command."]
        verb, args = parts[0], parts[1:]

        if verb == "hire" and args:
            agent_type = args[0]
            costs = {"exec": 40, "netrunner": 50, "fixer": 50}
            if agent_type not in costs: return [f"Invalid agent type."]
            cost = costs[agent_type]
            if self.creds[player_id] < cost: return ["Insufficient Creds."]
            
            self.creds[player_id] -= cost
            self.agent_counter += 1
            new_agent = Agent(player_id, agent_type, self.agent_counter)
            self.agents[player_id].append(new_agent)
            return [f"Hired {new_agent!r} for {cost} Creds. They await deployment at HQ."]
        
        elif verb == "deploy" and len(args) >= 3 and args[1] == "to":
            agent_id_str, district_key = args[0], args[2]
            try:
                agent_num = int("".join(filter(str.isdigit, agent_id_str)))
                agent = next((a for a in self.agents[player_id] if a.agent_id == agent_num), None)
            except ValueError:
                agent = None

            if not agent: return [f"Agent {agent_id_str} not found in your roster."]
            if district_key not in self.districts: return [f"District '{district_key}' does not exist."]
            
            agent.location = district_key
            return [f"Agent {agent!r} has been deployed to {self.districts[district_key].name}."]

        elif verb == "op" and len(args) >= 3 and args[1] == "on":
            op_name, target_key = args[0], args[2]
            
            if op_name == "takeover":
                if target_key not in self.districts: return ["Invalid district target."]
                district = self.districts[target_key]
                execs_here = [a for a in self.agents[player_id] if a.agent_type == 'exec' and a.location == target_key]
                if not execs_here: return ["You need an Exec in the district to attempt a takeover."]
                
                rival_execs = [a for pid in self.active_players if pid != player_id for a in self.agents[pid] if a.agent_type == 'exec' and a.location == target_key]
                
                if len(execs_here) > len(rival_execs):
                    district.controller = player_id
                    return [f"SUCCESS! Your corporate influence is undeniable. You have seized control of {district.name}!"]
                else:
                    return [f"FAILURE! Your influence is not strong enough to overcome the rival presence in {district.name}."]
            
            elif op_name == "datamine":
                if target_key not in self.districts: return ["Invalid district target."]
                district = self.districts[target_key]
                if not district.controller or district.controller == player_id: return ["Cannot perform datamine on an uncontrolled or your own district."]
                
                netrunners_here = [a for a in self.agents[player_id] if a.agent_type == 'netrunner' and a.location == target_key]
                if not netrunners_here: return ["You need a Netrunner in the district for this operation."]
                
                stolen_creds = random.randint(20, 50)
                self.creds[district.controller] = max(0, self.creds[district.controller] - stolen_creds)
                self.creds[player_id] += stolen_creds
                return [f"SUCCESS! Your Netrunner slices through the firewalls, siphoning {stolen_creds} Creds from {district.controller[:6]}'s accounts in {district.name}!"]
            
            elif op_name == "sabotage":
                rival_agents = [a for pid in self.active_players if pid != player_id for a in self.agents[pid] if a.location == target_key]
                if not rival_agents: return ["No rival agents to sabotage in this district."]

                fixers_here = [a for a in self.agents[player_id] if a.agent_type == 'fixer' and a.location == target_key]
                if not fixers_here: return ["You need a Fixer in the district for this operation."]
                
                target_agent = random.choice(rival_agents)
                self.agents[target_agent.owner_id].remove(target_agent)
                return [f"SUCCESS! Your Fixer runs a covert op. {target_agent!r} belonging to {target_agent.owner_id[:6]} has been... removed from the equation."]

            return ["Invalid operation."]
            
        return ["Invalid command syntax."]

    async def run_game(self):
        await self.broadcast(self.get_initial_status())
        
        while not self.is_game_over():
            player_id = self.turn_manager.current_player_id
            
            # Passive income at the start of the turn
            self.creds[player_id] += 20 + 10 * len([d for d in self.districts.values() if d.controller == player_id])

            writer, reader = self.players.get(player_id), self.player_readers.get(player_id)
            if not writer or writer.is_closing():
                # For simplicity, we just skip the turn for a disconnected player
                if player_id in self.active_players: self.active_players.remove(player_id)
                self.turn_manager.next_turn()
                continue
            
            utils.write_line_socket(writer, self.get_status_for_player(player_id))
            command_str = await utils.get_input_socket(reader, writer, f"Directives for CEO {player_id[:6]} > ")

            result_messages = self.process_command(player_id, command_str)
            for msg in result_messages:
                await self.broadcast(msg)

            self.turn_manager.next_turn()