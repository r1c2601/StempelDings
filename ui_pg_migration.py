from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from pg_migration import is_postgres_driver_available, migrate_sqlite_to_postgres, test_postgres_connection


class PostgresMigrationDialog(QDialog):
    def __init__(self, sqlite_db_path: str, actor_username: str, parent=None):
        super().__init__(parent)
        self.sqlite_db_path = sqlite_db_path
        self.actor_username = actor_username
        self.migration_succeeded = False
        self.last_summary = ""

        self.setWindowTitle("SQLite nach PostgreSQL migrieren")
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)

        src_lbl = QLabel(f"<b>Quelle (SQLite):</b> {self.sqlite_db_path}")
        src_lbl.setWordWrap(True)
        layout.addWidget(src_lbl)

        drv_ok, drv_msg = is_postgres_driver_available()
        drv_badge = QLabel(drv_msg)
        drv_badge.setWordWrap(True)
        if drv_ok:
            drv_badge.setStyleSheet(
                "background: #DCFCE7; color: #166534; padding: 6px 10px; border-radius: 6px; font-weight: 600;"
            )
        else:
            drv_badge.setStyleSheet(
                "background: #FEF3C7; color: #92400E; padding: 6px 10px; border-radius: 6px; font-weight: 600;"
            )
        layout.addWidget(drv_badge)

        form = QFormLayout()
        self.host_edit = QLineEdit("localhost")
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(5432)

        self.db_edit = QLineEdit("zeiterfassung")
        self.user_edit = QLineEdit("postgres")
        self.pass_edit = QLineEdit("")
        self.pass_edit.setEchoMode(QLineEdit.Password)

        self.ssl_cb = QComboBox()
        self.ssl_cb.addItems(["prefer", "disable", "require"])

        self.truncate_chk = QCheckBox("Vorhandene Daten in den PostgreSQL-Tabellen vorher leeren (TRUNCATE)")
        self.truncate_chk.setChecked(True)

        form.addRow("PostgreSQL Host / IP:", self.host_edit)
        form.addRow("Port:", self.port_spin)
        form.addRow("Datenbankname:", self.db_edit)
        form.addRow("Benutzer:", self.user_edit)
        form.addRow("Passwort:", self.pass_edit)
        form.addRow("SSL-Modus:", self.ssl_cb)
        form.addRow("", self.truncate_chk)
        layout.addLayout(form)

        btn_row = QHBoxLayout()
        self.test_btn = QPushButton("Verbindung testen")
        self.test_btn.clicked.connect(self._on_test)
        btn_row.addWidget(self.test_btn)

        self.migrate_btn = QPushButton("Migration jetzt starten")
        self.migrate_btn.setEnabled(drv_ok)
        self.migrate_btn.clicked.connect(self._on_migrate)
        btn_row.addWidget(self.migrate_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(150)
        self.log_box.setPlaceholderText("Migrations-Protokoll...")
        layout.addWidget(self.log_box)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText("Schließen")
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    def _append_log(self, text: str) -> None:
        self.log_box.appendPlainText(text)

    def _on_test(self) -> None:
        self.log_box.clear()
        self._append_log("Teste Verbindung zu PostgreSQL...")
        ok, msg = test_postgres_connection(
            self.host_edit.text(),
            self.port_spin.value(),
            self.db_edit.text(),
            self.user_edit.text(),
            self.pass_edit.text(),
            self.ssl_cb.currentText(),
        )
        self._append_log(msg)
        if ok:
            QMessageBox.information(self, "Verbindung OK", msg)
        else:
            QMessageBox.warning(self, "Verbindungsfehler", msg)

    def _on_migrate(self) -> None:
        if not self.db_edit.text().strip() or not self.host_edit.text().strip():
            QMessageBox.warning(self, "Eingabe fehlt", "Bitte Host und Datenbankname angeben.")
            return

        if self.truncate_chk.isChecked():
            ans = QMessageBox.question(
                self,
                "Zieltabelle(n) leeren?",
                "Sollen vorhandene Datensätze in den Zieltabellen der PostgreSQL-Datenbank vor dem Import geleert werden?",
            )
            if ans != QMessageBox.Yes:
                return

        self.log_box.clear()
        self.migrate_btn.setEnabled(False)
        try:
            ok, msg, _ = migrate_sqlite_to_postgres(
                sqlite_db_path=self.sqlite_db_path,
                host=self.host_edit.text(),
                port=self.port_spin.value(),
                dbname=self.db_edit.text(),
                user=self.user_edit.text(),
                password=self.pass_edit.text(),
                sslmode=self.ssl_cb.currentText(),
                truncate_first=self.truncate_chk.isChecked(),
                progress_cb=self._append_log,
            )
            if ok:
                self.migration_succeeded = True
                self.last_summary = " | ".join(msg.splitlines())
                QMessageBox.information(self, "Migration erfolgreich", msg)
            else:
                QMessageBox.critical(self, "Migration fehlgeschlagen", msg)
        finally:
            self.migrate_btn.setEnabled(True)
