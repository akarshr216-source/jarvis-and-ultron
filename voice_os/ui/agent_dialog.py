"""PyQt6 Multi-Agent Registry Dialog supporting Add, Edit, Duplicate, Delete, Import, and Export."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from agent_manager import AgentManager, AgentRegistryError
from config import ALLOWED_FREE_TIER_MODELS, DEFAULT_FLASH_MODEL
from models import AgentConfig

VOICE_PRESETS = (
    "en-GB-RyanNeural",
    "en-US-ChristopherNeural",
    "en-US-AriaNeural",
    "en-US-GuyNeural",
    "en-US-JennyNeural",
    "en-IN-NeerjaNeural",
    "en-IN-PrabhatNeural",
)


class AgentRegistryDialog(QDialog):
    """Full CRUD editor for E:\\voice_os\\agents.json."""

    def __init__(self, agent_manager: AgentManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.agent_manager = agent_manager
        self._editing_original_id: str | None = None

        self.setWindowTitle("Voice OS — Agent Registry Manager")
        self.resize(860, 560)

        root = QHBoxLayout(self)

        # Left column: list + CRUD/JSON buttons
        left = QVBoxLayout()
        left.addWidget(QLabel("Configured Agents (agents.json)"))
        self.list_widget = QListWidget()
        self.list_widget.currentRowChanged.connect(self._on_select_row)
        left.addWidget(self.list_widget, 1)

        btn_row_1 = QHBoxLayout()
        self.btn_add = QPushButton("Add New")
        self.btn_dup = QPushButton("Duplicate")
        self.btn_del = QPushButton("Delete")
        self.btn_add.clicked.connect(self._start_new_agent)
        self.btn_dup.clicked.connect(self._duplicate_selected)
        self.btn_del.clicked.connect(self._delete_selected)
        btn_row_1.addWidget(self.btn_add)
        btn_row_1.addWidget(self.btn_dup)
        btn_row_1.addWidget(self.btn_del)
        left.addLayout(btn_row_1)

        btn_row_2 = QHBoxLayout()
        self.btn_import = QPushButton("Import JSON")
        self.btn_export = QPushButton("Export JSON")
        self.btn_import.clicked.connect(self._import_json)
        self.btn_export.clicked.connect(self._export_json)
        btn_row_2.addWidget(self.btn_import)
        btn_row_2.addWidget(self.btn_export)
        left.addLayout(btn_row_2)

        root.addLayout(left, 2)

        # Right column: form
        right = QVBoxLayout()
        form = QFormLayout()

        self.input_id = QLineEdit()
        self.input_id.setPlaceholderText("e.g. arc-luna-lunasight")
        self.input_name = QLineEdit()
        self.input_domain = QLineEdit()
        self.input_hotkey = QLineEdit()
        self.input_hotkey.setPlaceholderText("e.g. ctrl+alt+l (leave blank for none)")

        color_row = QHBoxLayout()
        self.input_color = QLineEdit("#2563EB")
        self.btn_pick_color = QPushButton("Pick Color")
        self.btn_pick_color.clicked.connect(self._pick_color)
        color_row.addWidget(self.input_color)
        color_row.addWidget(self.btn_pick_color)

        self.combo_model = QComboBox()
        self.combo_model.setEditable(True)
        for model_id in ALLOWED_FREE_TIER_MODELS:
            self.combo_model.addItem(model_id)

        self.combo_voice = QComboBox()
        self.combo_voice.setEditable(True)
        for voice_id in VOICE_PRESETS:
            self.combo_voice.addItem(voice_id)

        self.input_prompt = QPlainTextEdit()
        self.input_prompt.setMinimumHeight(140)

        self.chk_vision = QCheckBox("Enable on-demand screenshot vision")
        self.chk_dictation = QCheckBox("Enable dictation routing")
        self.chk_grounding = QCheckBox("Enable Google Search grounding")

        form.addRow("Agent ID:", self.input_id)
        form.addRow("Name:", self.input_name)
        form.addRow("Domain:", self.input_domain)
        form.addRow("Accent Color (#RRGGBB):", color_row)
        form.addRow("Hotkey:", self.input_hotkey)
        form.addRow("Gemini Free Model:", self.combo_model)
        form.addRow("Voice Preset:", self.combo_voice)
        form.addRow("System Prompt:", self.input_prompt)
        form.addRow("", self.chk_vision)
        form.addRow("", self.chk_dictation)
        form.addRow("", self.chk_grounding)
        right.addLayout(form, 1)

        footer = QHBoxLayout()
        self.btn_save = QPushButton("Save Agent")
        self.btn_close = QPushButton("Close")
        self.btn_save.clicked.connect(self._save_current)
        self.btn_close.clicked.connect(self.accept)
        footer.addStretch(1)
        footer.addWidget(self.btn_save)
        footer.addWidget(self.btn_close)
        right.addLayout(footer)

        root.addLayout(right, 3)

        self._agents: list[AgentConfig] = []
        self._refresh_list()

    def _refresh_list(self, select_id: str | None = None) -> None:
        self._agents = self.agent_manager.list_agents()
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        target_row = 0
        for idx, agent in enumerate(self._agents):
            hk = f"  [{agent.hotkey}]" if agent.hotkey else ""
            self.list_widget.addItem(f"{agent.name} — {agent.domain}{hk}")
            if select_id and agent.id == select_id:
                target_row = idx
        self.list_widget.blockSignals(False)
        if self._agents:
            self.list_widget.setCurrentRow(target_row)
            self._populate_form(self._agents[target_row])

    def _on_select_row(self, row: int) -> None:
        if 0 <= row < len(self._agents):
            self._populate_form(self._agents[row])

    def _populate_form(self, agent: AgentConfig) -> None:
        self._editing_original_id = agent.id
        self.input_id.setText(agent.id)
        self.input_name.setText(agent.name)
        self.input_domain.setText(agent.domain)
        self.input_color.setText(agent.accent_color)
        self.input_hotkey.setText(agent.hotkey)
        self.combo_model.setCurrentText(agent.gemini_free_model)
        self.combo_voice.setCurrentText(agent.voice_preset)
        self.input_prompt.setPlainText(agent.system_prompt)
        self.chk_vision.setChecked(agent.vision_on_demand)
        self.chk_dictation.setChecked(agent.dictation_enabled)
        self.chk_grounding.setChecked(agent.grounding_enabled)

    def _start_new_agent(self) -> None:
        self._editing_original_id = None
        self.input_id.clear()
        self.input_name.clear()
        self.input_domain.clear()
        self.input_color.setText("#0D9488")
        self.input_hotkey.clear()
        self.combo_model.setCurrentText(DEFAULT_FLASH_MODEL)
        self.combo_voice.setCurrentText("en-US-AriaNeural")
        self.input_prompt.clear()
        self.chk_vision.setChecked(True)
        self.chk_dictation.setChecked(True)
        self.chk_grounding.setChecked(False)
        self.input_id.setFocus()

    def _pick_color(self) -> None:
        chosen = QColorDialog.getColor(parent=self)
        if chosen.isValid():
            self.input_color.setText(chosen.name().upper())

    def _collect_form(self) -> AgentConfig:
        return AgentConfig.from_dict(
            {
                "id": self.input_id.text(),
                "name": self.input_name.text(),
                "domain": self.input_domain.text(),
                "accent_color": self.input_color.text(),
                "hotkey": self.input_hotkey.text(),
                "gemini_free_model": self.combo_model.currentText(),
                "voice_preset": self.combo_voice.currentText(),
                "system_prompt": self.input_prompt.toPlainText(),
                "vision_on_demand": self.chk_vision.isChecked(),
                "dictation_enabled": self.chk_dictation.isChecked(),
                "grounding_enabled": self.chk_grounding.isChecked(),
            }
        )

    def _save_current(self) -> None:
        try:
            agent = self._collect_form()
            if self._editing_original_id is None:
                saved = self.agent_manager.add_agent(agent)
            else:
                saved = self.agent_manager.update_agent(self._editing_original_id, agent)
            self._refresh_list(select_id=saved.id)
            QMessageBox.information(self, "Saved", f"Saved '{saved.name}' to agents.json.")
        except (ValueError, AgentRegistryError) as exc:
            QMessageBox.warning(self, "Validation Error", str(exc))

    def _duplicate_selected(self) -> None:
        row = self.list_widget.currentRow()
        if not (0 <= row < len(self._agents)):
            return
        try:
            clone = self.agent_manager.duplicate_agent(self._agents[row].id)
            self._refresh_list(select_id=clone.id)
        except AgentRegistryError as exc:
            QMessageBox.warning(self, "Duplicate Failed", str(exc))

    def _delete_selected(self) -> None:
        row = self.list_widget.currentRow()
        if not (0 <= row < len(self._agents)):
            return
        target = self._agents[row]
        reply = QMessageBox.question(
            self,
            "Delete Agent",
            f"Delete agent '{target.name}' ({target.id}) from agents.json?",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.agent_manager.delete_agent(target.id)
            self._refresh_list()
        except AgentRegistryError as exc:
            QMessageBox.warning(self, "Delete Failed", str(exc))

    def _import_json(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self, "Import agents.json", "", "JSON Files (*.json)"
        )
        if not path_str:
            return
        try:
            self.agent_manager.import_json(Path(path_str), merge=False)
            self._refresh_list()
            QMessageBox.information(self, "Imported", "Agent registry imported and reloaded.")
        except Exception as exc:
            QMessageBox.warning(self, "Import Failed", str(exc))

    def _export_json(self) -> None:
        path_str, _ = QFileDialog.getSaveFileName(
            self, "Export agents.json", "agents_export.json", "JSON Files (*.json)"
        )
        if not path_str:
            return
        try:
            self.agent_manager.export_json(Path(path_str))
            QMessageBox.information(self, "Exported", f"Exported to {path_str}")
        except Exception as exc:
            QMessageBox.warning(self, "Export Failed", str(exc))
