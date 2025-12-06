# --- File: utils/mainmenu_mod.py (Updated) ---
from . import atascii_mod as utils

def get_menu_display(player):
    """
    Creates and returns the list of menu command options, now including
    MUD-style navigation and a conditional SysOp menu.
    """
    menu_lines = [
        "---[ ATASCII ARCADE MAIN MENU ]---",
        " (O)nline Games  (B)ulletins   (F)iles",
        " (M)essages      (W)ho's Online",
        " (Q)uit / Log Off",
        "------------------------------------",
    ]
    
    # Check if the player has SysOp access (level 100)
    if player.access_level == 100:
        menu_lines.append(" (S)ysOp Menu")
    
    menu_lines.extend([
        "------------------------------------",
        " -- NAVIGATION --------------------",
        " (G)o <N,S,E,W>  (e.g., 'g n')",
        "------------------------------------",
    ])
    
    return menu_lines

async def display_menu_and_get_choice(player):
    """
    Displays the menu commands from get_menu_display() and then
    prompts the user for their next command.
    """
    await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
    menu_lines = get_menu_display(player)
    await utils.bbs_print(player.writer, "", player.session_speed)
    for line in menu_lines:
        await utils.bbs_print(player.writer, line, player.session_speed)
    
    return await utils.prompt_for_input(player.reader, player.writer, f"[{player.name}] > ", player.session_speed)