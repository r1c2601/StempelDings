import os
import sys

DEFAULT_APP_TITLE = "Zeiterfassung"
APP_VERSION = "v1.2.0"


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

ROLE_LABELS = {
    "operator": "Bediener",
    "admin": "Administrator",
}

AUDIT_ACTION_LABELS = {
    "ENTRY_UPDATE": "Zeitbuchung geändert",
    "ENTRY_DELETE": "Zeitbuchung gelöscht",
    "EMP_CREATE": "Mitarbeiter angelegt",
    "EMP_UPDATE": "Stammdaten geändert",
    "EMP_DELETE": "Mitarbeiter gelöscht",
    "CSV_IMPORT": "CSV-Import",
    "USER_CREATE": "Benutzer angelegt",
    "USER_PW_RESET": "Passwort zurückgesetzt",
    "USER_DELETE": "Benutzer gelöscht",
    "DEPT_CREATE": "Bereich angelegt",
    "DEPT_RENAME": "Bereich umbenannt",
    "DEPT_DELETE": "Bereich gelöscht",
    "SETTING_UPDATE": "Einstellung geändert",
    "FLAGS_CLEARED": "Markierungen freigegeben",
    "DB_BACKUP": "Datenbank-Backup",
}
