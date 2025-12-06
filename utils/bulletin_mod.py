# --- File: utils/bulletin_mod.py ---
from . import atascii_mod as utils
from . import log_utils

# The content for the BBS bulletins is stored directly in this list.
# You can add more dictionaries to this list to create new bulletins.
BULLETINS = [
    {
        "title": "Welcome to the ATASCII Arcade!",
        "content": [
            "Welcome to the system!",
            "This BBS is a tribute to the dial-up days of the 80s.",
            "Please be respectful to other users and have fun.",
            "",
            " - The SysOp"
        ]
    },
    {
        "title": "System News (2025-09-15)",
        "content": [
            "All nine multiplayer and single-player games are now online!",
            "Challenge other users from the Games menu or by using the",
            "'challenge' command directly from the main menu.",
            "Report any bugs to the SysOp via the message system."
        ]
    }
]

async def run_bulletin_menu(player):
    """Displays the list of bulletins and allows the user to read them."""
    while True:
        await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
        await utils.bbs_print(player.writer, "--- System Bulletins ---", player.session_speed, inverse=True)
        
        for i, bulletin in enumerate(BULLETINS, 1):
            await utils.bbs_print(player.writer, f"({i}) {bulletin['title']}", player.session_speed)
        
        await utils.bbs_print(player.writer, "", player.session_speed)
        choice_str = await utils.prompt_for_input(player.reader, player.writer, "Enter # to read, or (Q)uit: ", player.session_speed)

        if not choice_str or choice_str.lower() == 'q':
            break

        if choice_str.isdigit():
            try:
                choice_num = int(choice_str)
                if 1 <= choice_num <= len(BULLETINS):
                    # Select the bulletin from the list (adjusting for zero-based index)
                    bulletin = BULLETINS[choice_num - 1]
                    
                    # Display the selected bulletin's content
                    await utils.bbs_print(player.writer, utils.CLEAR_SCREEN, player.session_speed)
                    await utils.bbs_print(player.writer, f"--- {bulletin['title']} ---", player.session_speed, inverse=True)
                    for line in bulletin['content']:
                        await utils.bbs_print(player.writer, line, player.session_speed)
                    
                    await utils.prompt_for_enter(player.reader, player.writer, player.session_speed)
                else:
                    await utils.bbs_print(player.writer, "Invalid bulletin number.", player.session_speed)
                    await utils.wait(1.5)
            except ValueError:
                await utils.bbs_print(player.writer, "Invalid input.", player.session_speed)
                await utils.wait(1.5)
        else:
            await utils.bbs_print(player.writer, "Invalid command.", player.session_speed)
            await utils.wait(1.5)