import uuid
from PyQt6.QtWidgets import QGraphicsScene, QGraphicsView, QFileDialog, QMessageBox
from PyQt6.QtGui import QPainter, QPen, QColor, QTransform
from PyQt6.QtCore import Qt, QLine, QPointF
from nodes import NodeItem, EdgeItem
from evaluator import evaluate_scene


class NodeScene(QGraphicsScene):
    def __init__(self, grid_size=24):
        super().__init__()
        self.grid_size = grid_size
        self.nodes = {}
        self.edges = []
        self.temp_edge = None
        self.setSceneRect(-2000, -2000, 4000, 4000)
        self._bg_color = QColor("#18181b")
        self._grid_color = QColor("#27272a")
        self._bg_color = QColor("#18181b")
        self._grid_color = QColor("#27272a")

    def add_node(self, node_type: str, pos: QPointF):
        node_id = f"n_{uuid.uuid4().hex[:6]}"
        node = NodeItem(node_type, node_id)
        node.setPos(pos)
        self.addItem(node)
        self.nodes[node_id] = node
        evaluate_scene(self)
        return node

    def find_node_at(self, pos: QPointF):
        item = self.itemAt(pos, QTransform())
        while item is not None and not isinstance(item, NodeItem):
            item = item.parentItem()
        return item

    def find_output_node(self, pos: QPointF, radius=14):
        for node in self.nodes.values():
            if node.has_output and (node.output_pos() - pos).manhattanLength() <= radius:
                return node
        return None

    def find_input_slot(self, pos: QPointF, radius=14):
        for node in self.nodes.values():
            for idx in range(node.input_count):
                if (node.input_pos(idx) - pos).manhattanLength() <= radius:
                    return node, idx
        return None, None

    def input_has_edge(self, dst_node, dst_input_idx) -> bool:
        return any(
            e.dst_node is dst_node and e.dst_input_idx == dst_input_idx
            for e in self.edges
        )

    def drawBackground(self, painter: QPainter, rect):
        painter.fillRect(rect, self._bg_color)

        left = int(rect.left()) - (int(rect.left()) % self.grid_size)
        top = int(rect.top()) - (int(rect.top()) % self.grid_size)

        lines = []
        x = left
        while x < rect.right():
            lines.append(QLine(x, int(rect.top()), x, int(rect.bottom())))
            x += self.grid_size

        y = top
        while y < rect.bottom():
            lines.append(QLine(int(rect.left()), y, int(rect.right()), y))
            y += self.grid_size

        painter.setPen(QPen(self._grid_color, 1))
        painter.drawLines(lines)


class NodeEditorView(QGraphicsView):
    def __init__(self):
        self.scene_obj = NodeScene()
        super().__init__(self.scene_obj)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setAcceptDrops(True)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self._press_pos = None
        self._clicked_input_node = None

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-qabstractitemmodeldatalist"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event):
        source = event.source()
        if source is not None and hasattr(source, "currentItem") and source.currentItem():
            node_type = source.currentItem().text()
            scene_pos = self.mapToScene(event.position().toPoint())
            self.scene_obj.add_node(node_type, scene_pos)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())

            # 1. Start a wire if pressed near an amber output socket
            src_node = self.scene_obj.find_output_node(pos)
            if src_node is not None:
                self.scene_obj.temp_edge = EdgeItem(src_node, is_temp=True)
                self.scene_obj.addItem(self.scene_obj.temp_edge)
                event.accept()
                return

            # 2. Remember if the press started on an Input node body (for click-to-toggle)
            node = self.scene_obj.find_node_at(pos)
            self._press_pos = pos
            self._clicked_input_node = node if (node and node.node_type == "Input") else None

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.scene_obj.temp_edge is not None:
            pos = self.mapToScene(event.position().toPoint())
            self.scene_obj.temp_edge.temp_end = pos
            self.scene_obj.temp_edge.update_path()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())

            # Finish wiring if we were dragging a temp edge
            if self.scene_obj.temp_edge is not None:
                temp = self.scene_obj.temp_edge
                self.scene_obj.temp_edge = None
                dst_node, dst_idx = self.scene_obj.find_input_slot(pos)

                valid = (
                    dst_node is not None
                    and dst_node is not temp.src_node
                    and not self.scene_obj.input_has_edge(dst_node, dst_idx)
                )
                self.scene_obj.removeItem(temp)
                temp.detach()

                if valid:
                    edge = EdgeItem(temp.src_node, dst_node, dst_idx)
                    self.scene_obj.addItem(edge)
                    self.scene_obj.edges.append(edge)
                    evaluate_scene(self.scene_obj)

                event.accept()
                return

            # Toggle Input value only if it was a clean click (not a drag)
            if self._clicked_input_node is not None and self._press_pos is not None:
                if (pos - self._press_pos).manhattanLength() < 6:
                    node = self._clicked_input_node
                    node.value = 0 if int(bool(node.value)) == 1 else 1
                    evaluate_scene(self.scene_obj)
            self._clicked_input_node = None
            self._press_pos = None

        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            node = self.scene_obj.find_node_at(pos)
            if node is not None and node.node_type == "Write Output":
                evaluate_scene(self.scene_obj)
                path, _ = QFileDialog.getSaveFileName(
                    self,
                    "Save Output",
                    "output.txt",
                    "Text Files (*.txt);;All Files (*)",
                )
                if path:
                    if not path.endswith(".txt"):
                        path += ".txt"
                    content = f"{node.node_id} ({node.node_type}): {node.status_text}\n"
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(content)
                    QMessageBox.information(self, "Saved", f"Wrote output to:\n{path}")
                event.accept()
                return
        super().mouseDoubleClickEvent(event)