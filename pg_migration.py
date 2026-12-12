import sqlite3
from typing import Callable, Dict, Optional, Tuple


def _load_pg_driver():
    try:
        import psycopg  # type: ignore
        return ("psycopg3", psycopg)
    except ImportError:
        pass
    try:
        import psycopg2  # type: ignore
        return ("psycopg2", psycopg2)
    except ImportError:
        pass
    return (None, None)


def is_postgres_driver_available() -> Tuple[bool, str]:
    kind, _ = _load_pg_driver()
    if kind == "psycopg3":
        return True, "Treiber 'psycopg' (v3) verfügbar."
    if kind == "psycopg2":
        return True, "Treiber 'psycopg2' verfügbar."
    return (
        False,
        "Kein PostgreSQL-Treiber installiert ('psycopg[binary]' fehlt in dieser Build-Umgebung).",
    )


def _connect_pg(
    host: str,
    port: int,
    dbname: str,
    user: str,
    password: str,
    sslmode: str = "prefer",
):
    kind, drv = _load_pg_driver()
    if not kind:
        raise RuntimeError(
            "PostgreSQL-Treiber ('psycopg' oder 'psycopg2') ist nicht installiert."
        )
    if kind == "psycopg3":
        return drv.connect(
            host=host.strip(),
            port=int(port),
            dbname=dbname.strip(),
            user=user.strip(),
            password=password,
            sslmode=sslmode or "prefer",
            autocommit=False,
        )
    else:
        conn = drv.connect(
            host=host.strip(),
            port=int(port),
            dbname=dbname.strip(),
            user=user.strip(),
            password=password,
            sslmode=sslmode or "prefer",
        )
        conn.autocommit = False
        return conn


def test_postgres_connection(
    host: str,
    port: int,
    dbname: str,
    user: str,
    password: str,
    sslmode: str = "prefer",
) -> Tuple[bool, str]:
    ok_drv, drv_msg = is_postgres_driver_available()
    if not ok_drv:
        return False, drv_msg
    try:
        conn = _connect_pg(host, port, dbname, user, password, sslmode)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT version();")
                ver = cur.fetchone()[0]
            conn.rollback()
        finally:
            conn.close()
        short_ver = ver.split(",")[0] if ver else "PostgreSQL"
        return True, f"Verbindung erfolgreich ({short_ver})."
    except Exception as exc:
        return False, f"Verbindung fehlgeschlagen: {exc}"


PG_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS locations (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    bundesland TEXT NOT NULL DEFAULT 'Sachsen',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS departments (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    location_name TEXT NOT NULL DEFAULT 'Chemnitz',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('operator', 'admin')),
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS employees (
    id SERIAL PRIMARY KEY,
    pos_nr TEXT NOT NULL,
    nachname TEXT NOT NULL,
    vorname TEXT NOT NULL,
    wochenstunden DOUBLE PRECISION NOT NULL DEFAULT 40.0,
    abwesenheitsstunden DOUBLE PRECISION NOT NULL DEFAULT 8.0,
    default_bereich TEXT NOT NULL,
    location_name TEXT NOT NULL DEFAULT 'Chemnitz',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_employees_active_name
    ON employees(is_active, nachname, vorname);

CREATE TABLE IF NOT EXISTS time_entries (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    work_date TEXT NOT NULL,
    bereich TEXT NOT NULL,
    entry_type TEXT NOT NULL CHECK(entry_type IN ('SHIFT', 'ABSENCE')),
    kommen TEXT DEFAULT '',
    gehen TEXT DEFAULT '',
    pause_min INTEGER NOT NULL DEFAULT 0,
    absence_type TEXT DEFAULT '',
    net_minutes INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT '',
    is_modified INTEGER NOT NULL DEFAULT 0,
    needs_clarification INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_time_entries_date
    ON time_entries(work_date);

CREATE INDEX IF NOT EXISTS idx_time_entries_emp_date
    ON time_entries(employee_id, work_date);

CREATE TABLE IF NOT EXISTS audit_log (
    id SERIAL PRIMARY KEY,
    timestamp TEXT NOT NULL,
    username TEXT NOT NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    target_label TEXT NOT NULL,
    diff_summary TEXT NOT NULL,
    before_json TEXT DEFAULT '',
    after_json TEXT DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_audit_log_ts
    ON audit_log(timestamp DESC);
"""


def migrate_sqlite_to_postgres(
    sqlite_db_path: str,
    host: str,
    port: int,
    dbname: str,
    user: str,
    password: str,
    sslmode: str = "prefer",
    truncate_first: bool = True,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[bool, str, Dict[str, int]]:
    counts: Dict[str, int] = {
        "app_settings": 0,
        "locations": 0,
        "departments": 0,
        "users": 0,
        "employees": 0,
        "time_entries": 0,
        "audit_log": 0,
    }

    ok_drv, drv_msg = is_postgres_driver_available()
    if not ok_drv:
        return False, drv_msg, counts

    def log(msg: str) -> None:
        if progress_cb:
            progress_cb(msg)

    try:
        sq_conn = sqlite3.connect(sqlite_db_path)
        sq_conn.row_factory = sqlite3.Row
    except Exception as exc:
        return False, f"SQLite-Datenbank konnte nicht geöffnet werden: {exc}", counts

    try:
        pg_conn = _connect_pg(host, port, dbname, user, password, sslmode)
    except Exception as exc:
        sq_conn.close()
        return False, f"PostgreSQL-Verbindung fehlgeschlagen: {exc}", counts

    try:
        with pg_conn.cursor() as cur:
            log("Erstelle Zieltabellen in PostgreSQL (falls nicht vorhanden)...")
            for stmt in [s.strip() for s in PG_SCHEMA_SQL.split(";") if s.strip()]:
                cur.execute(stmt + ";")

            if truncate_first:
                log("Leere Zieltabelle(n) vor dem Import...")
                cur.execute(
                    "TRUNCATE TABLE time_entries, employees, departments, locations, users, app_settings, audit_log RESTART IDENTITY CASCADE;"
                )

            rows = sq_conn.execute("SELECT key, value FROM app_settings").fetchall()
            for r in rows:
                cur.execute(
                    "INSERT INTO app_settings (key, value) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                    (r["key"], r["value"]),
                )
            counts["app_settings"] = len(rows)

            sq_tables = {r[0] for r in sq_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "locations" in sq_tables:
                rows = sq_conn.execute("SELECT id, name, bundesland, sort_order, created_at FROM locations ORDER BY id").fetchall()
                for r in rows:
                    cur.execute(
                        """
                        INSERT INTO locations (id, name, bundesland, sort_order, created_at)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (id) DO UPDATE SET
                            name = EXCLUDED.name, bundesland = EXCLUDED.bundesland,
                            sort_order = EXCLUDED.sort_order, created_at = EXCLUDED.created_at
                        """,
                        (r["id"], r["name"], r["bundesland"], r["sort_order"], r["created_at"]),
                    )
                counts["locations"] = len(rows)

            dept_cols = {c["name"] for c in sq_conn.execute("PRAGMA table_info(departments)").fetchall()}
            has_dept_loc = "location_name" in dept_cols
            rows = sq_conn.execute("SELECT * FROM departments ORDER BY id").fetchall()
            for r in rows:
                d_loc = r["location_name"] if has_dept_loc and r["location_name"] else "Chemnitz"
                cur.execute(
                    """
                    INSERT INTO departments (id, name, location_name, sort_order, created_at)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name, location_name = EXCLUDED.location_name,
                        sort_order = EXCLUDED.sort_order, created_at = EXCLUDED.created_at
                    """,
                    (r["id"], r["name"], d_loc, r["sort_order"], r["created_at"]),
                )
            counts["departments"] = len(rows)

            rows = sq_conn.execute("SELECT id, username, display_name, role, password_hash, is_active, created_at FROM users ORDER BY id").fetchall()
            for r in rows:
                cur.execute(
                    """
                    INSERT INTO users (id, username, display_name, role, password_hash, is_active, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        username = EXCLUDED.username, display_name = EXCLUDED.display_name,
                        role = EXCLUDED.role, password_hash = EXCLUDED.password_hash,
                        is_active = EXCLUDED.is_active, created_at = EXCLUDED.created_at
                    """,
                    (r["id"], r["username"], r["display_name"], r["role"], r["password_hash"], r["is_active"], r["created_at"]),
                )
            counts["users"] = len(rows)

            emp_cols = {c["name"] for c in sq_conn.execute("PRAGMA table_info(employees)").fetchall()}
            has_emp_loc = "location_name" in emp_cols
            rows = sq_conn.execute("SELECT * FROM employees ORDER BY id").fetchall()
            for r in rows:
                e_loc = r["location_name"] if has_emp_loc and r["location_name"] else "Chemnitz"
                cur.execute(
                    """
                    INSERT INTO employees (
                        id, pos_nr, nachname, vorname, wochenstunden,
                        abwesenheitsstunden, default_bereich, location_name, is_active, created_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        pos_nr = EXCLUDED.pos_nr, nachname = EXCLUDED.nachname, vorname = EXCLUDED.vorname,
                        wochenstunden = EXCLUDED.wochenstunden, abwesenheitsstunden = EXCLUDED.abwesenheitsstunden,
                        default_bereich = EXCLUDED.default_bereich, location_name = EXCLUDED.location_name,
                        is_active = EXCLUDED.is_active, created_at = EXCLUDED.created_at
                    """,
                    (
                        r["id"], r["pos_nr"], r["nachname"], r["vorname"],
                        float(r["wochenstunden"]), float(r["abwesenheitsstunden"]),
                        r["default_bereich"], e_loc, r["is_active"], r["created_at"],
                    ),
                )
            counts["employees"] = len(rows)

            te_cols = {c["name"] for c in sq_conn.execute("PRAGMA table_info(time_entries)").fetchall()}
            has_note = "note" in te_cols
            has_clar = "needs_clarification" in te_cols
            rows = sq_conn.execute("SELECT * FROM time_entries ORDER BY id").fetchall()
            for r in rows:
                note_v = (r["note"] or "") if has_note else ""
                clar_v = int(r["needs_clarification"] or 0) if has_clar else 0
                cur.execute(
                    """
                    INSERT INTO time_entries (
                        id, employee_id, work_date, bereich, entry_type,
                        kommen, gehen, pause_min, absence_type, net_minutes,
                        note, is_modified, needs_clarification, created_at, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        employee_id = EXCLUDED.employee_id, work_date = EXCLUDED.work_date,
                        bereich = EXCLUDED.bereich, entry_type = EXCLUDED.entry_type,
                        kommen = EXCLUDED.kommen, gehen = EXCLUDED.gehen, pause_min = EXCLUDED.pause_min,
                        absence_type = EXCLUDED.absence_type, net_minutes = EXCLUDED.net_minutes,
                        note = EXCLUDED.note, is_modified = EXCLUDED.is_modified,
                        needs_clarification = EXCLUDED.needs_clarification,
                        created_at = EXCLUDED.created_at, updated_at = EXCLUDED.updated_at
                    """,
                    (
                        r["id"], r["employee_id"], r["work_date"], r["bereich"], r["entry_type"],
                        r["kommen"] or "", r["gehen"] or "", int(r["pause_min"] or 0),
                        r["absence_type"] or "", int(r["net_minutes"] or 0),
                        note_v, int(r["is_modified"] or 0), clar_v,
                        r["created_at"], r["updated_at"],
                    ),
                )
            counts["time_entries"] = len(rows)

            rows = sq_conn.execute("SELECT * FROM audit_log ORDER BY id").fetchall()
            for r in rows:
                cur.execute(
                    """
                    INSERT INTO audit_log (
                        id, timestamp, username, action, entity_type, entity_id,
                        target_label, diff_summary, before_json, after_json
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        timestamp = EXCLUDED.timestamp, username = EXCLUDED.username,
                        action = EXCLUDED.action, entity_type = EXCLUDED.entity_type,
                        entity_id = EXCLUDED.entity_id, target_label = EXCLUDED.target_label,
                        diff_summary = EXCLUDED.diff_summary, before_json = EXCLUDED.before_json,
                        after_json = EXCLUDED.after_json
                    """,
                    (
                        r["id"], r["timestamp"], r["username"], r["action"],
                        r["entity_type"], r["entity_id"], r["target_label"],
                        r["diff_summary"], r["before_json"] or "", r["after_json"] or "",
                    ),
                )
            counts["audit_log"] = len(rows)

            for tbl in ("locations", "departments", "users", "employees", "time_entries", "audit_log"):
                cur.execute(
                    f"SELECT setval(pg_get_serial_sequence(%s, 'id'), COALESCE((SELECT MAX(id) FROM {tbl}), 1), true);",
                    (tbl,),
                )

        pg_conn.commit()
        log("Migration erfolgreich abgeschlossen!")
        summary = (
            "SQLite -> PostgreSQL Migration erfolgreich:\n"
            f"• Standorte: {counts['locations']}\n"
            f"• Mitarbeiter: {counts['employees']}\n"
            f"• Zeitbuchungen: {counts['time_entries']}\n"
            f"• Bereiche: {counts['departments']}\n"
            f"• Benutzer: {counts['users']}\n"
            f"• Audit-Log: {counts['audit_log']}"
        )
        return True, summary, counts
    except Exception as exc:
        pg_conn.rollback()
        return False, f"Migration abgebrochen (Rollback ausgeführt): {exc}", counts
    finally:
        pg_conn.close()
        sq_conn.close()
