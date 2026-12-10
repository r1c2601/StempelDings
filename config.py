import os
import sys

DEFAULT_APP_TITLE = "Zeiterfassung"
APP_VERSION = "v1.1.0"


def get_base_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = get_base_dir()
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "zeiterfassung.db")

AUTH_SESSION_TIMEOUT_SECONDS = 600  # 10 Minuten

DEFAULT_AREAS = ["Bereich 1", "Bereich 2"]

ABWESENHEITS_TYPEN = ["Urlaub", "Krank", "Kindkrank", "DF", "WF"]
ABWESENHEITS_KUERZEL = {
    "Urlaub": "U",
    "Krank": "K",
    "Kindkrank": "KK",
    "DF": "DF",
    "WF": "WF",
}
