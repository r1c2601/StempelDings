import json
import os
import sys
from typing import Any, Dict

DEFAULT_APP_TITLE = "Zeiterfassung"
APP_VERSION = "v1.3.0"


def get_exe_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_path_config_file() -> str:
    return os.path.join(get_exe_dir(), "path_config.json")


def load_path_config() -> Dict[str, Any]:
    cfg_path = get_path_config_file()
    default_data_dir = os.path.join(get_exe_dir(), "data")
    cfg = {
        "data_dir": default_data_dir,
        "db_filename": "zeiterfassung.db",
    }
    if os.path.exists(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                if loaded.get("data_dir"):
                    cfg["data_dir"] = str(loaded["data_dir"]).strip()
                if loaded.get("db_filename"):
                    cfg["db_filename"] = str(loaded["db_filename"]).strip()
        except Exception:
            pass
    return cfg


def save_path_config(data_dir: str, db_filename: str = "zeiterfassung.db") -> str:
    cfg_path = get_path_config_file()
    payload = {
        "data_dir": data_dir.strip(),
        "db_filename": (db_filename or "zeiterfassung.db").strip(),
    }
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return cfg_path


def get_data_dir() -> str:
    d_dir = load_path_config()["data_dir"]
    os.makedirs(d_dir, exist_ok=True)
    return d_dir


def get_db_path() -> str:
    cfg = load_path_config()
    return os.path.join(get_data_dir(), cfg["db_filename"])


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
    "DB_PATH_CHANGE": "Datenbankpfad geändert",
    "PG_MIGRATE": "PostgreSQL-Migration",
}
