# --- File: utils/atascii_mod.py (UPDATED to parse new JSON structure) ---
import asyncio
import json
from pathlib import Path

try:
    from .log_utils import log_error
except ImportError:
    log_error = print

SCRIPT_DIR = Path(__file__).parent
JSON_FILE_PATH = SCRIPT_DIR / 'atascii_table.json'
ATASCII_TO_CHAR, CHAR_TO_ATASCII = {}, {}

# --- MODIFIED SECTION START ---
# This block is updated to handle the new JSON file structure.
try:
    with open(JSON_FILE_PATH, 'r', encoding='utf-8') as f:
        # Load the entire JSON structure and access the 'character_set' list
        character_set = json.load(f)['character_set']

    temp_map = {}
    for item in character_set:
        # The character is derived from its decimal value
        char = chr(item['dec'])
        
        # The 'atascii_value' can be an integer (for control codes) or
        # a string (for printable characters).
        atascii_val = item['atascii_value']
        
        if isinstance(atascii_val, str):
            # If it's a string, its ASCII ordinal is the code
            atascii_code = ord(atascii_val)
        else:
            # Otherwise, it's already an integer code
            atascii_code = atascii_val
            
        if atascii_code is not None:
            temp_map[atascii_code] = char
            
    ATASCII_TO_CHAR = temp_map
    
    # Build the reverse mapping dictionary used for sending output
    CHAR_TO_ATASCII = {v: k for k, v in ATASCII_TO_CHAR.items()}

except Exception as e:
    print(f"FATAL: Could not load or parse 'utils/atascii_table.json'. Error: {e}")
    exit()
# --- MODIFIED SECTION END ---


CLEAR_SCREEN_BYTE, ATASCII_EOL, CARRIAGE_RETURN, BACKSPACE = bytes([125]), 155, 13, 126
CLEAR_SCREEN = chr(125)

def is_writer_closing(writer):
    """
    Checks if a writer object is closing, compatible with both asyncio and asyncssh.
    """
    if hasattr(writer, 'is_closing'):
        return writer.is_closing()
    if hasattr(writer, 'is_writable'):
        return not writer.is_writable()
    return True

async def bbs_print(writer, message, session_speed='fast', inverse=False):
    if not writer or is_writer_closing(writer): return
    
    message = str(message)

    delay = 0.033 if session_speed == '300' else 0.0
    try:
        output_bytes = bytearray(CHAR_TO_ATASCII.get(c, ord(c)) for c in message)
        output_bytes.append(ATASCII_EOL)
        if delay > 0:
            for byte in output_bytes:
                writer.write(bytes([byte])); await writer.drain(); await asyncio.sleep(delay)
        else:
            writer.write(output_bytes); await writer.drain()
    except Exception as e:
        log_error(f"Error in bbs_print for {writer.get_extra_info('peername')}: {e}")

async def prompt_for_input(reader, writer, prompt, session_speed='fast'):
    if not writer or is_writer_closing(writer): return ""
    try:
        prompt_bytes = bytearray(CHAR_TO_ATASCII.get(c, ord(c)) for c in prompt)
        writer.write(prompt_bytes); await writer.drain()
        input_bytes = bytearray()
        while True:
            char_byte = await reader.read(1)
            if not char_byte: return ""
            char_code = char_byte[0]
            if char_code == ATASCII_EOL or char_code == CARRIAGE_RETURN: break
            elif char_code in (BACKSPACE, 8, 127):
                if input_bytes:
                    input_bytes.pop()
                    writer.write(bytes([BACKSPACE, ord(' '), BACKSPACE])); await writer.drain()
            elif 32 <= char_code < 127:
                input_bytes.append(char_code)
                writer.write(char_byte); await writer.drain()
        writer.write(bytes([ATASCII_EOL])); await writer.drain()
        return input_bytes.decode('ascii', 'replace').strip()
    except (ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError):
        return ""

async def prompt_for_enter(reader, writer, session_speed='fast', prompt="Press [Enter] to continue..."):
    await prompt_for_input(reader, writer, f"\n{prompt}", session_speed)

async def wait(duration):
    await asyncio.sleep(duration)
    
def write_line_socket(writer, message, inverse=False):
    asyncio.create_task(bbs_print(writer, message, 'fast', inverse))
    
async def get_input_socket(reader, writer, prompt):
    return await prompt_for_input(reader, writer, prompt, 'fast')