# --- File: doors/chrono_mod.py (Chrono-Traders: The Æon Flux) ---
import asyncio
import random
from utils import atascii_mod as utils

class GameState:
    """Manages the time-traveling market game."""
    def __init__(self, players, player_readers):
        self.players = players
        self.player_readers = player_readers
        self.active_players = list(players.keys())
        
        # Player State
        self.wallets = {pid: 1000 for pid in self.active_players}
        self.inventories = {pid: {} for pid in self.active_players} # { 'item': quantity }
        self.cargo_limits = {pid: 20 for pid in self.active_players}
        self.ready_players = set()
        
        # Market State
        self.time_zones = {
            "Ancient Rome": {'Marble': (10,50), 'Wine': (5,20), 'Scrolls': (20,80)},
            "Ming Dynasty": {'Silk': (50,200), 'Tea': (15,60), 'Porcelain': (40,150)},
            "Victorian London": {'Steel': (100,300), 'Coal': (20,70), 'Gears': (80,250)},
            "The Future": {'Data-Chips': (500,1500), 'Anti-Grav': (1000,3000), 'Bio-Gel': (250,800)}
        }
        self.current_zone = "Ancient Rome"
        self.market_prices = {}
        self._update_market()
        
        self.rounds_left = 10
        self.game_over_message = ""
        
    def _update_market(self):
        """Generates new random prices for the current time zone."""
        self.market_prices = {}
        for item, price_range in self.time_zones[self.current_zone].items():
            self.market_prices[item] = random.randint(price_range[0], price_range[1])

    async def broadcast(self, message, inverse=False, delay=0.5):
        """Sends a message to all players in the game."""
        for pid in self.active_players:
            writer = self.players.get(pid)
            if writer and not writer.is_closing():
                utils.write_line_socket(writer, message, inverse)
        if delay > 0: await asyncio.sleep(delay)

    def get_initial_status(self):
        return "The Chrono-Flux stabilizes. You find yourself in a temporal nexus with other traders. The goal: profit."

    def is_game_over(self):
        """Checks if the game has ended."""
        if self.rounds_left <= 0:
            if not self.wallets:
                self.game_over_message = "The final jump fades. No traders remain to claim victory."
                return True
                
            winner_id = max(self.wallets, key=self.wallets.get)
            winner_name = winner_id[:6] # Fallback name
            # A better implementation would pass player names into the game state
            # but we work with the provided structure.
            self.game_over_message = f"The final time jump fades. The most successful merchant is {winner_name} with {self.wallets[winner_id]} Chrono-Crystals!"
            return True
        return False
        
    def get_status_for_player(self, player_id):
        """Generates the status display for a single player."""
        cargo_current = sum(self.inventories[player_id].values())
        cargo_limit = self.cargo_limits[player_id]
        
        status = f"\n--- LOCATION: {self.current_zone} ({self.rounds_left} jumps left) --- Wallet: {self.wallets[player_id]} Chrono-Crystals\n"
        status += "MARKET PRICES: " + ", ".join([f"{item}:{price}" for item, price in self.market_prices.items()]) + "\n"
        cargo_str = ", ".join([f"{item} x{qty}" for item, qty in self.inventories[player_id].items()]) or "Empty"
        status += f"YOUR CARGO ({cargo_current}/{cargo_limit}): {cargo_str}\n"
        status += "COMMANDS: buy <qty> <item>, sell <qty> <item>, ready"
        return status
        
    def process_command(self, player_id, command_str):
        """Processes a single command for a player."""
        parts = command_str.lower().split()
        if not parts: return ["Invalid command."]
        verb, args = parts[0], parts[1:]
        
        if verb == "buy" and len(args) >= 2:
            try:
                qty = int(args[0])
                item_name = " ".join(args[1:])
                # Find the correct item name case-insensitively
                item = next((k for k in self.market_prices.keys() if k.lower() == item_name), None)

                if not item or qty <= 0: return ["Invalid item or quantity."]
                
                cargo_current = sum(self.inventories[player_id].values())
                if cargo_current + qty > self.cargo_limits[player_id]:
                    return [f"Not enough cargo space! You only have {self.cargo_limits[player_id] - cargo_current} units of space left."]

                cost = self.market_prices[item] * qty
                if self.wallets[player_id] < cost: return ["Not enough Chrono-Crystals."]
                
                self.wallets[player_id] -= cost
                self.inventories[player_id][item] = self.inventories[player_id].get(item, 0) + qty
                return [f"Purchased {qty} {item} for {cost} Chrono-Crystals."]
            except ValueError: return ["Invalid quantity."]
            
        elif verb == "sell" and len(args) >= 2:
            try:
                qty = int(args[0])
                item_name = " ".join(args[1:])
                # Find the correct item name case-insensitively from inventory
                item = next((k for k in self.inventories[player_id].keys() if k.lower() == item_name), None)
                
                if not item or qty <= 0 or self.inventories[player_id][item] < qty:
                    return ["You don't have that many to sell."]
                
                # Check if item is sellable in the current market
                if item not in self.market_prices:
                    return [f"{item} cannot be sold in this time zone."]

                earnings = self.market_prices[item] * qty
                self.wallets[player_id] += earnings
                self.inventories[player_id][item] -= qty
                if self.inventories[player_id][item] == 0: del self.inventories[player_id][item]
                return [f"Sold {qty} {item} for {earnings} Chrono-Crystals."]
            except ValueError: return ["Invalid quantity."]

        elif verb == "ready":
            if player_id in self.ready_players: return ["You are already ready to time jump."]
            self.ready_players.add(player_id)
            return [f"{player_id[:6]} is ready to jump. ({len(self.ready_players)}/{len(self.active_players)})"]

        return ["Invalid command. Try 'buy', 'sell', or 'ready'."]

    async def check_for_paradox_event(self):
        """25% chance to trigger a cinematic market-shifting event."""
        if random.random() < 0.25:
            await self.broadcast(" ", delay=1)
            await self.broadcast("PARADOX ALERT! A temporal anomaly has been detected!", inverse=True, delay=1.5)
            
            item_to_spike = random.choice(list(self.market_prices.keys()))
            spike_multiplier = random.randint(3, 5)
            self.market_prices[item_to_spike] *= spike_multiplier
            
            await self.broadcast(f"A ripple in the timeline has made {item_to_spike} incredibly valuable in this era!", delay=2)
            await self.broadcast(f"Market price for {item_to_spike} has spiked to {self.market_prices[item_to_spike]}!", inverse=True, delay=1)

    async def get_player_round_commands(self, player_id):
        """Gets commands for a single player until they are ready."""
        writer, reader = self.players[player_id], self.player_readers[player_id]
        
        while player_id not in self.ready_players:
            # Handle player disconnects during the game
            if writer.is_closing():
                self.ready_players.add(player_id) 
                if player_id in self.active_players: self.active_players.remove(player_id)
                del self.wallets[player_id]
                await self.broadcast(f"A trader, {player_id[:6]}, has been lost to the time stream!", inverse=True)
                break
            
            utils.write_line_socket(writer, self.get_status_for_player(player_id))
            command_str = await utils.get_input_socket(reader, writer, f"Trade order for {player_id[:6]} > ")
            
            result_messages = self.process_command(player_id, command_str)
            
            for msg in result_messages:
                # Broadcast 'ready' messages to everyone
                if "ready to jump" in msg:
                    await self.broadcast(msg)
                else:
                    utils.write_line_socket(writer, msg)

    async def run_game(self):
        """The main, self-contained game loop for this module."""
        await self.broadcast(self.get_initial_status())

        while not self.is_game_over():
            # Collect commands from all active players concurrently
            player_tasks = {pid: asyncio.create_task(self.get_player_round_commands(pid)) for pid in self.active_players}
            if not player_tasks: break # End game if all players disconnected
            
            await asyncio.wait(player_tasks.values())
            
            # Check if all remaining players are ready
            if not all(p in self.ready_players for p in self.active_players):
                # This can happen if all players disconnect in a round
                break

            self.rounds_left -= 1
            if self.is_game_over(): break

            self.ready_players.clear()
            self.current_zone = random.choice(list(self.time_zones.keys()))
            self._update_market()
            
            await self.broadcast(f"The temporal flux shifts! Everyone is pulled into {self.current_zone}!", inverse=True, delay=2)
            
            await self.check_for_paradox_event()