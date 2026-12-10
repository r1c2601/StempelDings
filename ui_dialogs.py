import time
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
)

from config import ABWESENHEITS_TYPEN, AUTH_SESSION_TIMEOUT_SECONDS
from database import DatabaseRepository


class AuthSessionManager:
    def __init__(self, repo: DatabaseRepository):
        self.repo = repo
        self.current_user: Optional[Dict[str, Any]] = None
        self.authenticated_at: float = 0.0

    def is_valid(self, require_admin: bool = False) -> bool:
        if not self.current_user:
            return False
        if (time.time() - self.authenticated_at) > AUTH_SESSION_TIMEOUT_SECONDS:
            self.current_user = None
            return False
        if require_admin and self.current_user.get("role") != "admin":
            return False
        return True

    def logout(self) -> None:
        self.current_user = None
        self.authenticated_at = 0.0

    def require_auth(
        self, parent, reason_text: str, require_admin: bool = False
    ) -> Optional[Dict[str, Any]]:
        if self.is_valid(require_admin=require_admin):
            self.authenticated_at = time.time()
            return self.current_user

        dlg = LoginDialog(
            self.repo,
            reason_text=reason_text,
            require_admin=require_admin,
            parent=parent,
        )
        if dlg.exec() == QDialog.Accepted and dlg.authenticated_user:
            self.current_user = dlg.authenticated_user
            self.authenticated_at = time.time()
            return self.current_user
        return None


class LoginDialog(QDialog):
    def __init__(
        self,
        repo: DatabaseRepository,
        reason_text: str,
        require_admin: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.repo = repo
        self.require_admin = require_admin
        self.authenticated_user: Optional[Dict[str, Any]] = None

        self.setWindowTitle("Anmeldung erforderlich" if not require_admin else "Administrator-Anmeldung")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        info = QLabel(reason_text)
        info.setWordWrap(True)
        info.setStyleSheet("color: #334155; margin-bottom: 8px;")
        layout.addWidget(info)

        if require_admin:
            badge = QLabel("Erforderliche Rolle: Administrator")
            badge.setStyleSheet(
                "background: #FEF3C7; color: #92400E; padding: 6px 10px; border-radius: 6px; font-weight: bold;"
            )
            layout.addWidget(badge)

        form = QFormLayout()
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("z. B. admin")
        self.pass_input = QLineEdit()
        self.pass_input.setEchoMode(QLineEdit.Password)
        self.pass_input.setPlaceholderText("Passwort eingeben")
        form.addRow("Benutzername:", self.user_input)
        form.addRow("Passwort:", self.pass_input)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Anmelden")
        buttons.button(QDialogButtonBox.Cancel).setText("Abbrechen")
        buttons.accepted.connect(self._try_login)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.pass_input.returnPressed.connect(self._try_login)

    def _try_login(self) -> None:
        user = self.repo.authenticate_user(self.user_input.text(), self.pass_input.text())
        if not user:
            QMessageBox.warning(self, "Fehlgeschlagen", "Benutzername oder Passwort ist falsch.")
            self.pass_input.clear()
            self.pass_input.setFocus()
            return
        if self.require_admin and user["role"] != "admin":
            QMessageBox.warning(
                self,
                "Keine Berechtigung",
                "Diese Aktion darf nur von einem Administrator ausgeführt werden.",
            )
            return
        self.authenticated_user = user
        self.accept()


class BulkShiftDialog(QDialog):
    def __init__(
        self,
        count: int,
        bereiche: List[str],
        default_bereich: str = "",
        default_kommen: str = "06:00",
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle(f"Dienst eintragen ({count} Mitarbeiter)")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        lbl = QLabel(
            f"Neuer Dienst für <b>{count} ausgewählte Mitarbeiter</b>.<br>"
            "<i>Mehrere Dienste oder Bereichswechsel am selben Tag sind problemlos möglich.</i>"
        )
        lbl.setWordWrap(True)
        layout.addWidget(lbl)

        form = QFormLayout()
        self.bereich_cb = QComboBox()
        self.bereich_cb.addItems(bereiche)
        if default_bereich in bereiche:
            self.bereich_cb.setCurrentText(default_bereich)

        self.kommen_edit = QLineEdit(default_kommen)
        self.kommen_edit.setPlaceholderText("HH:MM")

        self.gehen_edit = QLineEdit("")
        self.gehen_edit.setPlaceholderText("Optional HH:MM (leer = offener Dienst)")

        self.pause_spin = QSpinBox()
        self.pause_spin.setRange(0, 240)
        self.pause_spin.setSingleStep(5)
        self.pause_spin.setSuffix(" Min")

        self.note_edit = QLineEdit("")
        self.note_edit.setPlaceholderText("Optional (z. B. Einspringer, Sonderfahrt)")

        form.addRow("Bereich / Art:", self.bereich_cb)
        form.addRow("Kommen:", self.kommen_edit)
        form.addRow("Gehen (optional):", self.gehen_edit)
        form.addRow("Pause:", self.pause_spin)
        form.addRow("Notiz (optional):", self.note_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Einstempeln")
        buttons.button(QDialogButtonBox.Cancel).setText("Abbrechen")
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _validate_time(self, txt: str) -> bool:
        parts = txt.strip().split(":")
        if len(parts) != 2:
            return False
        try:
            h, m = int(parts[0]), int(parts[1])
            return 0 <= h <= 23 and 0 <= m <= 59
        except ValueError:
            return False

    def _validate_and_accept(self) -> None:
        if not self._validate_time(self.kommen_edit.text()):
            QMessageBox.warning(self, "Ungültige Zeit", "Bitte 'Kommen' im Format HH:MM eingeben (z. B. 06:30).")
            return
        if self.gehen_edit.text().strip() and not self._validate_time(self.gehen_edit.text()):
            QMessageBox.warning(self, "Ungültige Zeit", "Bitte 'Gehen' im Format HH:MM eingeben oder leer lassen.")
            return
        self.accept()


class BulkClockOutDialog(QDialog):
    def __init__(self, count: int, default_gehen: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Offene Dienste ausstempeln ({count} Mitarbeiter)")
        self.setMinimumWidth(340)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Offene Dienste für <b>{count} ausgewählte Mitarbeiter</b> abschließen:"))

        form = QFormLayout()
        self.gehen_edit = QLineEdit(default_gehen)
        self.pause_spin = QSpinBox()
        self.pause_spin.setRange(0, 240)
        self.pause_spin.setSingleStep(5)
        self.pause_spin.setSuffix(" Min")

        form.addRow("Gehen-Zeit:", self.gehen_edit)
        form.addRow("Pause:", self.pause_spin)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Ausstempeln")
        buttons.button(QDialogButtonBox.Cancel).setText("Abbrechen")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class BulkAbsenceDialog(QDialog):
    def __init__(self, count: int, default_date: QDate, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Abwesenheit eintragen ({count} Mitarbeiter)")
        self.setMinimumWidth(390)

        layout = QVBoxLayout(self)
        info = QLabel(
            f"Abwesenheit für <b>{count} ausgewählte Mitarbeiter</b> eintragen.<br>"
            "<i>Für einen Zeitraum (z. B. AU / Urlaub) einfach Von- und Bis-Datum wählen. "
            "Bereits gemeldete Tage (z. B. telefonische Erstmeldung) werden automatisch aktualisiert statt verdoppelt.</i>"
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()
        self.type_cb = QComboBox()
        self.type_cb.addItems(ABWESENHEITS_TYPEN)

        self.date_from = QDateEdit(default_date)
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("dd.MM.yyyy")

        self.date_to = QDateEdit(default_date)
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("dd.MM.yyyy")

        self.skip_weekends_chk = QCheckBox("Wochenenden (Sa/So) überspringen")
        self.skip_weekends_chk.setChecked(True)

        self.note_edit = QLineEdit("")
        self.note_edit.setPlaceholderText("Optional (z. B. Tel. Meldung 05:30 / AU liegt vor)")

        form.addRow("Abwesenheitsart:", self.type_cb)
        form.addRow("Von Datum:", self.date_from)
        form.addRow("Bis Datum:", self.date_to)
        form.addRow("", self.skip_weekends_chk)
        form.addRow("Notiz (optional):", self.note_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Eintragen")
        buttons.button(QDialogButtonBox.Cancel).setText("Abbrechen")
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _validate_and_accept(self) -> None:
        if self.date_to.date() < self.date_from.date():
            QMessageBox.warning(self, "Ungültiger Zeitraum", "Das 'Bis'-Datum darf nicht vor dem 'Von'-Datum liegen.")
            return
        self.accept()


class EditEntryDialog(QDialog):
    def __init__(self, entry: Dict[str, Any], bereiche: List[str], parent=None):
        super().__init__(parent)
        self.entry = entry
        self.setWindowTitle(
            f"Datensatz korrigieren – {entry['pos_nr']} {entry['nachname']}, {entry['vorname']}"
        )
        self.setMinimumWidth(410)

        layout = QVBoxLayout(self)
        warn = QLabel(
            "Hinweis: Diese Änderung wird mit Vorher/Nachher-Werten im Änderungsprotokoll gespeichert "
            "und in der Monatsübersicht gelb markiert."
        )
        warn.setWordWrap(True)
        warn.setStyleSheet("background: #FEF9C3; color: #854D0E; padding: 8px; border-radius: 6px;")
        layout.addWidget(warn)

        form = QFormLayout()
        self.type_cb = QComboBox()
        self.type_cb.addItem("Dienst / Schicht", "SHIFT")
        self.type_cb.addItem("Abwesenheit", "ABSENCE")
        idx = self.type_cb.findData(entry["entry_type"])
        if idx >= 0:
            self.type_cb.setCurrentIndex(idx)

        self.bereich_cb = QComboBox()
        all_opts = list(bereiche)
        if entry["bereich"] not in all_opts:
            all_opts.append(entry["bereich"])
        self.bereich_cb.addItems(all_opts)
        self.bereich_cb.setCurrentText(entry["bereich"])

        self.kommen_edit = QLineEdit(entry.get("kommen") or "")
        self.gehen_edit = QLineEdit(entry.get("gehen") or "")
        self.pause_spin = QSpinBox()
        self.pause_spin.setRange(0, 240)
        self.pause_spin.setSingleStep(5)
        self.pause_spin.setValue(int(entry.get("pause_min") or 0))
        self.pause_spin.setSuffix(" Min")

        self.absence_cb = QComboBox()
        self.absence_cb.addItems(ABWESENHEITS_TYPEN)
        if entry.get("absence_type") in ABWESENHEITS_TYPEN:
            self.absence_cb.setCurrentText(entry["absence_type"])

        self.note_edit = QLineEdit(entry.get("note") or "")
        self.note_edit.setPlaceholderText("Optional (z. B. AU liegt vor, Korrekturgrund)")

        form.addRow("Buchungstyp:", self.type_cb)
        form.addRow("Bereich / Art:", self.bereich_cb)
        form.addRow("Kommen:", self.kommen_edit)
        form.addRow("Gehen:", self.gehen_edit)
        form.addRow("Pause:", self.pause_spin)
        form.addRow("Abwesenheit:", self.absence_cb)
        form.addRow("Notiz:", self.note_edit)
        layout.addLayout(form)

        self.type_cb.currentIndexChanged.connect(self._toggle_fields)
        self._toggle_fields()

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Änderung speichern")
        buttons.button(QDialogButtonBox.Cancel).setText("Abbrechen")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _toggle_fields(self) -> None:
        is_shift = self.type_cb.currentData() == "SHIFT"
        self.kommen_edit.setEnabled(is_shift)
        self.gehen_edit.setEnabled(is_shift)
        self.pause_spin.setEnabled(is_shift)
        self.absence_cb.setEnabled(not is_shift)


class EmployeeDialog(QDialog):
    def __init__(self, bereiche: List[str], emp: Optional[Dict[str, Any]] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Mitarbeiter bearbeiten" if emp else "Neuen Mitarbeiter anlegen")
        self.setMinimumWidth(360)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.pos_edit = QLineEdit(emp["pos_nr"] if emp else "")
        self.nachname_edit = QLineEdit(emp["nachname"] if emp else "")
        self.vorname_edit = QLineEdit(emp["vorname"] if emp else "")

        self.wstd_spin = QDoubleSpinBox()
        self.wstd_spin.setRange(0, 80)
        self.wstd_spin.setDecimals(2)
        self.wstd_spin.setValue(float(emp["wochenstunden"]) if emp else 40.0)

        self.astd_spin = QDoubleSpinBox()
        self.astd_spin.setRange(0, 24)
        self.astd_spin.setDecimals(2)
        self.astd_spin.setValue(float(emp["abwesenheitsstunden"]) if emp else 8.0)

        self.bereich_cb = QComboBox()
        opts = list(bereiche)
        if emp and emp["default_bereich"] not in opts:
            opts.append(emp["default_bereich"])
        self.bereich_cb.addItems(opts)
        if emp:
            self.bereich_cb.setCurrentText(emp["default_bereich"])

        form.addRow("Personal-Nr. (Pos):", self.pos_edit)
        form.addRow("Nachname:", self.nachname_edit)
        form.addRow("Vorname:", self.vorname_edit)
        form.addRow("Wochenstunden:", self.wstd_spin)
        form.addRow("Abwesenheitsstunden:", self.astd_spin)
        form.addRow("Standard-Bereich / Art:", self.bereich_cb)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Speichern")
        buttons.button(QDialogButtonBox.Cancel).setText("Abbrechen")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
