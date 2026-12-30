"""Constants for Kay Premium."""

DOMAIN = "kay_premium"
VERSION = "0.7.0"
PANEL_URL = "kay-premium"
STATIC_URL = "/kay_premium_static"
MODES = ("fim", "sware", "domi", "soti", "off")

DEFAULT_CONFIG = {
    "theme": "lo",
    "rooms": {},  # area_id -> {"kind": "s|k|c|t|l|o", "hide": bool}
    "main_area": None,
    "tv": None,
    "alarm": None,
    "power": None,
    "todo": None,
    "notify": [],  # names of notify services, such as mobile_app_pixel
    "away_plugs": [],  # switches that "soti" may turn off; empty means none
    # arming by itself: only when every person in the list has left
    "auto": {"leave": False, "back": False, "minutes": 5, "people": []},
    "routines": [],
    "report": {"on": False, "at": "20:30"},
    "ai": {"agent": None},
    "lang": "ht",
    "cam": {"on": False, "when": "away", "ai": None, "pairs": []},  # pairs: a sensor that wakes a camera
    "vacation": {"on": False, "until": "22:30"},
    "safety": {"lights": True, "all_phones": True, "valves": []},
    "energy": {"price": 0.0, "limit": 0, "minutes": 30},  # limit 0: no alert
    "voice": {"stt": None},
    "blackout": {"on": False, "sensor": None, "battery": None, "plugs": [], "gap": 10},  # None: the server's own battery
    "bell": {"on": False, "bells": [], "tvs": []},  # bells: a button and the camera that looks at it
    "brand": {"name": "", "phone": "", "mail": "", "color": "", "logo": "", "note": ""},
    "profiles": {},  # user id -> {"kind", "rooms": None or area ids, "can": [...]}
    "setup_done": False,
    "watch": {"battery": True, "offline": True, "lights": True, "open": True},
}

# settings that are saved piece by piece
GROUPS = ("watch", "auto", "report", "ai", "cam", "vacation", "safety", "energy", "voice", "blackout", "bell", "brand")

# words in an area's name that say what kind of room it is, most specific first
KIND_WORDS = (
    ("t", ("twalet", "douch", "beny", "saldeben", "sal de ben", "bain", "toilet", "twalet", "wc", "bath", "shower", "bano", "badkamer")),
    ("k", ("kizin", "cuisine", "kitchen", "cocina", "kushina", "manje", "manger", "dining", "keuken", "eetkamer")),
    ("c", ("chanm", "chambre", "bedroom", "habitacion", "kamber", "dormi", "kouche", "nursery", "slaapkamer", "kinderkamer")),
    ("l", ("lakou", "jaden", "jardin", "garden", "yard", "patio", "terras", "terrace", "pisin", "pool", "kura", "deyo", "outdoor", "exterieur", "galri", "garaj", "garage", "driveway", "tuin", "buiten", "balkon", "zwembad", "oprit", "veranda")),
    ("s", ("salon", "living", "sejour", "lounge", "sala", "family", "woonkamer")),
)
