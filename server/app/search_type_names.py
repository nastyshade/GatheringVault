"""French aliases for type filters, shared by local and Scryfall searches."""
import re
import unicodedata

TYPE_NAMES = {
    "creature": "creature", "creatures": "creature",
    "artefact": "artifact", "artefacts": "artifact",
    "enchantement": "enchantment", "enchantements": "enchantment",
    "ephemere": "instant", "ephemeres": "instant",
    "rituel": "sorcery", "rituels": "sorcery",
    "terrain": "land", "terrains": "land",
    "bataille": "battle", "batailles": "battle",
    "legendaire": "legendary", "legendaires": "legendary",
    "neigeux": "snow", "neigeuse": "snow",
    "de base": "basic",
    "ondin": "merfolk", "ondins": "merfolk",
    "elfe": "elf", "elfes": "elf",
    "humain": "human", "humains": "human",
    "sorcier": "wizard", "sorciers": "wizard",
    "guerrier": "warrior", "guerriers": "warrior",
    "soldat": "soldier", "soldats": "soldier",
    "clerc": "cleric", "clercs": "cleric",
    "chevalier": "knight", "chevaliers": "knight",
    "ange": "angel", "anges": "angel",
    "demon": "demon", "demons": "demon",
    "diable": "devil", "diables": "devil",
    "esprit": "spirit", "esprits": "spirit",
    "loup": "wolf", "loups": "wolf",
    "garou": "werewolf", "garous": "werewolf",
    "gobelin": "goblin", "gobelins": "goblin",
    "geant": "giant", "geants": "giant",
    "nain": "dwarf", "nains": "dwarf",
    "oiseau": "bird", "oiseaux": "bird",
    "chat": "cat", "chats": "cat",
    "chien": "dog", "chiens": "dog",
    "dragon": "dragon", "dragons": "dragon",
    "hydre": "hydra", "hydres": "hydra",
    "elemental": "elemental", "elementaux": "elemental",
    "slivoide": "sliver", "slivoides": "sliver",
    "druide": "druid", "druides": "druid",
    "assassin": "assassin", "assassins": "assassin",
    "voleur": "rogue", "voleurs": "rogue",
    "archer": "archer", "archers": "archer",
    "moine": "monk", "moines": "monk",
    "insecte": "insect", "insectes": "insect",
    "araignee": "spider", "araignees": "spider",
    "serpent": "snake", "serpents": "snake",
    "squelette": "skeleton", "squelettes": "skeleton",
    "zombie": "zombie", "zombies": "zombie",
    "vampire": "vampire", "vampires": "vampire",
    "dinosaure": "dinosaur", "dinosaures": "dinosaur",
    "pirate": "pirate", "pirates": "pirate",
    "saprobionte": "saproling", "saprobiontes": "saproling",
    "equipement": "equipment", "equipements": "equipment",
    "vehicule": "vehicle", "vehicules": "vehicle",
    "aura": "aura", "auras": "aura",
    "foret": "forest", "forets": "forest",
    "ile": "island", "iles": "island",
    "plaine": "plains", "plaines": "plains",
    "marais": "swamp", "montagne": "mountain", "montagnes": "mountain",
}

def normalized(value):
    return "".join(char for char in unicodedata.normalize("NFD", value.casefold())
                   if not unicodedata.combining(char))


def english_type(value):
    """Translate a whole type phrase without touching card names or oracle text."""
    words = normalized(value).split()
    if not any(word in TYPE_NAMES for word in words) and "de base" not in normalized(value):
        return value
    phrase = re.sub(r"\bde base\b", "basic", normalized(value))
    return re.sub(r"[^\W\d_]+", lambda match: TYPE_NAMES.get(match[0], match[0]), phrase)


# Consume quoted strings and regexes first, so an oracle-text search stays intact.
TYPE_FILTER = re.compile(
    r'"(?:\\.|[^"\\])*"|/(?:\\.|[^/\\])*/|'
    r'(?P<key>(?<![\w:])(?:t|type):)(?P<value>"(?:\\.|[^"\\])*"|[^\s()]+)',
    re.I,
)


def translate_type_filters(query):
    def replace(match):
        if not match.group("key"):
            return match[0]
        value = match.group("value")
        quoted = value.startswith('"') and value.endswith('"')
        text = value[1:-1] if quoted else value
        translated = english_type(text)
        return match.group("key") + ('"' + translated + '"' if quoted else translated)
    return TYPE_FILTER.sub(replace, query)
