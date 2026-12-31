from PyQt6.QtWidgets import (
    QGraphicsItem, QGraphicsPathItem, QGraphicsProxyWidget, QLineEdit, QPushButton,
)
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPainterPath, QRegularExpressionValidator,
)
from PyQt6.QtCore import QRectF, QPointF, Qt, QRegularExpression, QTimer


NODE_INPUT_COUNTS = {
    "Input": 0,
    "NOT": 1,
    "Output": 1,
    "Write Output": 1,
    "AND": 2,
    "OR": 2,
    "NAND": 2,
    "NOR": 2,
    "XOR": 2,
    "XNOR": 2,
}


class NodeItem(QGraphicsItem):
    def __init__(self, node_type: str, node_id: str):
        super().__init__()
        self.node_type = node_type
        self.node_id = node_id
        self.input_count = NODE_INPUT_COUNTS.get(node_type, 2)
        self.has_output = node_type not in ("Output", "Write Output")
        self.value = 0 if node_type == "Input" else None
        self.status_text = ""
        self.edges = []

        self.width = 150
        self.height = max(76, 36 + max(self.input_count, 1) * 24)

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )

        # Real widgets embedded in the node body
        self.field = None
        if node_type == "Input":
            self.field = QLineEdit(str(self.value))
            self.field.setValidator(QRegularExpressionValidator(QRegularExpression("[01]")))
            self.field.setPlaceholderText("0 or 1")
            self.field.setStyleSheet("background:#18181b; color:#bbf7d0; border:1px solid #52525b;")
            self.field.textChanged.connect(self._on_text)
            self.field.returnPressed.connect(self.field.clearFocus)
            self._embed(self.field, 18, 40)
        elif node_type == "Write Output":
            self.height = 100
            button = QPushButton("Write .txt")
            button.setStyleSheet("background:#059669; color:white; border:none; border-radius:4px;")
            # Deferred so the file dialog opens after the click has finished
            button.clicked.connect(lambda: QTimer.singleShot(0, self._write))
            self._embed(button, 18, 66)

    def _embed(self, widget, x, y):
        widget.setFixedSize(114, 24)
        proxy = QGraphicsProxyWidget(self)
        proxy.setWidget(widget)
        proxy.setPos(x, y)

    def _on_text(self, text: str):
        new_value = int(text or 0)
        scene = self.scene()
        if new_value != self.value and scene is not None:
            self.value = new_value
            scene.input_changed()

    def sync_field(self):
        if self.field is not None:
            self.field.blockSignals(True)
            self.field.setText(str(int(bool(self.value))))
            self.field.blockSignals(False)

    def _write(self):
        self.scene().views()[0].write_output(self)

    def boundingRect(self) -> QRectF:
        return QRectF(-12, -2, self.width + 24, self.height + 4)

    def input_pos(self, index: int) -> QPointF:
        y = 44 + index * 24
        return self.mapToScene(-1, y)

    def output_pos(self) -> QPointF:
        return self.mapToScene(self.width + 1, self.height / 2)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            for edge in list(self.edges):
                edge.update_path()
        return super().itemChange(change, value)

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Body
        border_color = QColor("#4ade80") if self.isSelected() else QColor("#52525b")
        painter.setPen(QPen(border_color, 2))
        painter.setBrush(QBrush(QColor("#27272a")))
        painter.drawRoundedRect(0, 0, self.width, self.height, 8, 8)

        # Header
        painter.setPen(QPen(QColor("#f4f4f5")))
        painter.setBrush(QBrush(QColor("#3f3f46")))
        painter.drawRoundedRect(0, 0, self.width, 28, 8, 8)

        painter.setFont(QFont("Sans", 9, QFont.Weight.Bold))
        painter.drawText(QRectF(10, 4, self.width - 20, 22), self.node_type)

        # Value / status readout inside body
        painter.setFont(QFont("Sans", 9))
        if self.node_type != "Input" and self.status_text:
            painter.setPen(QColor("#e4e4e7"))
            painter.drawText(QRectF(18, 36, self.width - 28, 24), self.status_text)

        # Input sockets (left)
        painter.setBrush(QBrush(QColor("#60a5fa")))
        painter.setPen(QPen(QColor("#e4e4e7"), 1.5))
        for i in range(self.input_count):
            y = 44 + i * 24
            painter.drawEllipse(-6, y - 5, 10, 10)

        # Output socket (right)
        if self.has_output:
            painter.setBrush(QBrush(QColor("#f59e0b")))
            y = int(self.height / 2)
            painter.drawEllipse(self.width - 4, y - 5, 10, 10)


class EdgeItem(QGraphicsPathItem):
    def __init__(self, src_node: NodeItem, dst_node=None, dst_input_idx=0, is_temp=False):
        super().__init__()
        self.src_node = src_node
        self.dst_node = dst_node
        self.dst_input_idx = dst_input_idx
        self.is_temp = is_temp
        self.temp_end = src_node.output_pos()

        color = QColor("#94a3b8") if is_temp else QColor("#38bdf8")
        style = Qt.PenStyle.DashLine if is_temp else Qt.PenStyle.SolidLine
        self.setPen(QPen(color, 2.5, style))
        self.setZValue(-1)

        self.src_node.edges.append(self)
        if self.dst_node is not None:
            self.dst_node.edges.append(self)
        self.update_path()

    def update_path(self):
        start = self.src_node.output_pos()
        end = self.dst_node.input_pos(self.dst_input_idx) if self.dst_node else self.temp_end

        dx = abs(end.x() - start.x()) * 0.5
        ctrl1 = QPointF(start.x() + max(dx, 40), start.y())
        ctrl2 = QPointF(end.x() - max(dx, 40), end.y())

        path = QPainterPath(start)
        path.cubicTo(ctrl1, ctrl2, end)
        self.setPath(path)

    def detach(self):
        if self in self.src_node.edges:
            self.src_node.edges.remove(self)
        if self.dst_node and self in self.dst_node.edges:
            self.dst_node.edges.remove(self)