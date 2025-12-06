# --- File: doors/cypher_wars.py (Upgraded with Level 10 OTP Challenge & Full Word List) ---
import asyncio
import sqlite3
import random
import string
from utils import atascii_mod as utils
from utils import log_utils

# ==============================================================================
# CIPHER LOGIC & WORD LIST (Full Version)
# ==============================================================================
WORD_LIST = [
    # Computer & Tech
    "ATARI", "FUJINET", "ARCADE", "NETWORK", "CHALLENGE", "TERMINAL",
    "BYTE", "BBS", "MODEM", "RETRO", "COMPUTER", "JOYSTICK", "PROTOCOL",
    "SERVER", "CLIENT", "UPLOAD", "DOWNLOAD", "ASCII", "ATASCII", "SYSOP",
    "NODE", "PROMPT", "LOGIN", "PASSWORD", "ENCRYPT", "DECRYPT", "CYPHER",
    "ALGORITHM", "DATABASE", "SOCKET", "CONNECTION", "BANDWIDTH", "PING",
    # 80s Electronics & Gadgets
    "WALKMAN", "BOOMBOX", "CASSETTE", "MIXTAPE", "SYNTHESIZER", "PAGER",
    "ANSWERING MACHINE", "CAMCORDER", "BETAMAX", "KEYTAR", "POLAROID",
    "LASERDISC", "VCR",
    # 80s Pop Culture, Toys & Movies
    "GOONIES", "GREMLINS", "GHOSTBUSTERS", "FERRIS BUELLER", "MADONNA",
    "PRINCE", "SYNTHPOP", "NEW WAVE", "GLAM ROCK", "AEROBICS",
    "RUBIKS CUBE", "CABBAGE PATCH", "GARBAGE PAIL KIDS", "VIEWMASTER",
    "TRAPPER KEEPER", "JEM AND THE HOLOGRAMS", "MASTERS OF THE UNIVERSE",
    # 80s Fashion & Style
    "ACID WASH", "LEG WARMERS", "NEON", "MULLET", "PERM", "SPANDEX",
    "FANNY PACK", "PARACHUTE PANTS", "SHOULDER PADS", "SWATCH WATCH",
    # 80s Slang
    "RADICAL", "GNARLY", "TOTALLY", "AWESOME", "BODACIOUS", "TUBULAR",
    # 80s Bands (Single Word)
    "JOURNEY", "POLICE", "GENESIS", "QUEEN", "TOTO", "HEART", "RUSH",
    "FOREIGNER", "SURVIVOR", "BOSTON", "KANSAS", "CHICAGO", "YES",
    "BLONDIE", "PRETENDERS", "INXS", "U2", "DEVO", "ERASURE", "YAZOO",
    "ULTRAVOX", "VISAGE", "ALPHAVILLE", "CAMOUFLAGE", "OINGO",
    "METALLICA", "ANTHRAX", "SLAYER", "MEGADETH", "EXODUS", "TESTAMENT",
    "WHITESNAKE", "POISON", "CINDERELLA", "RATT", "DOKKEN", "WINGER",
    "WARRANT", "STRYPER", "SCORPIONS", "ACCEPT", "SAXON", "DIO",
    "VENOM", "BATHORY", "KREATOR", "SODOM", "DESTRUCTION", "OVERKILL",
    "ANNIHILATOR", "SEPULTURA", "DEATH", "DANZIG",
    # 80s Song Titles (Single Word)
    "AFRICA", "ROSANNA", "THRILLER", "BEAT", "MANIAC", "FOOTLOOSE",
    "DANGER", "AXELF", "RIO", "VIENNA", "RELAX", "FAITH", "HEAVEN",
    "GLORIA", "VALERIE", "SHOUT", "KARMA", "GIRLS", "TIME", "TRUE",
    "GOLD", "REBEL", "EYES", "JESSIE", "JACK", "DIANE", "WALK", "JANIE",
    "JUMP", "PANAMA", "MANEATER", "PHYSICAL", "ABRACADABRA", "CELEBRATION",
    "FAME", "FLASHDANCE", "HOLIDAY", "MATERIAL", "BORDERLINE", "LUCKY",
    "CHERISH", "ANGEL", "CONGA", "RHYTHM", "HARVEST", "DESIRE",
    "VOICES", "MISSING", "NEVER", "TOGETHER", "ALWAYS", "HYSTERIA",
    # 80s Cars
    "MUSTANG", "CAMARO", "CORVETTE", "FIREBIRD", "TRANS AM", "FIERO",
    "DELOREAN", "TESTAROSSA", "COUNTACH", "QUATTRO", "SUPRA", "CELICA",
    "PRELUDE", "MIATA", "SCIROCCO", "JETTA", "CABRIOLET", "RABBIT",
    "THUNDERBIRD", "BRONCO", "TAURUS", "ESCORT", "PROBE", "BLAZER",
    "MONTE CARLO", "CAVALIER", "CELEBRITY", "REGAL", "RIVIERA", "LESABRE",
    "GRAND NATIONAL", "CUTLASS", "TORONADO", "DEVILLE", "ELDORADO",
    "LEBARON", "VOYAGER", "CARAVAN", "DAYTONA", "CHARGER", "RELIANT",
    "CONQUEST", "CHEROKEE", "WAGONEER", "EAGLE", "MR2", "CRESSIDA",
    "ACCORD", "CIVIC", "CRX", "MAXIMA", "SENTRA", "PULSAR", "300ZX",
    "RX7", "626", "BRAT", "STARION", "911", "944", "928", "MONDIAL",
    "FUEGO", "SCORPIO", "MERKUR", "ALLANTE", "REATTA", "BERETTA",
    # 80s Popular Names
    "MICHAEL", "JESSICA", "CHRISTOPHER", "JENNIFER", "MATTHEW", "AMANDA",
    "JASON", "ASHLEY", "DAVID", "SARAH", "JAMES", "STEPHANIE", "ROBERT",
    "MELISSA", "JOHN", "NICOLE", "JOSEPH", "HEATHER", "DANIEL", "TIFFANY",
    "WILLIAM", "MICHELLE", "JOSHUA", "KIMBERLY", "KEVIN", "AMY",
    "LIONEL", "WHITNEY", "BRUCE", "CYNDI", "TINA", "RICK", "PAT", "ANNIE",
    "FREDDIE", "STEVIE", "PHIL", "EDDIE", "ARNOLD", "SYLVESTER", "HARRISON",
    "SIGOURNEY", "MOLLY", "EMILIO", "JUDD", "FERRIS", "SLOANE", "INDIANA",
    "MARTY", "AXEL", "ROCKY", "RAMBO", "MACGYVER"
]

JOINERS = ["AND", "OR", "PLUS", "MINUS", "WITH"]
CIPHERS = ["caesar", "atbash", "a1z26"]
DB_FILE = "bbs.sqlite"

def caesar_cipher(text, shift):
    """Encodes text using a Caesar cipher."""
    alphabet = string.ascii_uppercase
    shifted_alphabet = alphabet[shift:] + alphabet[:shift]
    table = str.maketrans(alphabet, shifted_alphabet)
    return text.upper().translate(table)

def atbash_cipher(text):
    """Encodes text using the Atbash cipher (reverse alphabet)."""
    alphabet = string.ascii_uppercase
    reverse_alphabet = alphabet[::-1]
    table = str.maketrans(alphabet, reverse_alphabet)
    return text.upper().translate(table)

def a1z26_cipher(text):
    """Encodes text using the A1Z26 (letter-to-number) cipher."""
    result = []
    # Replace spaces before processing
    for char in text.upper().replace(' ', ''):
        if 'A' <= char <= 'Z':
            result.append(str(ord(char) - ord('A') + 1))
    return "-".join(result)

def generate_puzzle(level):
    """Generates a new puzzle based on the player's level."""
    # Filter out multi-word entries for puzzles that don't support them
    single_words = [w for w in WORD_LIST if ' ' not in w]
    
    num_words = min(1 + level // 3, 5)
    words = random.sample(WORD_LIST, num_words)
    encoded_parts, cipher_keys = [], []
    
    for i, word in enumerate(words):
        # A1Z26 doesn't handle spaces well in this implementation, so we prevent it
        available_ciphers = CIPHERS if ' ' not in word else ["caesar", "atbash"]
        cipher_type = random.choice(available_ciphers)
        
        if cipher_type == "caesar":
            shift = random.randint(1, 25)
            encoded_parts.append(caesar_cipher(word, shift))
            cipher_keys.append(f"WORD {i+1}: SHIFT-{shift}")
        elif cipher_type == "atbash":
            encoded_parts.append(atbash_cipher(word))
            cipher_keys.append(f"WORD {i+1}: REVERSE")
        elif cipher_type == "a1z26":
            encoded_parts.append(a1z26_cipher(word))
            cipher_keys.append(f"WORD {i+1}: A1Z26")
            
    solution = " ".join(words)
    puzzle_str = f" {random.choice(JOINERS)} ".join(encoded_parts)
    return puzzle_str, solution, cipher_keys
    
def one_time_pad_cipher(message, key):
    """Encrypts a message using a key of the same length with modular addition."""
    encrypted_chars = []
    for i in range(len(message)):
        if message[i] == ' ': # Preserve spaces
            encrypted_chars.append(' ')
            continue
        msg_val = ord(message[i]) - ord('A')
        key_val = ord(key[i]) - ord('A')
        encrypted_val = (msg_val + key_val) % 26
        encrypted_chars.append(chr(encrypted_val + ord('A')))
    return "".join(encrypted_chars)

# ==============================================================================
# GAME STATE CLASS
# ==============================================================================
class GameState:
    def __init__(self, writers, readers, participants):
        self.player = participants[0]
        self.writer = self.player.writer
        self.reader = self.player.reader
        self.session_speed = self.player.session_speed
        self.game_over_message = ""

    # --- Database Interaction (Blocking, but acceptable for quick queries) ---
    def _db_execute(self, query, params=(), fetch=None):
        try:
            with sqlite3.connect(DB_FILE) as conn:
                c = conn.cursor()
                c.execute(query, params)
                if fetch == 'one': return c.fetchone()
                if fetch == 'all': return c.fetchall()
                conn.commit()
                return True
        except sqlite3.Error as e:
            log_utils.log_error(f"CypherWars DB Error: {e}")
            return False if fetch is None else (None if fetch == 'one' else [])

    def _ensure_db_setup(self):
        self._db_execute("CREATE TABLE IF NOT EXISTS solved_cypher_words (user_handle TEXT, solved_word TEXT, UNIQUE(user_handle, solved_word))")

    def _get_player_level(self):
        res = self._db_execute("SELECT cypher_level FROM users WHERE handle=?", (self.player.name,), fetch='one')
        return res[0] if res else 1

    def _update_player_level(self, new_level):
        return self._db_execute("UPDATE users SET cypher_level=? WHERE handle=?", (new_level, self.player.name))

    def _save_solved_words(self, solution):
        for word in solution.split():
            self._db_execute("INSERT OR IGNORE INTO solved_cypher_words (user_handle, solved_word) VALUES (?, ?)", (self.player.name, word.upper()))

    def _get_solved_words(self):
        res = self._db_execute("SELECT solved_word FROM solved_cypher_words WHERE user_handle=?", (self.player.name,), fetch='all')
        # Return only single-word solutions for the OTP challenge
        return [row[0] for row in res if ' ' not in row[0]]

    # --- Level 10 Challenge ---
    async def run_final_level(self):
        """The Level 10 challenge: 12 consecutive One-Time Pad puzzles."""
        await utils.bbs_print(self.writer, utils.CLEAR_SCREEN, self.session_speed)
        await utils.bbs_print(self.writer, "--- FINAL CHALLENGE: LEVEL 10 ---", self.session_speed, inverse=True)
        
        solved_words = self._get_solved_words()
        if len(solved_words) < 24:
            await utils.bbs_print(self.writer, "Your solved word bank is insufficient for the final challenge.", self.session_speed)
            await utils.bbs_print(self.writer, f"You need at least 24 unique single-word solutions. You have {len(solved_words)}.", self.session_speed)
            self.game_over_message = f"{self.player.name} reached Level 10 but lacked sufficient solved words."
            await utils.prompt_for_enter(self.reader, self.writer, self.session_speed)
            return

        await utils.bbs_print(self.writer, "You must solve 12 consecutive One-Time Pad ciphers.", self.session_speed)
        await utils.bbs_print(self.writer, "The messages and keys are from your own solved word bank.", self.session_speed)
        await utils.prompt_for_enter(self.reader, self.writer, self.session_speed)

        words_by_len = {}
        for word in set(solved_words):
            words_by_len.setdefault(len(word), []).append(word)

        for i in range(1, 13):
            await utils.bbs_print(self.writer, f"\n--- Puzzle {i} of 12 ---", self.session_speed)
            
            message, key = None, None
            possible_lengths = [l for l, w in words_by_len.items() if len(w) >= 2]
            if not possible_lengths:
                await utils.bbs_print(self.writer, "Error: Could not generate a valid puzzle from your word bank.", self.session_speed)
                self.game_over_message = "Failed Level 10 due to insufficient word variety."
                return
            
            chosen_len = random.choice(possible_lengths)
            message, key = random.sample(words_by_len[chosen_len], 2)
            
            encrypted_message = one_time_pad_cipher(message, key)
            
            await utils.bbs_print(self.writer, f"ENCRYPTED: {encrypted_message}", self.session_speed)
            await utils.bbs_print(self.writer, f"KEY      : {key}", self.session_speed)
            
            answer = await utils.prompt_for_input(self.reader, self.writer, "DECRYPTED MESSAGE: ", self.session_speed)

            if not answer or answer.upper() != message:
                await utils.bbs_print(self.writer, "\nINCORRECT. The connection has been traced. Challenge failed.", self.session_speed, inverse=True)
                await utils.bbs_print(self.writer, f"The correct message was: {message}", self.session_speed)
                self.game_over_message = f"{self.player.name} failed the final challenge on puzzle {i}."
                return

        # If the loop completes, the player has won
        await utils.bbs_print(self.writer, "\n--- CHALLENGE COMPLETE ---", self.session_speed, inverse=True)
        await utils.bbs_print(self.writer, "You have proven your mastery of the system.", self.session_speed)
        await utils.bbs_print(self.writer, "You are a true Cypher Master!", self.session_speed)
        self.game_over_message = f"{self.player.name} has completed Cypher Wars and become a Cypher Master!"
        self._update_player_level(99) # Set a special level for completion


    # --- Main Game Loop ---
    async def run_game(self):
        self._ensure_db_setup()
        player_level = self._get_player_level()

        if player_level >= 10:
            await self.run_final_level()
            await utils.prompt_for_enter(self.reader, self.writer, self.session_speed)
            return

        # Standard puzzle for levels 1-9
        await utils.bbs_print(self.writer, utils.CLEAR_SCREEN, self.session_speed)
        await utils.bbs_print(self.writer, "--- Welcome to Cypher Wars 2045 ---", self.session_speed, inverse=True)
        await utils.bbs_print(self.writer, f"Your current security clearance is: LEVEL {player_level}", self.session_speed)
        await utils.bbs_print(self.writer, "Decode the transmission to increase your clearance.", self.session_speed)
        
        puzzle, solution, keys = generate_puzzle(player_level)

        await utils.bbs_print(self.writer, "\nINCOMING ENCRYPTED TRANSMISSION:", self.session_speed)
        await utils.bbs_print(self.writer, puzzle, self.session_speed, inverse=True)
        await utils.bbs_print(self.writer, "\n--- CIPHER KEY ---", self.session_speed)
        for key in keys:
            await utils.bbs_print(self.writer, key, self.session_speed)
        
        answer = await utils.prompt_for_input(self.reader, self.writer, "\nEnter decoded phrase: ", self.session_speed)

        if answer and answer.upper() == solution:
            self._save_solved_words(solution)
            new_level = player_level + 1
            self._update_player_level(new_level)
            await utils.bbs_print(self.writer, "\nCORRECT! Security clearance increased!", self.session_speed, inverse=True)
            self.game_over_message = f"{self.player.name} was promoted to Cypher Level {new_level}."
        else:
            await utils.bbs_print(self.writer, "\nINCORRECT. The correct phrase was:", self.session_speed, inverse=True)
            await utils.bbs_print(self.writer, solution, self.session_speed)
            self.game_over_message = f"{self.player.name} failed to solve a Level {player_level} puzzle."
        
        await utils.prompt_for_enter(self.reader, self.writer, self.session_speed, prompt="\nPress [Enter] to return to the arcade...")