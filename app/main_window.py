
from pathlib import Path
from copy import copy

from PySide6.QtWidgets import QMainWindow, QMenuBar, QMenu, QTableView, QHeaderView, QFileDialog, QMessageBox
from PySide6.QtCore import Qt, QAbstractTableModel, Slot, QModelIndex, QObject, QEvent, QPoint
from PySide6.QtGui import QIcon, QAction, QColor

from typing import Callable

from .cue_dialog import CueDialog
from .scenery_window import SceneryWindow
from . import tools

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ..main import MainController
    from ..show import Show
    from ..cue import Cue

show: Show | None = None

class TableEventFilter(QObject):
    def __init__(self, parent: QObject | None = None):
        super().__init__(parent=parent)

    def eventFilter(self, watched, event: QEvent):
        if event.type() == QEvent.Type.KeyPress:
            if event.key() in [Qt.Key.Key_Left, Qt.Key.Key_Right]:
                event.ignore()
                return True
        return super().eventFilter(watched, event)

class CueTableModel(QAbstractTableModel):
    def __init__(self, window: MainWindow, show: 'Show'):
        super().__init__()
        self.window: MainWindow = window
        self.show: 'Show' = show
        self.cue_list: list["Cue"] = copy(self.show.cue_list.cues) # we have QTableWidget at home
        self.show.cue_change_callbacks.append(self.callback)
        self.show.cue_list.cue_change_callbacks.append(self.callback)

    def callback(self):
        current_cue_uuids: list[str] = [cue.uuid for cue in self.cue_list]
        new_cue_uuids: list[str] = [cue.uuid for cue in self.show.cue_list]
        for idx, cue in reversed(list(enumerate(self.cue_list))): # remove old cues
            if cue.uuid not in new_cue_uuids:
                self.beginRemoveRows(QModelIndex(), idx, idx)
                self.cue_list.remove(cue)
                self.endRemoveRows()
        for idx, cue in enumerate(self.show.cue_list.cues): # add new cues
            if cue.uuid not in current_cue_uuids:
                self.beginInsertRows(QModelIndex(), idx, idx)
                self.cue_list.insert(idx, cue)
                self.endInsertRows()
        for cue_uuid in new_cue_uuids: # move cues
            old_idx: int = self.cue_list.index([cue for cue in self.cue_list if cue.uuid == cue_uuid][0])
            new_idx: int = new_cue_uuids.index(cue_uuid)
            if old_idx != new_idx:
                self.beginMoveRows(QModelIndex(), old_idx, old_idx, QModelIndex(), new_idx+1 if new_idx>old_idx else new_idx)
                self.cue_list.insert(new_idx, self.cue_list.pop(old_idx))
                self.endMoveRows()
        # update content
        self.cue_list = copy(self.show.cue_list.cues)
        if len(self.cue_list) > 0: # fix warning when cue list is empty
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.cue_list)-1, 3))
        for index in self.window.table_view.selectionModel().selection().indexes(): # remove selection if the one of the selected cues is staged or active
            if index.row() == self.show.staged_cue or index.row() == self.show.current_cue:
                self.window.table_view.selectionModel().clearSelection()
        self.window.update_title()

    def rowCount(self, /, parent = ...):
        return len(self.show.cue_list)

    def columnCount(self, /, parent = ...):
        return 4

    def data(self, index, /, role = ...):
        if not index.isValid():
            return None
        
        match role:
            case Qt.ItemDataRole.DisplayRole:
                match index.column():
                    case 0:
                        return None
                    case 1:
                        cue_number: float = self.cue_list[index.row()].index
                        if cue_number.is_integer():
                            return str(int(cue_number))
                        else:
                            return str(cue_number)
                    case 2:
                        return str(self.cue_list[index.row()].description)
                    case 3:
                        return str(self.cue_list[index.row()].notes)
            case Qt.ItemDataRole.BackgroundRole:
                if index.row() == self.show.current_cue:
                    return QColor("green")
                if index.row() == self.show.staged_cue:
                    return QColor("#1800a8")
        return None

    def headerData(self, section, orientation, /, role = ...):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return ["", "ID", "Description", "Notes"][section]
        return super().headerData(section, orientation, role)

class MainWindow:
    def __init__(self, controller: "MainController", show: "Show"):
        self.controller: "MainController" = controller
        self.show: "Show" = show

        self.widget: QMainWindow = tools.load_form("main_window")
        self.widget.resize(1000, 600)
        self.update_title()
        self.widget.setWindowIcon(QIcon("app/resources/icon.png"))

        self.table_view: QTableView = self.widget.findChild(QTableView, "cueTableView")
        self.table_event_filter: TableEventFilter = TableEventFilter(parent=self.table_view)
        self.table_model: CueTableModel = CueTableModel(self, self.show)

        self.setup_menu()
        self.setup_table()
        self.setup_actions()

        self.close_event_filter: tools.CloseEventFilter = tools.CloseEventFilter(self.handle_close, parent=self.widget)
        self.widget.installEventFilter(self.close_event_filter)

    def show_window(self):
        self.widget.show()

    def close_window(self):
        self.widget.close()

    def handle_close(self):

        def check_inhibitions():
            if self.show.current_cue != -1:
                box: QMessageBox = QMessageBox(parent=self.widget)
                box.setWindowTitle("Tech Deck 2")
                box.setText("There is currently an active show. Would you like to stop the show and shut down the app?")
                box.setIcon(QMessageBox.Icon.Warning)
                box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                match box.exec():
                    case QMessageBox.StandardButton.Yes:
                        return False
                    case QMessageBox.StandardButton.No:
                        return True
                    case _:
                        return True

            if self.show.cue_list.unsaved:
                box: QMessageBox = QMessageBox(parent=self.widget)
                box.setWindowTitle("Tech Deck 2")
                box.setText(f"**The show {Path(self.show.file_path).name} has unsaved changes.** Would you like to save them?")
                box.setTextFormat(Qt.TextFormat.MarkdownText)
                box.setInformativeText("Your changes will be lost if you don't change them.")
                box.setIcon(QMessageBox.Icon.Warning)
                box.setStandardButtons(QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Save)
                match box.exec():
                    case QMessageBox.StandardButton.Save:
                        self.action_save()
                        return False
                    case QMessageBox.StandardButton.Discard:
                        return False
                    case QMessageBox.StandardButton.Cancel:
                        return True
                    case _:
                        return True
                    
            return False

        inhibit_close: bool = check_inhibitions()
        if not inhibit_close:
            if self._scenery_view:
                self._scenery_view.close_window()
        return inhibit_close

    def setup_menu(self):
        for name in ["File", "Show", "Cue", "Network", "Window"]:
            menu: QMenu = self.widget.findChild(QMenuBar, "menuBar").addMenu(name)
            actions: list[str] = []
            match name:
                case "File":
                    actions: list[str] = ["actionNew", "", "actionOpen", "", "actionSave", "actionSaveAs"]
                case "Show":
                    actions: list[str] = ["actionStageNextCue", "actionStagePreviousCue", "actionExecuteStagedCue", "", "actionAddCue", "actionImportCueSheet"]
                case "Cue":
                    actions: list[str] = ["actionStageCue", "", "actionEditCue", "actionDeleteCue", "actionMoveUp", "actionMoveDown"]
                case "Network":
                    pass
                case "Window":
                    actions: list[str] = ["actionOpenSceneryView"]
            for action in actions:
                if action:
                    menu.addAction(self.widget.findChild(QAction, action))
                else:
                    menu.addSeparator()

    def setup_table(self):
        self.table_view.installEventFilter(self.table_event_filter)

        self.table_view.setModel(self.table_model)

        self.table_view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)

        header: QHeaderView = self.table_view.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        self.table_view.doubleClicked.connect(self.table_double_click)
        self.table_view.customContextMenuRequested.connect(self.table_context_menu)
        self.table_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def update_title(self):
        if self.show.file_path:
            self.widget.setWindowTitle(f"{Path(self.show.file_path).name}{'*' if self.show.cue_list.unsaved else ''} | Tech Deck 2")
        else:
            self.widget.setWindowTitle("Untitled* | Tech Deck 2")

    @Slot()
    def table_double_click(self):
        if self.table_view.selectionModel().selection().indexes():
            row: int = self.table_view.selectionModel().selection().indexes()[0].row()
            if self.show.staged_cue == row:
                self.show.execute_staged_cue()
            else:
                self.show.stage_cue(row)

    @Slot(QPoint)
    def table_context_menu(self, point: QPoint):
        menu: QMenu = QMenu()
        if self.table_view.selectionModel().selection().indexes():
            if len(self.table_view.selectionModel().selection().indexes()) > 4: # 4 selections = 1 row because 4 columns
                actions: list[str] = ["actionMoveUp", "actionMoveDown", "actionDeleteCue"]
            else:
                actions: list[str] = ["actionEditCue", "actionStageCue", "actionMoveUp", "actionMoveDown", "actionDeleteCue"]
        else:
            actions: list[str] = ["actionAddCue", "actionStageNextCue", "actionStagePreviousCue", "actionExecuteStagedCue"]
        for action in actions:
            menu.addAction(self.widget.findChild(QAction, action))
        menu.exec(self.table_view.mapToGlobal(point))

    # TODO: make these do P2P properly

    @Slot()
    def action_save(self):
        if self.show.file_path:
            self.show.save(self.show.file_path)
        else:
            self.action_save_as()

    @Slot()
    def action_save_as(self):
        dest_path: str = QFileDialog.getSaveFileName(caption="Save as...", dir="./shows", filter="Tech Deck shows (*.tdshw)")[0]
        if dest_path:
            if not dest_path.endswith(".tdshw"):
                dest_path += ".tdshw"
            self.show.file_path = dest_path
            self.show.save(self.show.file_path)

    @Slot()
    def action_open(self):
        self.controller.open_show()

    @Slot()
    def action_new(self):
        if self.show.cue_list.unsaved:
            pass # TODO
        self.controller.new_show()

    @Slot()
    def action_add_cue(self):
        #self._open_dialog: CueDialog = CueDialog(self.show)
        #self._open_dialog.show_dialog()
        pass # TODO

    @Slot()
    def action_move_up(self):
        if self.table_view.selectionModel().selection().indexes():
            to_move: list[int] = []
            for index in self.table_view.selectionModel().selection().indexes():
                if index.column() == 0: # only move a row once
                    to_move.append(index.row())
            self.show.cue_list.move_multiple_up(to_move, 1)

    @Slot()
    def action_move_down(self):
        if self.table_view.selectionModel().selection().indexes():
            to_move: list[int] = []
            for index in self.table_view.selectionModel().selection().indexes():
                if index.column() == 0:  # only move a row once
                    to_move.append(index.row())
            self.show.cue_list.move_multiple_down(to_move, 1)

    @Slot()
    def action_edit_cue(self):
        if self.table_view.selectionModel().selection().indexes():
            self._open_dialog: CueDialog = CueDialog(self.show, self.show.cue_list[self.table_view.selectionModel().selection().indexes()[0].row()])
            self._open_dialog.show_dialog()

    @Slot()
    def action_delete_cue(self):
        if self.table_view.selectionModel().selection().indexes():
            for index in reversed(self.table_view.selectionModel().selection().indexes()):
                if index.column() == 0: # only remove a cue once
                    self.show.cue_list.pop(index.row(), _suppress_change=True)
        self.show.cue_list._cues_changed()

    @Slot()
    def action_stage_cue(self):
        if self.table_view.selectionModel().selection().indexes():
            self.show.stage_cue(self.table_view.selectionModel().selection().indexes()[0].row())

    @Slot()
    def action_stage_next_cue(self):
        self.show.stage_next_cue()

    @Slot()
    def action_stage_previous_cue(self):
        self.show.stage_previous_cue()

    @Slot()
    def action_execute_staged_cue(self):
        self.show.execute_staged_cue()

    @Slot()
    def action_open_scenery_view(self):
        self._scenery_view: SceneryWindow = SceneryWindow(self.controller, self.show)
        self._scenery_view.show_window()

    @Slot()
    def action_import_cue_sheet(self):
        sheet_path: str = QFileDialog.getOpenFileName(caption="Select cue sheet", dir="~", filter="Excel spreadsheets (*.xlsx)")[0]
        self.show.cue_list.import_cue_sheet(sheet_path)

    def setup_actions(self):
        ACTION_MAPPING: dict[str, Callable] = {
            "actionSave": self.action_save,
            "actionSaveAs": self.action_save_as,
            "actionOpen": self.action_open,
            "actionNew": self.action_new,
            "actionAddCue": self.action_add_cue,
            "actionMoveUp": self.action_move_up,
            "actionMoveDown": self.action_move_down,
            "actionEditCue": self.action_edit_cue,
            "actionDeleteCue": self.action_delete_cue,
            "actionStageCue": self.action_stage_cue,
            "actionStageNextCue": self.action_stage_next_cue,
            "actionStagePreviousCue": self.action_stage_previous_cue,
            "actionExecuteStagedCue": self.action_execute_staged_cue,
            "actionOpenSceneryView": self.action_open_scenery_view,
            "actionImportCueSheet": self.action_import_cue_sheet
        }
        for action_name, action_callable in ACTION_MAPPING.items():
            self.widget.findChild(QAction, action_name).triggered.connect(action_callable)