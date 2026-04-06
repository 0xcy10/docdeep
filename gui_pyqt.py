from __future__ import annotations

import json
import logging
import os
import sys
import threading
from pathlib import Path

from adapters.diagnostics import collect_engine_status
from app import create_app
from app.config import Config
from app.models import ScanResult
from core.exceptions import ScanCancelledError
from core.logging_config import configure_logging
from services.result_repository import get_recent_scans, get_scan_stats, save_scan_result, to_recent_file_rows
from services.scan_service import ScanService
from app.utils.files import is_allowed_extension

try:
    from PyQt6.QtCore import QLoggingCategory, QThread, Qt, pyqtSignal
    from PyQt6.QtGui import QColor, QKeySequence, QPixmap, QShortcut
    from PyQt6.QtWidgets import (
        QAbstractItemView,
        QApplication,
        QFileDialog,
        QFrame,
        QGridLayout,
        QHeaderView,
        QHBoxLayout,
        QLabel,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QProgressBar,
        QStackedWidget,
        QTableWidget,
        QTableWidgetItem,
        QTextEdit,
        QVBoxLayout,
        QWidget,
)
except Exception as exc:  # pragma: no cover
    raise SystemExit(
        "PyQt6 is required for GUI mode. Install with: pip install PyQt6\n"
        f"Import error: {exc}"
    )


logger = logging.getLogger(__name__)


class ScanWorker(QThread):
    done = pyqtSignal(dict, int)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal(str)
    progress = pyqtSignal(int, str)

    def __init__(self, file_path: Path):
        super().__init__()
        self.file_path = file_path
        self.cancel_event = threading.Event()

    def run(self) -> None:
        try:
            app = create_app()
            with app.app_context():
                service = ScanService(app.config)
                report_bundle = service.run_scan(
                    self.file_path,
                    self.file_path.name,
                    progress_cb=self._emit_progress,
                    cancel_event=self.cancel_event,
                )
                report = report_bundle["report"]
                row = save_scan_result(report_bundle, report)
                self.progress.emit(100, "Completed")
                self.done.emit(report, row.id)
        except ScanCancelledError as exc:
            self.cancelled.emit(str(exc))
        except Exception as exc:
            logger.exception("Desktop scan failed for %s", self.file_path)
            self.failed.emit(str(exc))

    def _emit_progress(self, pct: int, msg: str) -> None:
        self.progress.emit(pct, msg)

    def cancel(self) -> None:
        self.cancel_event.set()


class SummaryTile(QFrame):
    def __init__(self, title: str, value: str = "-"):
        super().__init__()
        self.setObjectName("SummaryTile")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("TileTitle")
        self.value_label = QLabel(value)
        self.value_label.setObjectName("TileValue")

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class UtilityPill(QLabel):
    def __init__(self, text: str):
        super().__init__(text)
        self.setObjectName("UtilityPill")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(42, 42)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{Config.APP_NAME} v{Config.APP_VERSION} | Desktop Analyzer")
        self.resize(1440, 900)
        self.setMinimumSize(1260, 780)

        self.app = create_app()
        self.selected_file: Path | None = None
        self.worker: ScanWorker | None = None
        self.last_report: dict | None = None
        self.last_scan_record: dict | None = None

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)

        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_sidebar())
        outer.addWidget(self._build_dashboard(), 1)
        self._apply_theme()
        self._install_shortcuts()
        self._activate_nav("Dashboard")

    def _build_sidebar(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("Sidebar")
        panel.setFixedWidth(240)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        brand = QFrame()
        brand.setObjectName("BrandWrap")
        brand_layout = QHBoxLayout(brand)
        brand_layout.setContentsMargins(10, 10, 10, 10)
        brand_layout.setSpacing(12)

        self.logo_mark = QLabel()
        self.logo_mark.setObjectName("BrandIcon")
        self.logo_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_mark.setFixedSize(42, 42)
        logo_path = Path(__file__).parent / "app" / "static" / "favicon.svg"
        pixmap = QPixmap(str(logo_path))
        if not pixmap.isNull():
            self.logo_mark.setPixmap(
                pixmap.scaled(24, 24, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
        else:
            self.logo_mark.setText("DD")

        brand_text = QVBoxLayout()
        brand_text.setSpacing(2)
        brand_title = QLabel("Dashboard")
        brand_title.setObjectName("BrandTitle")
        brand_subtitle = QLabel(f"Powered by Shellax • v{Config.APP_VERSION}")
        brand_subtitle.setObjectName("BrandSubtitle")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_subtitle)

        brand_layout.addWidget(self.logo_mark)
        brand_layout.addLayout(brand_text, 1)
        layout.addWidget(brand)

        self.nav_buttons: dict[str, QPushButton] = {}
        for label in ("Dashboard", "Scan File", "Reports", "Settings"):
            button = self._nav_item(label)
            self.nav_buttons[label] = button
            layout.addWidget(button)

        self.nav_buttons["Dashboard"].clicked.connect(lambda: self._activate_nav("Dashboard"))
        self.nav_buttons["Scan File"].clicked.connect(lambda: self._activate_nav("Scan File"))
        self.nav_buttons["Reports"].clicked.connect(lambda: self._activate_nav("Reports"))
        self.nav_buttons["Settings"].clicked.connect(lambda: self._activate_nav("Settings"))

        layout.addStretch()

        footer = QFrame()
        footer.setObjectName("SidebarCard")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(14, 14, 14, 14)
        footer_layout.setSpacing(6)
        foot_kicker = QLabel("OPERATIONS")
        foot_kicker.setObjectName("Eyebrow")
        foot_title = QLabel("Scan files locally and review the results.")
        foot_title.setObjectName("SidebarTitle")
        foot_title.setWordWrap(True)
        foot_sub = QLabel("Desktop view for scanning files and reviewing results.")
        foot_sub.setObjectName("MutedText")
        foot_sub.setWordWrap(True)
        footer_layout.addWidget(foot_kicker)
        footer_layout.addWidget(foot_title)
        footer_layout.addWidget(foot_sub)
        layout.addWidget(footer)
        return panel

    def _nav_item(self, label: str) -> QPushButton:
        item = QPushButton(f"{label[:2].upper()}  {label}")
        item.setObjectName("NavButton")
        item.setCheckable(True)
        item.setCursor(Qt.CursorShape.PointingHandCursor)
        item.setMinimumHeight(50)
        return item

    def _build_dashboard(self) -> QWidget:
        wrap = QWidget()
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(18, 14, 18, 18)
        layout.setSpacing(14)
        layout.addWidget(self._build_header())
        self.scan_panel = self._build_left_panel()
        self.report_panel = self._build_right_panel()
        self.content_stack = QStackedWidget()
        self.page_dashboard = self._build_dashboard_page()
        self.page_scan = self._build_scan_page()
        self.page_reports = self._build_reports_page()
        self.page_settings = self._build_settings_page()
        self.content_stack.addWidget(self.page_dashboard)
        self.content_stack.addWidget(self.page_scan)
        self.content_stack.addWidget(self.page_reports)
        self.content_stack.addWidget(self.page_settings)
        layout.addWidget(self.content_stack, 1)
        return wrap

    def _build_dashboard_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(self._build_hero())

        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self._build_dashboard_summary_card(), 5)
        body.addWidget(self._build_dashboard_actions_card(), 8)
        layout.addLayout(body, 1)
        return page

    def _build_scan_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        hero = QFrame()
        hero.setObjectName("HeroPanel")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(20, 18, 20, 18)
        hero_layout.setSpacing(8)
        kicker = QLabel("Quick Scan")
        kicker.setObjectName("Eyebrow")
        title = QLabel("Run a scan from the desktop app.")
        title.setObjectName("HeroTitle")
        title.setWordWrap(True)
        note = QLabel("Use this page to choose a file, start the scan, and follow the log.")
        note.setObjectName("MutedText")
        note.setWordWrap(True)
        hero_layout.addWidget(kicker)
        hero_layout.addWidget(title)
        hero_layout.addWidget(note)
        layout.addWidget(hero)
        layout.addWidget(self.scan_panel, 1)
        return page

    def _build_reports_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        hero = QFrame()
        hero.setObjectName("HeroPanel")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(20, 18, 20, 18)
        hero_layout.setSpacing(8)
        kicker = QLabel("Reports")
        kicker.setObjectName("Eyebrow")
        title = QLabel("Review findings, score, and saved report data.")
        title.setObjectName("HeroTitle")
        title.setWordWrap(True)
        note = QLabel("This page shows the report details from the most recent scan.")
        note.setObjectName("MutedText")
        note.setWordWrap(True)
        hero_layout.addWidget(kicker)
        hero_layout.addWidget(title)
        hero_layout.addWidget(note)
        layout.addWidget(hero)
        layout.addWidget(self.report_panel, 1)
        return page

    def _build_dashboard_summary_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)
        title = QLabel("Overview")
        title.setObjectName("SectionLabel")
        layout.addWidget(title)

        overview = QLabel(
            "Use the sidebar to move between scanning, reports, and settings. "
            "This page is a simple summary of recent activity."
        )
        overview.setObjectName("MutedText")
        overview.setWordWrap(True)
        layout.addWidget(overview)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        self.dashboard_cases = SummaryTile("Recent scans", "0")
        self.dashboard_avg = SummaryTile("Average score", "0")
        self.dashboard_high = SummaryTile("High risk", "0")
        self.dashboard_watch = SummaryTile("Suspicious", "0")
        for idx, tile in enumerate((self.dashboard_cases, self.dashboard_avg, self.dashboard_high, self.dashboard_watch)):
            grid.addWidget(tile, idx // 2, idx % 2)
        layout.addLayout(grid)

        last_label = QLabel("Last Scan Result")
        last_label.setObjectName("SectionLabel")
        layout.addWidget(last_label)
        self.last_result_box = QTextEdit()
        self.last_result_box.setReadOnly(True)
        self.last_result_box.setMaximumHeight(130)
        self.last_result_box.setPlainText("No completed scan yet.")
        layout.addWidget(self.last_result_box)

        recent_label = QLabel("Recent Files")
        recent_label.setObjectName("SectionLabel")
        layout.addWidget(recent_label)
        self.recent_files_list = QListWidget()
        self.recent_files_list.itemActivated.connect(self._open_recent_scan)
        layout.addWidget(self.recent_files_list, 1)
        layout.addStretch()
        return card

    def _build_dashboard_actions_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)
        title = QLabel("Shortcuts")
        title.setObjectName("SectionLabel")
        layout.addWidget(title)

        for label, handler in (
            ("[O] Open File", self.pick_file),
            ("[R] Run Scan", self.scan_file),
            ("[P] Open Reports", lambda: self._activate_nav("Reports")),
            ("[S] Open Settings", lambda: self._activate_nav("Settings")),
        ):
            button = QPushButton(label)
            button.setObjectName("ShortcutButton")
            button.clicked.connect(handler)
            layout.addWidget(button)

        diagnostics_label = QLabel("Engine Status")
        diagnostics_label.setObjectName("SectionLabel")
        layout.addWidget(diagnostics_label)
        self.dashboard_status_box = QTextEdit()
        self.dashboard_status_box.setReadOnly(True)
        self.dashboard_status_box.setPlaceholderText("Runtime diagnostics will appear here.")
        layout.addWidget(self.dashboard_status_box, 1)
        return card

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        hero = QFrame()
        hero.setObjectName("HeroPanel")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(20, 18, 20, 18)
        hero_layout.setSpacing(8)
        kicker = QLabel("Engine Availability")
        kicker.setObjectName("Eyebrow")
        title = QLabel("Check which local tools and settings are available.")
        title.setObjectName("HeroTitle")
        title.setWordWrap(True)
        note = QLabel("This page is read-only and helps you see what the app can access on this machine.")
        note.setObjectName("MutedText")
        note.setWordWrap(True)
        hero_layout.addWidget(kicker)
        hero_layout.addWidget(title)
        hero_layout.addWidget(note)
        layout.addWidget(hero)

        self.settings_card = QFrame()
        self.settings_card.setObjectName("Card")
        settings_layout = QVBoxLayout(self.settings_card)
        settings_layout.setContentsMargins(20, 20, 20, 20)
        settings_layout.setSpacing(10)
        settings_label = QLabel("Runtime Summary")
        settings_label.setObjectName("SectionLabel")
        self.settings_box = QTextEdit()
        self.settings_box.setReadOnly(True)
        self.settings_box.setPlaceholderText("Configuration and engine status will appear here.")
        settings_layout.addWidget(settings_label)
        settings_layout.addWidget(self.settings_box, 1)
        layout.addWidget(self.settings_card, 1)
        return page

    def _build_header(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("TopBar")
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(10)

        title_wrap = QVBoxLayout()
        title_wrap.setSpacing(3)
        subtitle = QLabel("DocDeep")
        subtitle.setObjectName("TopbarSub")
        title = QLabel("Document Scanner")
        title.setObjectName("AppTitle")
        title_wrap.addWidget(subtitle)
        title_wrap.addWidget(title)

        layout.addLayout(title_wrap)
        layout.addStretch()
        layout.addWidget(UtilityPill("Q"))
        layout.addWidget(UtilityPill("A"))
        layout.addWidget(UtilityPill("L"))

        self.badge = QLabel("LOCAL ENGINES ONLY")
        self.badge.setObjectName("StatusBadge")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setProperty("state", "idle")
        layout.addWidget(self.badge)
        return panel

    def _build_hero(self) -> QWidget:
        wrap = QWidget()
        layout = QHBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        hero = QFrame()
        hero.setObjectName("HeroPanel")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(20, 18, 20, 18)
        hero_layout.setSpacing(12)

        eyebrow = QLabel("Overview")
        eyebrow.setObjectName("Eyebrow")
        title = QLabel("Scan suspicious PDF and Office files locally.")
        title.setObjectName("HeroTitle")
        title.setWordWrap(True)
        subline = QLabel("This page shows recent scan stats and gives you a quick place to jump into the rest of the app.")
        subline.setObjectName("MutedText")
        subline.setWordWrap(True)

        hero_layout.addWidget(eyebrow)
        hero_layout.addWidget(title)
        hero_layout.addWidget(subline)

        stats = QGridLayout()
        stats.setHorizontalSpacing(10)
        stats.setVerticalSpacing(10)
        self.hero_recent = SummaryTile("Recent scans", "0")
        self.hero_score = SummaryTile("Average score", "0")
        self.hero_high = SummaryTile("High risk", "0")
        self.hero_suspicious = SummaryTile("Suspicious", "0")
        for idx, tile in enumerate((self.hero_recent, self.hero_score, self.hero_high, self.hero_suspicious)):
            stats.addWidget(tile, 0, idx)
        hero_layout.addLayout(stats)

        score = QFrame()
        score.setObjectName("ScorePanel")
        score_layout = QVBoxLayout(score)
        score_layout.setContentsMargins(18, 18, 18, 18)
        score_layout.setSpacing(10)
        score_kicker = QLabel("Score")
        score_kicker.setObjectName("Eyebrow")
        self.score_label = QLabel("0")
        self.score_label.setObjectName("HeroScoreValue")
        self.score_state = QLabel("IDLE")
        self.score_state.setObjectName("HeroScoreState")
        self.score_meta = QLabel("Awaiting scan results")
        self.score_meta.setObjectName("MutedText")
        self.score_meta.setWordWrap(True)
        score_layout.addWidget(score_kicker)
        score_layout.addStretch()
        score_layout.addWidget(self.score_state, 0, Qt.AlignmentFlag.AlignHCenter)
        score_layout.addWidget(self.score_label, 0, Qt.AlignmentFlag.AlignHCenter)
        score_layout.addWidget(self.score_meta, 0, Qt.AlignmentFlag.AlignHCenter)
        score_layout.addStretch()

        layout.addWidget(hero, 5)
        layout.addWidget(score, 2)
        return wrap

    def _build_left_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("Card")
        panel.setMinimumWidth(400)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        self.file_label = QLabel("No file selected")
        self.file_label.setObjectName("PathLabel")
        self.file_label.setWordWrap(True)
        self.file_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.pick_button = QPushButton("Select Document")
        self.scan_button = QPushButton("Run Deep Scan")
        self.scan_button.setObjectName("PrimaryButton")
        self.scan_button.setEnabled(False)
        self.cancel_button = QPushButton("Cancel Scan")
        self.cancel_button.setEnabled(False)
        self.export_button = QPushButton("Export Last Report JSON")
        self.export_button.setEnabled(False)
        self.pick_button.setMinimumHeight(42)
        self.scan_button.setMinimumHeight(42)
        self.cancel_button.setMinimumHeight(42)
        self.export_button.setMinimumHeight(42)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.progress.setFormat("Idle")
        self.progress.setMinimumHeight(24)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setPlaceholderText("Scan activity and key reasons appear here...")

        target_label = QLabel("Scan File")
        target_label.setObjectName("SectionLabel")
        layout.addWidget(target_label)
        layout.addWidget(self.file_label)
        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        action_row.addWidget(self.pick_button)
        action_row.addWidget(self.scan_button)
        action_row.addWidget(self.cancel_button)
        layout.addLayout(action_row)
        layout.addWidget(self.export_button)
        layout.addWidget(self.progress)
        log_label = QLabel("Analyst Log")
        log_label.setObjectName("SectionLabel")
        layout.addWidget(log_label)
        layout.addWidget(self.log_box)

        self.pick_button.clicked.connect(self.pick_file)
        self.scan_button.clicked.connect(self.scan_file)
        self.cancel_button.clicked.connect(self.cancel_scan)
        self.export_button.clicked.connect(self.export_last_report)

        return panel

    def _build_right_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("Card")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)

        self.tile_verdict = SummaryTile("Verdict")
        self.tile_score = SummaryTile("Score")
        self.tile_confidence = SummaryTile("Confidence")
        self.tile_iocs = SummaryTile("IOC Count")
        self.tile_scan_id = SummaryTile("Scan ID")
        self.tile_findings = SummaryTile("Findings")

        tiles = [
            self.tile_verdict,
            self.tile_score,
            self.tile_confidence,
            self.tile_iocs,
            self.tile_scan_id,
            self.tile_findings,
        ]
        for idx, tile in enumerate(tiles):
            row = idx // 3
            col = idx % 3
            grid.addWidget(tile, row, col)

        self.findings_table = QTableWidget(0, 4)
        self.findings_table.setHorizontalHeaderLabels(["Severity", "Type", "Engine", "Message"])
        header = self.findings_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.findings_table.verticalHeader().setVisible(False)
        self.findings_table.setAlternatingRowColors(True)
        self.findings_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.findings_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.findings_table.setShowGrid(False)
        self.findings_table.setWordWrap(False)
        self.findings_table.verticalHeader().setDefaultSectionSize(36)

        self.raw_box = QTextEdit()
        self.raw_box.setReadOnly(True)
        self.raw_box.setPlaceholderText("Normalized summary JSON appears here...")

        self.explanation_box = QTextEdit()
        self.explanation_box.setReadOnly(True)
        self.explanation_box.setMaximumHeight(150)
        self.explanation_box.setPlaceholderText("Summary, reasons, and confidence notes appear here...")

        layout.addLayout(grid)
        explanation_label = QLabel("Explanation")
        explanation_label.setObjectName("SectionLabel")
        layout.addWidget(explanation_label)
        layout.addWidget(self.explanation_box)
        findings_label = QLabel("Findings")
        findings_label.setObjectName("SectionLabel")
        layout.addWidget(findings_label)
        layout.addWidget(self.findings_table, 2)
        snapshot_label = QLabel("Result Snapshot")
        snapshot_label.setObjectName("SectionLabel")
        layout.addWidget(snapshot_label)
        layout.addWidget(self.raw_box, 2)

        return panel

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QWidget {
                background: #050913;
                color: #e6efff;
                font-family: 'Segoe UI', 'Arial', sans-serif;
                font-size: 13px;
            }
            QLabel {
                background: transparent;
            }
            QWidget#Root {
                background: qradialgradient(cx: 0.12, cy: 0.05, radius: 0.7, fx: 0.12, fy: 0.05, stop: 0 rgba(66, 99, 194, 0.18), stop: 1 rgba(5, 9, 19, 1));
            }
            QFrame#Sidebar {
                background: #0b1119;
                border-right: 1px solid #1c2737;
            }
            QFrame#BrandWrap {
                background: transparent;
                border: none;
            }
            QLabel#BrandIcon {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(36,101,163,0.95), stop:1 rgba(18,43,73,0.96));
                border: 1px solid rgba(101, 201, 255, 0.28);
                border-radius: 12px;
            }
            QLabel#BrandTitle {
                font-size: 20px;
                font-weight: 700;
                color: #f3f7ff;
            }
            QLabel#BrandSubtitle, QLabel#MutedText {
                color: #90a0bf;
                font-size: 12px;
            }
            QPushButton#NavButton {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 14px;
                color: #90a0bf;
                text-align: left;
                padding: 12px 14px;
                font-size: 14px;
                font-weight: 600;
            }
            QPushButton#NavButton:hover, QPushButton#NavButton:checked {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(34,43,61,0.84), stop:1 rgba(19,26,40,0.94));
                border-color: rgba(88, 125, 181, 0.18);
                color: #e6efff;
            }
            QFrame#SidebarCard {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(17,25,40,0.95), stop:1 rgba(10,15,24,0.92));
                border: 1px solid #202d40;
                border-radius: 18px;
            }
            QLabel#SidebarTitle {
                font-size: 16px;
                font-weight: 600;
                color: #f2f6ff;
            }
            QFrame#TopBar {
                background: transparent;
                border: none;
            }
            QLabel#TopbarSub, QLabel#Eyebrow, QLabel#SectionLabel {
                color: #65c9ff;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 2px;
                text-transform: uppercase;
            }
            QLabel#AppTitle {
                font-size: 28px;
                font-weight: 700;
                color: #f2f7ff;
            }
            QLabel#HeroTitle {
                font-size: 30px;
                font-weight: 700;
                color: #f2f7ff;
            }
            QLabel#UtilityPill {
                background: rgba(9, 14, 22, 0.88);
                color: #90a0bf;
                border: 1px solid #202d40;
                border-radius: 14px;
                font-weight: 600;
            }
            QLabel#StatusBadge {
                background: rgba(9, 14, 22, 0.88);
                color: #a8d8ff;
                border: 1px solid #2b3c57;
                border-radius: 14px;
                padding: 10px 16px;
                font-weight: 600;
            }
            QLabel#StatusBadge[state="idle"] { background: rgba(9, 14, 22, 0.88); color: #a8d8ff; border-color: #315378; }
            QLabel#StatusBadge[state="scanning"] { background: #4a3315; color: #ffd18b; border-color: #6a4f25; }
            QLabel#StatusBadge[state="completed"] { background: #18382e; color: #7ff3d0; border-color: #265646; }
            QLabel#StatusBadge[state="failed"] { background: #4c1d2a; color: #ffb0c8; border-color: #7f3548; }
            QFrame#HeroPanel, QFrame#Card {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(19,27,41,0.82), stop:1 rgba(10,15,25,0.94));
                border: 1px solid #202d40;
                border-radius: 20px;
            }
            QFrame#ScorePanel {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(55,23,28,0.94), stop:1 rgba(22,12,18,0.96));
                border: 1px solid rgba(255, 118, 104, 0.22);
                border-radius: 20px;
            }
            QLabel#HeroScoreState {
                color: #ffc0b4;
                font-size: 16px;
                font-weight: 600;
                letter-spacing: 3px;
            }
            QLabel#HeroScoreValue {
                color: #ff9f56;
                font-size: 56px;
                font-weight: 700;
            }
            QLabel#PathLabel {
                color: #abc2e4;
                background: #0b1119;
                border: 1px solid #1d2b44;
                border-radius: 14px;
                padding: 14px;
            }
            QPushButton {
                background: #111a27;
                border: 1px solid #2f4b71;
                color: #dce9ff;
                border-radius: 12px;
                padding: 10px 14px;
                font-weight: 600;
            }
            QPushButton:hover { background: #1c3454; }
            QPushButton:disabled {
                background: #131e30;
                color: #6f819e;
                border-color: #22324d;
            }
            QPushButton#PrimaryButton {
                background: #1d5b82;
                border-color: #2b7cb0;
                color: #f1fbff;
            }
            QPushButton#PrimaryButton:hover { background: #2673a6; }
            QPushButton#ShortcutButton:hover {
                background: #223a5c;
                border-color: #4b77a9;
            }
            QProgressBar {
                background: #0e1726;
                border: 1px solid #233652;
                border-radius: 10px;
                text-align: center;
                height: 24px;
            }
            QProgressBar::chunk {
                background: #2f8fd0;
                border-radius: 8px;
            }
            QTextEdit, QTableWidget {
                background: #0b1119;
                border: 1px solid #213250;
                border-radius: 14px;
                color: #d2e0f5;
                padding: 8px;
            }
            QListWidget {
                background: #0b1119;
                border: 1px solid #213250;
                border-radius: 14px;
                padding: 6px;
            }
            QListWidget::item {
                padding: 8px;
                border-radius: 8px;
            }
            QListWidget::item:hover {
                background: #16263d;
            }
            QListWidget::item:selected {
                background: #1d3553;
            }
            QHeaderView::section {
                background: #111a27;
                color: #d5e2f8;
                border: none;
                padding: 8px 10px;
                font-weight: 600;
            }
            QFrame#SummaryTile {
                background: #0b1119;
                border: 1px solid #213555;
                border-radius: 14px;
            }
            QLabel#TileTitle {
                color: #8ea7ca;
                font-size: 11px;
                letter-spacing: 1px;
                text-transform: uppercase;
            }
            QLabel#TileValue {
                color: #f1f6ff;
                font-size: 22px;
                font-weight: 700;
            }
            """
        )

    def pick_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select document",
            "",
            "Documents (*.pdf *.doc *.docx *.xls *.xlsx *.rtf)",
        )
        if not file_path:
            return
        self.selected_file = Path(file_path)
        self.file_label.setText(str(self.selected_file))
        self.scan_button.setEnabled(True)
        self._activate_nav("Scan File")
        self.log(f"Selected file: {self.selected_file.name}")

    def scan_file(self) -> None:
        if not self.selected_file:
            return

        if not is_allowed_extension(self.selected_file.name, {"pdf", "doc", "docx", "xls", "xlsx", "rtf"}):
            QMessageBox.critical(self, "Unsupported", "Unsupported extension")
            return

        self.scan_button.setEnabled(False)
        self.pick_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.export_button.setEnabled(False)
        self.progress.setValue(0)
        self.progress.setFormat("Starting...")
        self._set_badge_state("SCANNING", "scanning")
        self.clear_result_views()
        self.last_result_box.setPlainText("Scan running...")

        self.worker = ScanWorker(self.selected_file)
        self.worker.progress.connect(self.on_progress)
        self.worker.done.connect(self.on_done)
        self.worker.failed.connect(self.on_failed)
        self.worker.cancelled.connect(self.on_cancelled)
        self.worker.start()

    def on_progress(self, pct: int, message: str) -> None:
        self.progress.setValue(max(0, min(100, pct)))
        self.progress.setFormat(message)
        self.log(message)

    def on_done(self, report: dict, scan_id: int) -> None:
        self._set_scan_controls_idle()
        self.export_button.setEnabled(True)
        self._set_badge_state("COMPLETED", "completed")

        self.last_report = report
        self.last_scan_record = {"scan_id": scan_id, "file_name": self.selected_file.name if self.selected_file else "", "verdict": report.get("verdict"), "score": report.get("score")}
        self.tile_verdict.set_value(str(report.get("verdict", "-")))
        self.tile_score.set_value(str(report.get("score", "-")))
        self.tile_confidence.set_value(str(report.get("confidence", "-")))
        self.tile_iocs.set_value(str(report.get("iocs", {}).get("total_count", 0)))
        self.tile_scan_id.set_value(str(scan_id))
        findings = report.get("findings", [])
        self.tile_findings.set_value(str(len(findings)))

        self._render_findings(findings)
        snapshot = {
            "scan_id": scan_id,
            "file_name": self.selected_file.name if self.selected_file else "",
            "verdict": report.get("verdict"),
            "score": report.get("score"),
            "confidence": report.get("confidence"),
            "reasons": report.get("reasons", []),
            "iocs": report.get("iocs", {}),
        }
        self.raw_box.setPlainText(json.dumps(snapshot, indent=2))
        self.explanation_box.setPlainText(
            "\n".join(
                [
                    report.get("summary_text", ""),
                    "",
                    "Top reasons:",
                    *[f"- {reason}" for reason in report.get("top_reasons", [])],
                    "",
                    f"Confidence: {report.get('confidence_explanation', '')}",
                ]
            ).strip()
        )
        self.score_label.setText(str(report.get("score", "0")))
        self.score_state.setText(str(report.get("verdict", "idle")).replace("_", " ").upper())
        self.score_meta.setText(
            f"{len(report.get('reasons', []))} top reasons, {report.get('iocs', {}).get('total_count', 0)} extracted IOCs"
        )
        self.last_result_box.setPlainText(
            f"File: {snapshot['file_name']}\nVerdict: {snapshot['verdict']}\nScore: {snapshot['score']}"
        )

        self.log("Scan completed")
        for reason in report.get("reasons", [])[:5]:
            self.log(f"Reason: {reason}")
        self._refresh_summary()
        self._activate_nav("Reports")

    def on_failed(self, message: str) -> None:
        self._set_scan_controls_idle()
        self._set_badge_state("FAILED", "failed")
        self.progress.setFormat("Failed")
        self.score_state.setText("FAILED")
        self.score_meta.setText(message)
        self.last_result_box.setPlainText(f"Last scan failed:\n{message}")
        QMessageBox.critical(self, "Scan failed", message)
        self.log(f"Error: {message}")

    def on_cancelled(self, message: str) -> None:
        self._set_scan_controls_idle()
        self._set_badge_state("IDLE", "idle")
        self.progress.setValue(0)
        self.progress.setFormat("Cancelled")
        self.score_state.setText("IDLE")
        self.score_meta.setText(message)
        self.last_result_box.setPlainText("Scan cancelled.")
        self.log(message)

    def export_last_report(self) -> None:
        if not self.last_report:
            return
        out_file, _ = QFileDialog.getSaveFileName(
            self,
            "Save report JSON",
            "docdeep_report.json",
            "JSON files (*.json)",
        )
        if not out_file:
            return
        out_path = Path(out_file)
        out_path.write_text(json.dumps(self.last_report, indent=2), encoding="utf-8")
        self.log(f"Saved report: {out_path}")

    def cancel_scan(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.cancel_button.setEnabled(False)
            self.progress.setFormat("Cancelling...")
            self.log("Cancellation requested")

    def clear_result_views(self) -> None:
        for tile in (
            self.tile_verdict,
            self.tile_score,
            self.tile_confidence,
            self.tile_iocs,
            self.tile_scan_id,
            self.tile_findings,
        ):
            tile.set_value("-")
        self.raw_box.clear()
        self.explanation_box.clear()
        self.findings_table.setRowCount(0)
        self.score_label.setText("0")
        self.score_state.setText("SCANNING")
        self.score_meta.setText("Scan in progress")

    def _render_findings(self, findings: list[dict]) -> None:
        self.findings_table.setRowCount(0)
        for idx, finding in enumerate(findings):
            self.findings_table.insertRow(idx)
            self._set_item(idx, 0, finding.get("severity", ""), severity=True)
            self._set_item(idx, 1, finding.get("type", ""))
            self._set_item(idx, 2, finding.get("engine", ""))
            self._set_item(idx, 3, finding.get("message", ""))
            self.findings_table.setRowHeight(idx, 28)

    def _set_item(self, row: int, col: int, text: str, severity: bool = False) -> None:
        item = QTableWidgetItem(str(text))
        if severity:
            sev = str(text).lower()
            if sev == "critical":
                item.setForeground(QColor("#ff7ea5"))
            elif sev == "high":
                item.setForeground(QColor("#ff9f9f"))
            elif sev == "medium":
                item.setForeground(QColor("#ffd38a"))
            else:
                item.setForeground(QColor("#9ee3c2"))
        self.findings_table.setItem(row, col, item)

    def log(self, text: str) -> None:
        self.log_box.append(text)
        logger.info("%s", text)

    def _set_badge_state(self, label: str, state: str) -> None:
        self.badge.setText(label if state != "idle" else "LOCAL ENGINES ONLY")
        self.badge.setProperty("state", state)
        self.badge.style().unpolish(self.badge)
        self.badge.style().polish(self.badge)

    def _activate_nav(self, section: str) -> None:
        for label, button in self.nav_buttons.items():
            button.setChecked(label == section)

        if section == "Dashboard":
            self.content_stack.setCurrentWidget(self.page_dashboard)
            self.pick_button.setFocus()
        elif section == "Scan File":
            self.content_stack.setCurrentWidget(self.page_scan)
            self.pick_button.setFocus()
        elif section == "Reports":
            self.content_stack.setCurrentWidget(self.page_reports)
            self.raw_box.setFocus()
        elif section == "Settings":
            self.content_stack.setCurrentWidget(self.page_settings)
            self._refresh_settings()

    def _refresh_settings(self) -> None:
        try:
            with self.app.app_context():
                availability = collect_engine_status(self.app.config)
                config = self.app.config
        except Exception as exc:
            self.settings_box.setPlainText(f"Unable to load settings:\n{exc}")
            return

        payload = {
            "YARA_RULES_PATH": config.get("YARA_RULES_PATH"),
            "ENABLE_TIKA": config.get("ENABLE_TIKA"),
            "ENABLE_CLAMAV": config.get("ENABLE_CLAMAV"),
            "ENABLE_PDF_OPTIONAL_TOOLS": config.get("ENABLE_PDF_OPTIONAL_TOOLS"),
            "UPLOAD_FOLDER": config.get("UPLOAD_FOLDER"),
            "TEMP_WORKSPACE_FOLDER": config.get("TEMP_WORKSPACE_FOLDER"),
            "availability": availability,
        }
        self.settings_box.setPlainText(json.dumps(payload, indent=2, default=str))

    def _refresh_dashboard_diagnostics(self) -> None:
        try:
            with self.app.app_context():
                diagnostics = collect_engine_status(self.app.config)
        except Exception as exc:
            self.dashboard_status_box.setPlainText(f"Unable to load diagnostics:\n{exc}")
            return

        lines = []
        for name, data in diagnostics.items():
            if name == "pdf_optional_tools":
                lines.append(
                    f"pdf_optional_tools: enabled={data.get('enabled')} pdfid={data.get('pdfid')} "
                    f"pdf_parser={data.get('pdf_parser')} peepdf={data.get('peepdf')}"
                )
            else:
                lines.append(
                    f"{name}: enabled={data.get('enabled')} available={data.get('available')}"
                )
        self.dashboard_status_box.setPlainText("\n".join(lines))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._refresh_summary()

    def _refresh_summary(self) -> None:
        try:
            with self.app.app_context():
                stats = get_scan_stats(limit=24)
                rows = stats["recent"]
        except Exception:
            rows = []
            stats = {"total_scans": 0, "avg_score": 0, "high_risk_count": 0, "suspicious_count": 0}

        self.hero_recent.set_value(str(stats["total_scans"]))
        self.hero_score.set_value(str(stats["avg_score"]))
        self.hero_high.set_value(str(stats["high_risk_count"]))
        self.hero_suspicious.set_value(str(stats["suspicious_count"]))
        if hasattr(self, "dashboard_cases"):
            self.dashboard_cases.set_value(str(stats["total_scans"]))
            self.dashboard_avg.set_value(str(stats["avg_score"]))
            self.dashboard_high.set_value(str(stats["high_risk_count"]))
            self.dashboard_watch.set_value(str(stats["suspicious_count"]))
        if hasattr(self, "recent_files_list"):
            self._refresh_recent_files(rows)
        if hasattr(self, "dashboard_status_box"):
            self._refresh_dashboard_diagnostics()

    def _refresh_recent_files(self, rows: list[ScanResult]) -> None:
        self.recent_files_list.clear()
        for row in to_recent_file_rows(rows[:12]):
            item = QListWidgetItem(f"{row['file_name']}  |  {row['verdict']}  |  {row['score']}")
            item.setData(Qt.ItemDataRole.UserRole, row["id"])
            self.recent_files_list.addItem(item)

    def _open_recent_scan(self, item: QListWidgetItem) -> None:
        scan_id = item.data(Qt.ItemDataRole.UserRole)
        if scan_id is None:
            return
        with self.app.app_context():
            row = ScanResult.query.get(scan_id)
        if not row:
            return
        self.selected_file = Path(row.file_path)
        self.file_label.setText(str(self.selected_file))
        self.scan_button.setEnabled(True)
        self.on_done(row.report_json, row.id)

    def _set_scan_controls_idle(self) -> None:
        self.scan_button.setEnabled(self.selected_file is not None)
        self.pick_button.setEnabled(True)
        self.cancel_button.setEnabled(False)

    def _install_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.pick_file)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self.scan_file)
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self.export_last_report)
        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self._activate_nav("Dashboard"))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self._activate_nav("Scan File"))
        QShortcut(QKeySequence("Ctrl+3"), self, activated=lambda: self._activate_nav("Reports"))
        QShortcut(QKeySequence("Ctrl+4"), self, activated=lambda: self._activate_nav("Settings"))


def main() -> int:
    # Silence known noisy Qt SVG warnings from platform icon rendering.
    os.environ.setdefault("QT_LOGGING_RULES", "qt.svg.warning=false")
    QLoggingCategory.setFilterRules("qt.svg.warning=false")
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
