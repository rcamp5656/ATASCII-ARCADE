# --- File: utils/config.py ---
from doors import cypher_wars, chrono_mod, leviathan_mod, prowrestling_mod, labyrinth_mod, galaxy_mod, worldwar_mod, cyberfunk_mod, derelict_mod

GAME_CONFIG = {
    'cypher': {"name": "Cypher Wars 2045", "description": "A single-player progression game of code-breaking.", "players_needed": 1, "module": cypher_wars},
    'chrono': {"name": "Chrono-Traders", "description": "A time-traveling trading game.", "players_needed": 4, "module": chrono_mod},
    'leviathan': {"name": "Journey to the Heart of the Leviathan", "description": "A 4-player co-op mission.", "players_needed": 4, "module": leviathan_mod},
    'wrestling': {"name": "Breakin' Battles: Royale", "description": "A 4-crew breakdance battle.", "players_needed": 4, "module": prowrestling_mod},
    'labyrinth': {"name": "The Labyrinth of Logic", "description": "A 4-player co-op puzzle adventure.", "players_needed": 4, "module": labyrinth_mod},
    'galaxy': {"name": "ATASCII Galaxy: Starship Crews", "description": "A 4-player co-op starship adventure.", "players_needed": 4, "module": galaxy_mod},
    'turfwar': {"name": "Beat Street: Turf War", "description": "A 4-crew, grid-based strategy game.", "players_needed": 4, "module": worldwar_mod},
    'cyber': {"name": "Cyberfunk 2085", "description": "A 4-player game of corporate espionage.", "players_needed": 4, "module": cyberfunk_mod},
    'derelict': {"name": "Electric Boogaloo", "description": "A 2-player co-op puzzle adventure.", "players_needed": 2, "module": derelict_mod},
}