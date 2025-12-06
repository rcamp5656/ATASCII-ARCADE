# --- File: utils/games_mod.py (With Integrated S/M Game Launch) ---
import asyncio
import uuid
from . import atascii_mod as utils
from .config import GAME_CONFIG

async def run_games_menu(player, server_context):
    """Main loop for the interactive games menu."""
    writer, reader = player.writer, player.reader

    while True:
        await utils.bbs_print(writer, utils.CLEAR_SCREEN, player.session_speed)
        await utils.bbs_print(writer, "  [BALL]    AVAILABLE GAMES    [BALL]  ", player.session_speed, inverse=True)
        await utils.bbs_print(writer, " ------------------------------------ ", player.session_speed)
        
        game_keys = list(GAME_CONFIG.keys())
        
        for i, game_key in enumerate(game_keys, 1):
            config = GAME_CONFIG[game_key]
            await utils.bbs_print(writer, f"  ({i}) {config['name']} ({config['players_needed']}P)", player.session_speed)

        await utils.bbs_print(writer, " ------------------------------------ ", player.session_speed)
        await utils.bbs_print(writer, "  Enter # to view details & play.", player.session_speed)
        await utils.bbs_print(writer, "  (Q)uit to Main Menu", player.session_speed)
        
        choice_str = await utils.prompt_for_input(reader, writer, f"\n[{player.name} games] > ", player.session_speed)

        if not choice_str or choice_str.lower() == 'q':
            break
        
        if choice_str.isdigit():
            try:
                choice_num = int(choice_str)
                if 1 <= choice_num <= len(game_keys):
                    game_key = game_keys[choice_num - 1]
                    # Pass the server_context down to the details screen
                    game_launched = await show_game_details(player, game_key, GAME_CONFIG[game_key], server_context)
                    # If a game was launched from the details screen, exit the games menu
                    if game_launched:
                        break
                else:
                    await utils.bbs_print(writer, "Invalid game number.", player.session_speed)
                    await utils.wait(1.5)
            except ValueError:
                await utils.bbs_print(writer, "Invalid input.", player.session_speed)
                await utils.wait(1.5)
        else:
            await utils.bbs_print(writer, "Invalid selection.", player.session_speed)
            await utils.wait(1.5)

async def show_game_details(player, game_key, config, server_context):
    """Displays game details and now prompts the user to play."""
    writer, reader = player.writer, player.reader
    await utils.bbs_print(writer, utils.CLEAR_SCREEN, player.session_speed)
    await utils.bbs_print(writer, f"--- {config['name']} ---", player.session_speed, inverse=True)
    await utils.bbs_print(writer, config['description'], player.session_speed)
    await utils.bbs_print(writer, f"\nPlayers: {config['players_needed']}", player.session_speed)
    await utils.bbs_print(writer, "-" * 20, player.session_speed)
    
    # --- NEW: Interactive prompt to play the game ---
    play_choice = await utils.prompt_for_input(reader, writer, "\nPlay now? [y/n] > ", player.session_speed)
    if play_choice.lower() != 'y':
        return False # User chose not to play, return to menu

    mode = await utils.prompt_for_input(reader, writer, "Single [s] or Multi-player [m]? > ", player.session_speed)
    mode = mode.lower()

    if mode == 's':
        await utils.bbs_print(writer, f"\nStarting {config['name']}...", player.session_speed)
        asyncio.create_task(server_context['launch_game'](game_key, [player]))
        await utils.wait(1.5)
        return True # Game was launched
    
    elif mode == 'm':
        if config['players_needed'] <= 1:
            await utils.bbs_print(writer, "This is a single-player only game. Starting now...", player.session_speed)
            asyncio.create_task(server_context['launch_game'](game_key, [player]))
            await utils.wait(1.5)
            return True # Game was launched
        
        needed = config['players_needed']
        names_str = await utils.prompt_for_input(reader, writer, f"Who do you want to challenge? (need {needed-1}): ", player.session_speed)
        player_names = set(names_str.lower().split())

        if len(player_names) != needed - 1:
            await utils.bbs_print(writer, f"Incorrect number of players. This game requires {needed-1} other players.", player.session_speed)
            await utils.wait(2)
            return False # Challenge failed, return to menu
        
        challenged_players = set()
        for name in player_names:
            p_obj = await server_context['find_player'](name)
            if not p_obj or p_obj == player or p_obj.status != 'idle':
                await utils.bbs_print(writer, f"Cannot challenge '{name}'.", player.session_speed)
                challenged_players.clear()
                break
            challenged_players.add(p_obj)

        if len(challenged_players) == needed - 1:
            challenge_id = str(uuid.uuid4())[:6]
            server_context['CHALLENGES'][challenge_id] = {"game_key": game_key, "challenger": player, "challenged": {p.uid for p in challenged_players}, "accepted": set()}
            challenge_msg = f"\n[CHALLENGE] {player.name} has challenged you to '{config['name']}'!\n[CHALLENGE] Type 'accept {challenge_id}' to join."
            for p in challenged_players:
                await utils.bbs_print(p.writer, challenge_msg, p.session_speed)
            await utils.bbs_print(writer, f"Challenge issued (ID: {challenge_id})...", player.session_speed)
            await utils.wait(2)
            return True # Challenge issued, exit menu
        else:
            await utils.bbs_print(writer, "Challenge failed. Please check player names.", player.session_speed)
            await utils.wait(2)
            return False
    else:
        await utils.bbs_print(writer, "Invalid mode selected.", player.session_speed)
        await utils.wait(1.5)
        return False