import json
import os
import sys
import uuid
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QTabWidget,
    QDockWidget,
    QListWidget,
    QFileDialog,
    QMessageBox,
)
from PyQt6.QtGui import QAction, QKeySequence, QColor, QPen
from PyQt6.QtCore import Qt, QPointF

from node_editor import NodeEditorView
from nodes import NodeItem, EdgeItem
from evaluator import evaluate_scene
from themes import DARK_QSS, LIGHT_QSS


NODE_TYPES = [
    "Input",
    "AND",
    "OR",
    "NOT",
    "NAND",
    "NOR",
    "XOR",
    "XNOR",
    "Output",
    "Write Output",
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Logic Nodes — FOSSEE Task 1")
        self.resize(1200, 760)

        self.clipboard = None
        self.tab_history = {}
        self.current_theme = "dark"

        self._build_dock()
        self._build_tabs()
        self._build_menus()
        self.apply_theme("dark")

    def _build_dock(self):
        dock = QDockWidget("Nodes", self)
        self.node_list = QListWidget()
        self.node_list.addItems(NODE_TYPES)
        self.node_list.setDragEnabled(True)
        dock.setWidget(self.node_list)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)

    def _build_tabs(self):
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.setCentralWidget(self.tabs)
        self.new_tab("Untitled 1")

    def _build_menus(self):
        menubar = self.menuBar()

        # File
        file_menu = menubar.addMenu("File")

        act_new = QAction("New", self)
        act_new.setShortcut(QKeySequence.StandardKey.New)
        act_new.triggered.connect(lambda: self.new_tab())
        file_menu.addAction(act_new)

        act_open = QAction("Open", self)
        act_open.setShortcut(QKeySequence.StandardKey.Open)
        act_open.triggered.connect(self.open_file)
        file_menu.addAction(act_open)

        act_save = QAction("Save", self)
        act_save.setShortcut(QKeySequence.StandardKey.Save)
        act_save.triggered.connect(self.save_file)
        file_menu.addAction(act_save)

        file_menu.addSeparator()

        act_exit = QAction("Exit", self)
        act_exit.setShortcut(QKeySequence.StandardKey.Quit)
        act_exit.triggered.connect(self.close)
        file_menu.addAction(act_exit)

        # Edit
        edit_menu = menubar.addMenu("Edit")

        act_undo = QAction("Undo", self)
        act_undo.setShortcut(QKeySequence.StandardKey.Undo)
        act_undo.triggered.connect(self.undo)
        edit_menu.addAction(act_undo)

        act_redo = QAction("Redo", self)
        act_redo.setShortcut(QKeySequence.StandardKey.Redo)
        act_redo.triggered.connect(self.redo)
        edit_menu.addAction(act_redo)

        edit_menu.addSeparator()

        act_cut = QAction("Cut", self)
        act_cut.setShortcut(QKeySequence.StandardKey.Cut)
        act_cut.triggered.connect(self.cut_selection)
        edit_menu.addAction(act_cut)

        act_copy = QAction("Copy", self)
        act_copy.setShortcut(QKeySequence.StandardKey.Copy)
        act_copy.triggered.connect(self.copy_selection)
        edit_menu.addAction(act_copy)

        act_paste = QAction("Paste", self)
        act_paste.setShortcut(QKeySequence.StandardKey.Paste)
        act_paste.triggered.connect(self.paste_clipboard)
        edit_menu.addAction(act_paste)

        act_delete = QAction("Delete", self)
        act_delete.setShortcuts([QKeySequence.StandardKey.Delete, QKeySequence("Backspace")])
        act_delete.triggered.connect(self.delete_selection)
        edit_menu.addAction(act_delete)

        # Window
        window_menu = menubar.addMenu("Window")

        act_dark = QAction("Dark Theme", self)
        act_dark.triggered.connect(lambda: self.apply_theme("dark"))
        window_menu.addAction(act_dark)

        act_light = QAction("Light Theme", self)
        act_light.triggered.connect(lambda: self.apply_theme("light"))
        window_menu.addAction(act_light)

    # --- Tab & History Helpers ---

    def current_view(self) -> NodeEditorView | None:
        widget = self.tabs.currentWidget()
        return widget if isinstance(widget, NodeEditorView) else None

    def _sync_scene_theme(self, view: NodeEditorView):
        is_light = self.current_theme == "light"
        bg = QColor("#f4f4f5") if is_light else QColor("#18181b")
        grid = QColor("#d4d4d8") if is_light else QColor("#27272a")
        view.scene_obj._bg_color = bg
        view.scene_obj._grid_color = grid
        view.scene_obj.invalidate(view.scene_obj.sceneRect())
        view.viewport().update()

    def new_tab(self, title: str | None = None, initial_data: dict | None = None):
        if title is None:
            title = f"Untitled {self.tabs.count() + 1}"
        view = NodeEditorView()
        idx = self.tabs.addTab(view, title)
        self.tabs.setCurrentIndex(idx)

        self.tab_history[id(view)] = {
            "undo": [],
            "redo": [],
            "path": None,
        }
        self._sync_scene_theme(view)

        if initial_data:
            self._deserialize_scene(view.scene_obj, initial_data)
        self._push_snapshot(view)
        view.scene_obj.on_change = lambda: self._push_snapshot(view)
        return view

    def _close_tab(self, index: int):
        if self.tabs.count() <= 1:
            return
        widget = self.tabs.widget(index)
        self.tab_history.pop(id(widget), None)
        self.tabs.removeTab(index)

    def _serialize_scene(self, scene) -> dict:
        nodes = [
            {
                "id": node.node_id,
                "type": node.node_type,
                "x": node.pos().x(),
                "y": node.pos().y(),
                "value": node.value,
            }
            for node in scene.nodes.values()
        ]
        edges = [
            {
                "src": edge.src_node.node_id,
                "dst": edge.dst_node.node_id,
                "dst_idx": edge.dst_input_idx,
            }
            for edge in scene.edges
            if edge.dst_node is not None
        ]
        return {"nodes": nodes, "edges": edges}

    def _deserialize_scene(self, scene, data: dict, offset=(0.0, 0.0), remap_ids=False, select_new=False):
        if not remap_ids:
            scene.clear()
            scene.nodes.clear()
            scene.edges.clear()
            scene.temp_edge = None

        id_map = {}
        created_nodes = []

        for nd in data.get("nodes", []):
            old_id = nd["id"]
            new_id = f"n_{uuid.uuid4().hex[:6]}" if remap_ids else old_id
            id_map[old_id] = new_id

            node = NodeItem(nd["type"], new_id)
            node.value = nd.get("value", 0 if nd["type"] == "Input" else None)
            node.sync_field()
            node.setPos(QPointF(nd["x"] + offset[0], nd["y"] + offset[1]))
            node.setSelected(select_new)
            scene.addItem(node)
            scene.nodes[new_id] = node
            created_nodes.append(node)

        for ed in data.get("edges", []):
            src = scene.nodes.get(id_map.get(ed["src"], ed["src"]))
            dst = scene.nodes.get(id_map.get(ed["dst"], ed["dst"]))
            idx = ed.get("dst_idx", 0)
            if src and dst and not scene.input_has_edge(dst, idx):
                edge = EdgeItem(src, dst, idx)
                scene.addItem(edge)
                scene.edges.append(edge)

        evaluate_scene(scene)
        return created_nodes

    def _push_snapshot(self, view: NodeEditorView):
        state = self.tab_history.setdefault(id(view), {"undo": [], "redo": [], "path": None})
        snap = self._serialize_scene(view.scene_obj)
        if not state["undo"] or state["undo"][-1] != snap:
            state["undo"].append(snap)
            state["redo"].clear()

    # --- File Actions ---

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Circuit", "", "JSON Files (*.json);;All Files (*)"
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as exc:
            QMessageBox.critical(self, "Open Error", f"Failed to load file:\n{exc}")
            return

        view = self.new_tab(title=os.path.basename(path), initial_data=data)
        self.tab_history[id(view)]["path"] = path

    def save_file(self):
        view = self.current_view()
        if view is None:
            return
        state = self.tab_history.setdefault(id(view), {"undo": [], "redo": [], "path": None})
        path = state.get("path")
        if not path:
            path, _ = QFileDialog.getSaveFileName(
                self, "Save Circuit", "circuit.json", "JSON Files (*.json);;All Files (*)"
            )
            if not path:
                return
            if not path.endswith(".json"):
                path += ".json"

        data = self._serialize_scene(view.scene_obj)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as exc:
            QMessageBox.critical(self, "Save Error", f"Failed to save file:\n{exc}")
            return

        state["path"] = path
        self.tabs.setTabText(self.tabs.currentIndex(), os.path.basename(path))

    # --- Edit Actions ---

    def undo(self):
        view = self.current_view()
        if view is None:
            return
        state = self.tab_history.get(id(view))
        if not state or len(state["undo"]) <= 1:
            return
        current = state["undo"].pop()
        state["redo"].append(current)
        prev = state["undo"][-1]
        self._deserialize_scene(view.scene_obj, prev)

    def redo(self):
        view = self.current_view()
        if view is None:
            return
        state = self.tab_history.get(id(view))
        if not state or not state["redo"]:
            return
        nxt = state["redo"].pop()
        state["undo"].append(nxt)
        self._deserialize_scene(view.scene_obj, nxt)

    def _capture_selection(self, scene) -> dict:
        selected_nodes = [
            item for item in scene.selectedItems() if isinstance(item, NodeItem)
        ]
        selected_ids = {n.node_id for n in selected_nodes}
        nodes_data = [
            {
                "id": n.node_id,
                "type": n.node_type,
                "x": n.pos().x(),
                "y": n.pos().y(),
                "value": n.value,
            }
            for n in selected_nodes
        ]
        edges_data = [
            {
                "src": e.src_node.node_id,
                "dst": e.dst_node.node_id,
                "dst_idx": e.dst_input_idx,
            }
            for e in scene.edges
            if e.dst_node is not None
            and e.src_node.node_id in selected_ids
            and e.dst_node.node_id in selected_ids
        ]
        return {"nodes": nodes_data, "edges": edges_data}

    def copy_selection(self):
        view = self.current_view()
        if view is None:
            return
        payload = self._capture_selection(view.scene_obj)
        if payload["nodes"]:
            self.clipboard = payload

    def cut_selection(self):
        view = self.current_view()
        if view is None:
            return
        self.copy_selection()
        self.delete_selection()

    def paste_clipboard(self):
        view = self.current_view()
        if view is None or not self.clipboard:
            return
        scene = view.scene_obj
        scene.clearSelection()
        self._deserialize_scene(scene, self.clipboard, offset=(30.0, 30.0), remap_ids=True, select_new=True)
        self._push_snapshot(view)

    def delete_selection(self):
        view = self.current_view()
        if view is None:
            return
        scene = view.scene_obj
        selected = list(scene.selectedItems())
        if not selected:
            return

        nodes_to_remove = {item for item in selected if isinstance(item, NodeItem)}
        edges_to_remove = {item for item in selected if isinstance(item, EdgeItem)}

        for edge in list(scene.edges):
            if edge.src_node in nodes_to_remove or edge.dst_node in nodes_to_remove:
                edges_to_remove.add(edge)

        for edge in edges_to_remove:
            if edge in scene.edges:
                scene.edges.remove(edge)
            edge.detach()
            scene.removeItem(edge)

        for node in nodes_to_remove:
            scene.nodes.pop(node.node_id, None)
            scene.removeItem(node)

        evaluate_scene(scene)
        self._push_snapshot(view)

    # --- Theme ---

    def apply_theme(self, theme_name: str):
        app = QApplication.instance()
        if app is None:
            return
        self.current_theme = theme_name
        app.setStyleSheet(LIGHT_QSS if theme_name == "light" else DARK_QSS)

        # Keep canvas grid legible on theme switches
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, NodeEditorView):
                self._sync_scene_theme(widget)
       

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())