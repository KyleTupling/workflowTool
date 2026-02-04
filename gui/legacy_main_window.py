"""
gui/main_window.py  ─  The main PyQt5 application window.

Responsibilities:
    • Left panel   → Palette (auto-populated from discovered classes)
    • Centre       → Canvas (drag-drop nodes, draw connections, pan/zoom)
    • Right panel  → Property editor for the selected node
    • Top bar      → File & flow actions (New, Save, Load, Export Code, Run)

Run standalone:
    cd flowmap_tool
    python -m gui.main_window
"""

import sys
import os
import json
import math

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox,
    QCheckBox, QScrollArea, QSizePolicy, QFileDialog, QMessageBox,
    QAction, QMenu, QMenuBar, QToolBar, QStatusBar, QGraphicsView,
    QGraphicsScene, QGraphicsWidget, QGraphicsRectItem, QGraphicsEllipseItem,
    QGraphicsProxyWidget, QGraphicsItem, QGraphicsPathItem,
)
from PyQt5.QtCore import (
    Qt, QRectF, QPointF, QPoint, QSize, pyqtSignal, pyqtSlot,
)
from PyQt5.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QDrag, QPixmap,
    QPainterPath, QPainterPathStroker, QCursor, QIcon,
)

# ---------------------------------------------------------------------------
# Project-local imports
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.discovery import discover_classes, registry_to_dict
from core.ir import FlowGraph, FlowNode, FlowEdge, Condition


# ===========================================================================
# Colour palette helpers
# ===========================================================================

DARK_BG      = "#1E1E2E"
PANEL_BG     = "#181825"
NODE_BG      = "#313244"
NODE_BORDER  = "#585B70"
TEXT_COLOR   = "#CDD6F4"
TEXT_DIM     = "#A6ADC8"
ACCENT       = "#89B4FA"
ACCENT_DIM   = "#585B70"
EDGE_COLOR   = "#A6ADC8"
EDGE_HOVER   = "#89B4FA"
PORT_RADIUS  = 7
PORT_COLOR   = "#A6ADC8"
PORT_HOVER   = "#89B4FA"
SELECT_GLOW  = "#89B4FA"


def hex_to_qcolor(h: str) -> QColor:
    return QColor(h.lstrip("#"))


def _point_dist(a: QPointF, b: QPointF) -> float:
    """Euclidean distance between two QPointF.  (QPointF has no .length().)"""
    return math.hypot(a.x() - b.x(), a.y() - b.y())


# ===========================================================================
# Flow-canvas node  (QGraphicsWidget)
# ===========================================================================

class FlowCanvasNode(QGraphicsWidget):
    """
    A draggable, selectable node on the canvas.

    Signals
    -------
    node_selected(str)   – emitted with node_id when clicked
    node_moved(str)      – emitted with node_id after drag
    port_drag_start(str, QPointF, str)  – (node_id, scene-pos, "out")
    port_drag_end(str, QPointF, str)    – (node_id, scene-pos, "in")
    """

    node_selected   = pyqtSignal(str)
    node_moved      = pyqtSignal(str)
    port_drag_start = pyqtSignal(str, object, str)   # id, pos, port_type
    port_drag_end   = pyqtSignal(str, object, str)

    WIDTH  = 170
    HEIGHT = 60
    PORT_R = PORT_RADIUS

    def __init__(self, node_id: str, class_name: str, display_name: str,
                 color: str = "#4A90D9", parent=None):
        super().__init__(parent)
        self.node_id      = node_id
        self.class_name   = class_name
        self.display_name = display_name
        self.node_color   = hex_to_qcolor(color)
        self._selected    = False

        self.setFlag(QGraphicsItem.ItemIsMovable)
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges)
        self.setCursor(Qt.OpenHandCursor)
        self.setZValue(1)

        # CRITICAL: QGraphicsWidget uses size() — not boundingRect() —
        # for its event-coordinate system.  Without this, event.pos()
        # is mapped into a 0×0 box and every click lands at (0,0).
        self.setGeometry(QRectF(0, 0, self.WIDTH, self.HEIGHT))

    # ------------------------------------------------------------------
    # Geometry helpers  (used by edge routing)
    # ------------------------------------------------------------------

    def input_port_pos(self) -> QPointF:
        """Scene-coords of the LEFT (input) port."""
        return self.mapToScene(QPointF(0, self.HEIGHT / 2))

    def output_port_pos(self) -> QPointF:
        """Scene-coords of the RIGHT (output) port."""
        return self.mapToScene(QPointF(self.WIDTH, self.HEIGHT / 2))

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------

    def boundingRect(self) -> QRectF:
        # Must enclose shadow (offset +3,+3) as well as both ports.
        # Top-left:  x = -PORT_R,  y = 0
        # Bottom-right: x = WIDTH + PORT_R,  y = HEIGHT + 3  (shadow)
        return QRectF(-self.PORT_R, 0,
                      self.WIDTH + self.PORT_R + 3,
                      self.HEIGHT + 3)

    def shape(self) -> QPainterPath:
        """Hit-test region: body rect + both port circles."""
        s = QPainterPath()
        s.addRoundedRect(QRectF(0, 0, self.WIDTH, self.HEIGHT), 8, 8)
        # input port  – centre (0, HEIGHT/2)
        s.addEllipse(QPointF(0, self.HEIGHT / 2), self.PORT_R + 2, self.PORT_R + 2)
        # output port – centre (WIDTH, HEIGHT/2)
        s.addEllipse(QPointF(self.WIDTH, self.HEIGHT / 2), self.PORT_R + 2, self.PORT_R + 2)
        return s

    def paint(self, painter: QPainter, option, widget=None):
        # --- shadow ---
        painter.save()
        shadow = QPen(QColor(0, 0, 0, 60), 0)
        painter.setPen(shadow)
        painter.setBrush(QColor(0, 0, 0, 40))
        painter.drawRoundedRect(QRectF(3, 3, self.WIDTH, self.HEIGHT), 8, 8)
        painter.restore()

        # --- body ---
        painter.save()
        body_rect = QRectF(0, 0, self.WIDTH, self.HEIGHT)
        border_color = QColor(SELECT_GLOW) if self._selected else QColor(NODE_BORDER)
        border_width = 2.2 if self._selected else 1.2
        painter.setPen(QPen(border_color, border_width, Qt.SolidLine))
        painter.setBrush(QBrush(QColor(NODE_BG)))
        painter.drawRoundedRect(body_rect, 8, 8)
        painter.restore()

        # --- colour accent bar (top) ---
        painter.save()
        painter.setPen(QPen(Qt.NoPen))
        painter.setBrush(self.node_color)
        # Clip to the full node rounded rect so the bar's top corners
        # are trimmed to match the node border radius.
        clip_path = QPainterPath()
        clip_path.addRoundedRect(QRectF(0, 0, self.WIDTH, self.HEIGHT), 8, 8)
        painter.setClipPath(clip_path, Qt.ReplaceClip)
        painter.drawRect(QRectF(0, 0, self.WIDTH, 18))
        painter.restore()

        # --- category label (on accent bar) ---
        painter.save()
        painter.setFont(QFont("Segoe UI", 7, QFont.Bold))
        painter.setPen(QColor(255, 255, 255, 200))
        painter.drawText(QRectF(8, 2, self.WIDTH - 16, 14), Qt.AlignLeft | Qt.AlignVCenter,
                         self.class_name)
        painter.restore()

        # --- display name ---
        painter.save()
        painter.setFont(QFont("Segoe UI", 9, QFont.Medium))
        painter.setPen(QColor(TEXT_COLOR))
        painter.drawText(QRectF(8, 18, self.WIDTH - 16, self.HEIGHT - 22),
                         Qt.AlignLeft | Qt.AlignVCenter, self.display_name)
        painter.restore()

        # --- ports ---
        self._paint_port(painter, QPointF(0, self.HEIGHT / 2), "in")
        self._paint_port(painter, QPointF(self.WIDTH, self.HEIGHT / 2), "out")

    def _paint_port(self, painter: QPainter, pos: QPointF, kind: str):
        painter.save()
        r = self.PORT_R
        painter.setPen(QPen(QColor(NODE_BG), 2))
        painter.setBrush(QBrush(QColor(PORT_COLOR)))
        painter.drawEllipse(pos, r, r)
        painter.restore()

    # ------------------------------------------------------------------
    # Interaction
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.pos()
            # check if click is on a port
            out_local = QPointF(self.WIDTH, self.HEIGHT / 2)
            in_local  = QPointF(0,         self.HEIGHT / 2)
            if _point_dist(pos, out_local) < self.PORT_R + 4:
                self.port_drag_start.emit(self.node_id, self.output_port_pos(), "out")
                # Ignore — do NOT accept.  Letting it bubble means the
                # view's mousePressEvent fires too, which is where the
                # rubber-band state is set up.
                event.ignore()
                return
            if _point_dist(pos, in_local) < self.PORT_R + 4:
                self.port_drag_end.emit(self.node_id, self.input_port_pos(), "in")
                event.ignore()
                return
            self.node_selected.emit(self.node_id)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.node_moved.emit(self.node_id)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.node_moved.emit(self.node_id)
        return super().itemChange(change, value)

    def set_selected(self, val: bool):
        self._selected = val
        self.update()


# ===========================================================================
# Edge item  (bezier curve drawn on the scene)
# ===========================================================================

class FlowEdgeItem(QGraphicsPathItem):
    """A curved arrow connecting two FlowCanvasNodes."""

    def __init__(self, edge_id: str, parent=None):
        super().__init__(parent)
        self.edge_id = edge_id
        self._selected = False
        self._hit_shape = None          # cached stroked path for shape()
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setZValue(2)               # above nodes (1), below rubber-band (5)
        self.setPen(QPen(QColor(EDGE_COLOR), 2, Qt.SolidLine))
        self.setBrush(QBrush(Qt.NoBrush))
        self.setCursor(Qt.PointingHandCursor)

    def update_path(self, start: QPointF, end: QPointF):
        """Redraw the bezier from *start* to *end* (scene coords)."""
        path = QPainterPath(start)
        # control points: horizontal tangent at both ends
        dx = max(abs(end.x() - start.x()) * 0.5, 40)
        ctrl2 = QPointF(end.x() - dx, end.y())   # P2 – 2nd control point
        path.cubicTo(
            start.x() + dx, start.y(),
            ctrl2.x(),      ctrl2.y(),
            end.x(),        end.y(),
        )
        self.setPath(path)
        self._hit_shape = None          # invalidate cached stroked shape
        # Cache P2 and P3 so paint() can compute the arrowhead tangent
        # without pointAtT (which does not exist in PyQt5).
        self._arrow_end  = end
        self._arrow_ctrl = ctrl2

    def paint(self, painter, option, widget=None):
        color = QColor(EDGE_HOVER) if self._selected else QColor(EDGE_COLOR)
        painter.setPen(QPen(color, 2.2 if self._selected else 1.8, Qt.SolidLine))
        painter.drawPath(self.path())

        # arrowhead at end
        # Tangent at t=1 of a cubic Bézier is 3*(P3 − P2).  We only
        # need the direction, so (end − ctrl2) suffices.
        end  = getattr(self, '_arrow_end',  self.path().currentPosition())
        near = getattr(self, '_arrow_ctrl', end)   # fallback = no arrow
        dx   = end.x() - near.x()
        dy   = end.y() - near.y()
        length = math.hypot(dx, dy) or 1
        dx /= length; dy /= length
        arrow_len = 10
        arrow_w   = 5
        p1 = QPointF(end.x() - arrow_len * dx - arrow_w * dy,
                      end.y() - arrow_len * dy + arrow_w * dx)
        p2 = QPointF(end.x() - arrow_len * dx + arrow_w * dy,
                      end.y() - arrow_len * dy - arrow_w * dx)
        painter.setBrush(QBrush(color))
        painter.setPen(QPen(Qt.NoPen))
        tri = QPainterPath()
        tri.moveTo(end)
        tri.lineTo(p1)
        tri.lineTo(p2)
        tri.closeSubpath()
        painter.drawPath(tri)

    def shape(self) -> QPainterPath:
        """
        Return a fat stroked version of the curve for hit-testing.

        QPainterPathItem.shape() defaults to the *filled* area of the
        path.  Our path has NoBrush so the filled area is empty and
        clicks never land on it.  We stroke it with a 12 px pen here
        so the hit region is a generous band around the visible 2 px
        line — comfortable to click without pixel-hunting.
        """
        if self._hit_shape is None:
            stroker = QPainterPathStroker()
            stroker.setWidth(12)        # 6 px each side of centre line
            self._hit_shape = stroker.createStroke(self.path())
        return self._hit_shape

    def set_selected(self, val: bool):
        self._selected = val
        self.update()


# ===========================================================================
# Temporary drag-edge (rubber-band while user drags from a port)
# ===========================================================================

class DragEdgeItem(QGraphicsPathItem):
    def __init__(self):
        super().__init__()
        self.setZValue(5)
        self.setPen(QPen(QColor(ACCENT), 1.8, Qt.DashLine))
        self.setBrush(QBrush(Qt.NoBrush))

    def update_path(self, start: QPointF, end: QPointF):
        path = QPainterPath(start)
        dx   = max(abs(end.x() - start.x()) * 0.5, 40)
        path.cubicTo(start.x() + dx, start.y(),
                     end.x()   - dx, end.y(),
                     end.x(),        end.y())
        self.setPath(path)


# ===========================================================================
# Canvas  (QGraphicsView + QGraphicsScene)
# ===========================================================================

class FlowCanvas(QGraphicsView):
    """
    The central drawing area.

    Signals
    -------
    node_dropped(str, QPointF)   – class_name + scene position
    node_selected(str)
    edge_created(str, str)       – source_node_id, target_node_id
    background_clicked()
    """

    node_dropped       = pyqtSignal(str, object)
    node_selected      = pyqtSignal(str)
    edge_created       = pyqtSignal(str, str)
    edge_selected      = pyqtSignal(str)   # edge_id
    background_clicked = pyqtSignal()
    node_moved_update  = pyqtSignal(str)   # fires continuously during drag

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        # Appearance
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self.setStyleSheet(f"background-color: {DARK_BG}; border: none;")
        self.setAcceptDrops(True)

        # Zoom & pan state
        self._scale = 1.0
        self._pan_start = None

        # Nodes / edges tracked here for quick lookup
        self._nodes: dict[str, FlowCanvasNode] = {}
        self._edges: dict[str, FlowEdgeItem]   = {}

        # Drag-edge rubber band
        self._drag_edge: DragEdgeItem | None   = None
        self._drag_source_id: str | None       = None

    # ------------------------------------------------------------------
    # Add / remove graph items
    # ------------------------------------------------------------------

    def add_node(self, flow_node: FlowNode, display_name: str, color: str) -> FlowCanvasNode:
        canvas_node = FlowCanvasNode(
            node_id      = flow_node.node_id,
            class_name   = flow_node.class_name,
            display_name = display_name,
            color        = color,
        )
        canvas_node.setPos(QPointF(flow_node.position["x"], flow_node.position["y"]))
        self._scene.addItem(canvas_node)
        self._nodes[flow_node.node_id] = canvas_node

        # wire signals
        canvas_node.node_selected.connect(self.node_selected)
        canvas_node.node_moved.connect(self._on_node_moved)
        canvas_node.port_drag_start.connect(self._on_port_drag_start)
        # port_drag_end is not connected here; edge completion is handled
        # in mouseReleaseEvent which hit-tests against all input ports.

        return canvas_node

    def remove_node(self, node_id: str):
        item = self._nodes.pop(node_id, None)
        if item:
            self._scene.removeItem(item)

    def add_edge(self, edge: FlowEdge) -> FlowEdgeItem:
        src = self._nodes.get(edge.source_id)
        tgt = self._nodes.get(edge.target_id)
        if not src or not tgt:
            return None
        item = FlowEdgeItem(edge.edge_id)
        item.update_path(src.output_port_pos(), tgt.input_port_pos())
        self._scene.addItem(item)
        self._edges[edge.edge_id] = item
        return item

    def remove_edge(self, edge_id: str):
        item = self._edges.pop(edge_id, None)
        if item:
            self._scene.removeItem(item)

    def refresh_edges(self, edges: list[FlowEdge]):
        """Re-route all edges (call after any node moves)."""
        for edge in edges:
            item = self._edges.get(edge.edge_id)
            src  = self._nodes.get(edge.source_id)
            tgt  = self._nodes.get(edge.target_id)
            if item and src and tgt:
                item.update_path(src.output_port_pos(), tgt.input_port_pos())

    def clear(self):
        self._scene.clear()
        self._nodes.clear()
        self._edges.clear()

    def deselect_all(self):
        for n in self._nodes.values():
            n.set_selected(False)
        for e in self._edges.values():
            e.set_selected(False)

    def select_node(self, node_id: str):
        self.deselect_all()
        n = self._nodes.get(node_id)
        if n:
            n.set_selected(True)

    # ------------------------------------------------------------------
    # Drag & drop from palette
    # ------------------------------------------------------------------

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event):
        if event.mimeData().hasText():
            class_name = event.mimeData().text()
            pos        = self.mapToScene(event.pos())
            self.node_dropped.emit(class_name, pos)
            event.acceptProposedAction()

    # ------------------------------------------------------------------
    # Port dragging (rubber-band edge)
    # ------------------------------------------------------------------

    def _on_port_drag_start(self, node_id: str, scene_pos, port_type: str):
        if port_type != "out":
            return
        self._drag_source_id = node_id
        self._drag_edge = DragEdgeItem()
        self._drag_edge.update_path(scene_pos, scene_pos)
        self._scene.addItem(self._drag_edge)
        # Flag is set; mouseMoveEvent / mouseReleaseEvent check it.
        # No grabMouse — the view receives events normally because
        # the node's mousePressEvent calls event.ignore().

    def mouseMoveEvent(self, event):
        if self._drag_edge:
            src_node = self._nodes.get(self._drag_source_id)
            if src_node:
                self._drag_edge.update_path(
                    src_node.output_port_pos(),
                    self.mapToScene(event.pos()),
                )
            event.accept()
            return
        # --- pan with middle button ---
        if self._pan_start is not None:
            delta = event.pos() - self._pan_start
            self._pan_start = event.pos()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag_edge:
            # check if we landed on an input port
            pos   = self.mapToScene(event.pos())
            for nid, node in self._nodes.items():
                if nid == self._drag_source_id:
                    continue
                if _point_dist(pos, node.input_port_pos()) < PORT_RADIUS + 8:
                    self.edge_created.emit(self._drag_source_id, nid)
                    break
            self._scene.removeItem(self._drag_edge)
            self._drag_edge      = None
            self._drag_source_id = None
            event.accept()
            return
        if self._pan_start is not None:
            self._pan_start = None
            self.setCursor(Qt.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MiddleButton:
            self._pan_start = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        # If a port-drag was just started (signal fired synchronously
        # before we get here), consume the press so the node doesn't
        # also begin an ItemIsMovable drag.
        if self._drag_edge is not None:
            event.accept()
            return
        # Route click based on what was hit
        item = self.itemAt(event.pos())
        if isinstance(item, FlowEdgeItem):
            # Edge click — emit directly from the view (signals on
            # QGraphicsPathItem subclasses don't work reliably in PyQt5).
            self.edge_selected.emit(item.edge_id)
            event.accept()
            return
        if item is None:
            self.background_clicked.emit()
        super().mousePressEvent(event)

    # ------------------------------------------------------------------
    # Zoom (mouse wheel)
    # ------------------------------------------------------------------

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self._scale *= factor
        self._scale  = max(0.25, min(self._scale, 4.0))
        self.scale(factor, factor)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _on_node_moved(self, node_id: str):
        """Called continuously while a node is dragged.  Refresh edges so
        they stay attached."""
        # We emit a second signal that the main window listens to for
        # updating the IR.  Edge refresh happens here directly because
        # we have access to the canvas items.
        canvas_node = self._nodes.get(node_id)
        if canvas_node:
            # Update every edge that touches this node
            for edge_id, edge_item in self._edges.items():
                # We don't store source/target on the item, so just
                # re-route all edges — cheap for typical node counts.
                pass
        # Emit so MainWindow can update IR positions
        self.node_moved_update.emit(node_id)


# ===========================================================================
# Palette panel  (left side)
# ===========================================================================

class PalettePanel(QWidget):
    """
    Lists discovered classes grouped by category.
    Items are draggable onto the canvas.
    """

    def __init__(self, registry: dict, parent=None):
        super().__init__(parent)
        self.registry = registry
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        # title
        title = QLabel("NODE PALETTE")
        title.setStyleSheet(f"color: {TEXT_DIM}; font-size: 11px; font-weight: bold; "
                            f"letter-spacing: 1px; padding-bottom: 4px;")
        layout.addWidget(title)

        # search box
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search…")
        self._search.setStyleSheet(
            f"QLineEdit {{ background: {NODE_BG}; border: 1px solid {ACCENT_DIM}; "
            f"border-radius: 5px; color: {TEXT_COLOR}; padding: 4px 8px; font-size: 12px; }}"
            f"QLineEdit:focus {{ border-color: {ACCENT}; }}"
        )
        self._search.textChanged.connect(self._on_search)
        layout.addWidget(self._search)

        # scrollable area for category groups
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        container = QWidget()
        container.setStyleSheet(f"background: transparent;")
        self._group_layout = QVBoxLayout(container)
        self._group_layout.setContentsMargins(0, 0, 0, 0)
        self._group_layout.setSpacing(6)
        scroll.setWidget(container)
        layout.addWidget(scroll)

        self._populate()

    # ------------------------------------------------------------------

    def _populate(self, filter_text: str = ""):
        # clear
        while self._group_layout.count():
            child = self._group_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        # group by category
        groups: dict[str, list] = {}
        for info in self.registry.values():
            if filter_text.lower() not in info["display_name"].lower() and \
               filter_text.lower() not in info["class_name"].lower():
                continue
            groups.setdefault(info["category"], []).append(info)

        for cat in sorted(groups):
            # category header
            header = QLabel(cat.upper())
            header.setStyleSheet(
                f"color: {TEXT_DIM}; font-size: 10px; font-weight: bold; "
                f"letter-spacing: 1px; padding: 4px 4px 2px 4px;"
            )
            self._group_layout.addWidget(header)

            for info in groups[cat]:
                btn = PaletteItem(info)
                self._group_layout.addWidget(btn)

        self._group_layout.addStretch()

    def _on_search(self, text: str):
        self._populate(text)


class PaletteItem(QWidget):
    """A single draggable item in the palette."""

    def __init__(self, info: dict, parent=None):
        super().__init__(parent)
        self.info = info
        # Drag is handled manually in mouseMoveEvent via QDrag

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(8)

        # colour dot
        dot = QLabel()
        dot.setFixedSize(12, 12)
        dot.setStyleSheet(f"background: {info['color']}; border-radius: 6px;")
        layout.addWidget(dot)

        # name + description
        text_col = QWidget()
        text_layout = QVBoxLayout(text_col)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(0)

        name_lbl = QLabel(info["display_name"])
        name_lbl.setStyleSheet(f"color: {TEXT_COLOR}; font-size: 12px; font-weight: 500;")
        text_layout.addWidget(name_lbl)

        desc_lbl = QLabel(info["description"][:50])
        desc_lbl.setStyleSheet(f"color: {TEXT_DIM}; font-size: 10px;")
        text_layout.addWidget(desc_lbl)

        layout.addWidget(text_col, stretch=1)

        self.setStyleSheet(
            f"PaletteItem {{ background: {NODE_BG}; border-radius: 6px; "
            f"border: 1px solid transparent; }}"
            f"PaletteItem:hover {{ border-color: {ACCENT_DIM}; background: #3a3a4e; }}"
        )
        self.setToolTip(f"{info['class_name']}\n{info['description']}")

    # ------------------------------------------------------------------
    # Drag
    # ------------------------------------------------------------------

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            drag = QDrag(self)
            from PyQt5.QtCore import QMimeData
            mime = QMimeData()
            mime.setText(self.info["class_name"])
            drag.setMimeData(mime)
            drag.exec_(Qt.CopyAction)

    def mousePressEvent(self, event):
        self._drag_start_pos = event.pos()
        super().mousePressEvent(event)


# ===========================================================================
# Property editor  (right side)
# ===========================================================================

class PropertyPanel(QWidget):
    """
    Shows / edits the parameters of the currently selected node.

    Signals
    -------
    params_changed(str, dict)  – node_id, updated params dict
    """
    params_changed    = pyqtSignal(str, dict)
    condition_changed = pyqtSignal(str, object)   # edge_id, Condition

    def __init__(self, registry: dict, parent=None):
        super().__init__(parent)
        self.registry   = registry
        self._node_id   = None
        self._edge_id   = None        # set when an edge is selected
        self._widgets   = {}          # param_name -> QWidget
        self._build_ui()

    def _build_ui(self):
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(6)

        title = QLabel("PROPERTIES")
        title.setStyleSheet(f"color: {TEXT_DIM}; font-size: 11px; font-weight: bold; "
                            f"letter-spacing: 1px; padding-bottom: 2px;")
        self._layout.addWidget(title)

        self._content_widget = QWidget()
        self._content_layout = QVBoxLayout(self._content_widget)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(6)
        self._layout.addWidget(self._content_widget)

        self._layout.addStretch()

        # empty-state label
        self._empty_label = QLabel("Select a node to edit")
        self._empty_label.setStyleSheet(f"color: {TEXT_DIM}; font-size: 12px; font-style: italic;")
        self._layout.addWidget(self._empty_label)

    def show_node(self, node_id: str, class_name: str, current_params: dict):
        """Populate the panel for the given node."""
        self._node_id = node_id
        self._widgets.clear()
        self._empty_label.setVisible(False)

        # clear content
        while self._content_layout.count():
            child = self._content_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        info = self.registry.get(class_name)
        if not info:
            return

        # node name header
        header = QLabel(info["display_name"])
        header.setStyleSheet(
            f"color: {TEXT_COLOR}; font-size: 13px; font-weight: bold; "
            f"padding: 4px; background: {NODE_BG}; border-radius: 5px;"
        )
        self._content_layout.addWidget(header)

        # one widget per param
        for p in info["params"]:
            row = QWidget()
            row_layout = QVBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(2)

            # label
            lbl = QLabel(f"{p['name']}" + (" *" if p["required"] else ""))
            lbl.setStyleSheet(f"color: {TEXT_DIM}; font-size: 11px; font-weight: 500;")
            row_layout.addWidget(lbl)

            value = current_params.get(p["name"], p["default"])
            widget = self._make_widget(p, value)
            row_layout.addWidget(widget)
            self._widgets[p["name"]] = widget

            self._content_layout.addWidget(row)

        self._content_layout.addStretch()

    # ------------------------------------------------------------------
    # Edge / condition editor
    # ------------------------------------------------------------------

    def show_edge(self, edge_id: str, condition: "Condition",
                  upstream_result_fields: list[str]):
        """
        Populate the panel with a condition editor for *edge_id*.

        upstream_result_fields – the Result field names of the source
        node (shown as a hint so the user knows what to put in the
        expression).
        """
        self._node_id  = None
        self._edge_id  = edge_id
        self._widgets.clear()
        self._empty_label.setVisible(False)

        # clear existing content
        while self._content_layout.count():
            child = self._content_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        style_base = (
            f"background: {NODE_BG}; border: 1px solid {ACCENT_DIM}; "
            f"border-radius: 5px; color: {TEXT_COLOR}; padding: 3px 6px; font-size: 12px;"
        )
        style_focus = f"QWidget:focus {{ border-color: {ACCENT}; }}"

        # ── header ────────────────────────────────────────────────────
        header = QLabel("EDGE CONDITION")
        header.setStyleSheet(
            f"color: {TEXT_COLOR}; font-size: 13px; font-weight: bold; "
            f"padding: 4px; background: {NODE_BG}; border-radius: 5px;"
        )
        self._content_layout.addWidget(header)

        # ── condition type dropdown ───────────────────────────────────
        self._add_label("Condition type")
        type_combo = QComboBox()
        type_combo.addItems([
            "always",
            "repeat_n",
            "repeat_while",
            "if_gt",
            "if_lt",
            "if_eq",
        ])
        idx = type_combo.findText(condition.condition_type)
        if idx >= 0:
            type_combo.setCurrentIndex(idx)
        type_combo.setStyleSheet(
            f"QComboBox {{ {style_base} }}"
            f"QComboBox::drop-down {{ border: none; }}"
            f"QComboBox::menu {{ background: {NODE_BG}; }}"
        )
        type_combo.currentTextChanged.connect(self._on_condition_change)
        self._content_layout.addWidget(type_combo)
        self._widgets["condition_type"] = type_combo

        # ── repeat_count (visible only for repeat_n) ─────────────────
        self._add_label("Repeat count")
        count_spin = QSpinBox()
        count_spin.setRange(1, 10000)
        count_spin.setValue(condition.repeat_count)
        count_spin.setStyleSheet(f"QSpinBox {{ {style_base} }} {style_focus}")
        count_spin.valueChanged.connect(self._on_condition_change)
        self._content_layout.addWidget(count_spin)
        self._widgets["repeat_count"] = count_spin

        # ── max_iterations (visible only for repeat_while) ───────────
        self._add_label("Max iterations (safety cap)")
        max_spin = QSpinBox()
        max_spin.setRange(1, 100000)
        max_spin.setValue(condition.max_iterations)
        max_spin.setStyleSheet(f"QSpinBox {{ {style_base} }} {style_focus}")
        max_spin.valueChanged.connect(self._on_condition_change)
        self._content_layout.addWidget(max_spin)
        self._widgets["max_iterations"] = max_spin

        # ── expression text field ─────────────────────────────────────
        self._add_label("Expression")
        expr_line = QLineEdit(condition.expression or "")
        expr_line.setPlaceholderText("e.g.  result.value > 50")
        expr_line.setStyleSheet(f"QLineEdit {{ {style_base} }} {style_focus}")
        expr_line.textChanged.connect(self._on_condition_change)
        self._content_layout.addWidget(expr_line)
        self._widgets["expression"] = expr_line

        # ── hint: available Result fields ─────────────────────────────
        if upstream_result_fields:
            hint_text = "Available:  " + ",  ".join(
                f"result.{f}" for f in upstream_result_fields
                if f != "timestamp"
            )
        else:
            hint_text = "No Result fields known for the source node."
        hint = QLabel(hint_text)
        hint.setStyleSheet(
            f"color: {ACCENT}; font-size: 10px; font-style: italic; "
            f"padding: 2px 0; qproperty-alignment: AlignLeft;"
        )
        hint.setWordWrap(True)
        self._content_layout.addWidget(hint)

        # ── visibility toggle based on current type ──────────────────
        self._update_condition_visibility()
        self._content_layout.addStretch()

    def _add_label(self, text: str):
        """Helper: insert a small dim label into the content layout."""
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {TEXT_DIM}; font-size: 11px; font-weight: 500;")
        self._content_layout.addWidget(lbl)

    def _update_condition_visibility(self):
        """Show/hide repeat_count, max_iterations, expression based on type."""
        ctype = self._widgets.get("condition_type")
        if not ctype:
            return
        t = ctype.currentText()

        # repeat_count only for repeat_n
        self._widgets["repeat_count"].setVisible(t == "repeat_n")
        # max_iterations only for repeat_while
        self._widgets["max_iterations"].setVisible(t == "repeat_while")
        # expression for everything except always and repeat_n
        self._widgets["expression"].setVisible(t not in ("always", "repeat_n"))

        # Also hide/show their labels — they are the widget directly
        # above each spinner/line-edit in the layout.  We tag them by
        # walking the layout; simpler: just show expression for repeat_n
        # too if user wants a label (it's harmless).  Keep it simple:
        # expression is hidden only for "always".
        self._widgets["expression"].setVisible(t != "always")

    def _on_condition_change(self):
        """Rebuild a Condition from current widget state and emit."""
        if self._edge_id is None:
            return
        self._update_condition_visibility()
        from core.ir import Condition
        cond = Condition(
            condition_type  = self._widgets["condition_type"].currentText(),
            expression      = self._widgets["expression"].text() or None,
            max_iterations  = self._widgets["max_iterations"].value(),
            repeat_count    = self._widgets["repeat_count"].value(),
        )
        self.condition_changed.emit(self._edge_id, cond)

    def clear(self):
        self._node_id = None
        self._edge_id = None
        self._widgets.clear()
        while self._content_layout.count():
            child = self._content_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        self._empty_label.setVisible(True)

    def _make_widget(self, param_info: dict, value) -> QWidget:
        """Return an appropriate input widget based on type annotation / default."""
        annotation = param_info.get("annotation") or ""
        default    = param_info.get("default")
        style_base = (
            f"background: {NODE_BG}; border: 1px solid {ACCENT_DIM}; "
            f"border-radius: 5px; color: {TEXT_COLOR}; padding: 3px 6px; font-size: 12px;"
        )
        style_focus = f"QWidget:focus {{ border-color: {ACCENT}; }}"

        if annotation == "<class 'bool'>" or isinstance(default, bool):
            cb = QCheckBox()
            cb.setChecked(bool(value))
            cb.setStyleSheet(f"color: {TEXT_COLOR}; font-size: 12px;")
            cb.toggled.connect(lambda _: self._emit_change())
            return cb

        if isinstance(default, int) or annotation == "<class 'int'>":
            sp = QSpinBox()
            sp.setRange(-99999, 99999)
            sp.setValue(int(value) if value is not None else 0)
            sp.setStyleSheet(f"QSpinBox {{ {style_base} }} {style_focus}")
            sp.valueChanged.connect(lambda _: self._emit_change())
            return sp

        if isinstance(default, float) or annotation == "<class 'float'>":
            sp = QDoubleSpinBox()
            sp.setRange(-99999.0, 99999.0)
            sp.setDecimals(4)
            sp.setValue(float(value) if value is not None else 0.0)
            sp.setStyleSheet(f"QDoubleSpinBox {{ {style_base} }} {style_focus}")
            sp.valueChanged.connect(lambda _: self._emit_change())
            return sp

        # fallback: text field
        le = QLineEdit(str(value) if value is not None else "")
        le.setStyleSheet(f"QLineEdit {{ {style_base} }} {style_focus}")
        le.textChanged.connect(lambda _: self._emit_change())
        return le

    def _emit_change(self):
        if self._node_id is None:
            return
        params = {}
        for name, widget in self._widgets.items():
            if isinstance(widget, QCheckBox):
                params[name] = widget.isChecked()
            elif isinstance(widget, QSpinBox):
                params[name] = widget.value()
            elif isinstance(widget, QDoubleSpinBox):
                params[name] = widget.value()
            elif isinstance(widget, QLineEdit):
                params[name] = widget.text()
        self.params_changed.emit(self._node_id, params)


# ===========================================================================
# Main window
# ===========================================================================

class FlowMapMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        # --------------- discover classes ---------------
        self.registry_raw   = discover_classes()          # ClassInfo objects
        self.registry       = registry_to_dict(self.registry_raw)  # plain dicts

        # --------------- IR graph ---------------
        self.graph = FlowGraph(name="My Flow")

        # --------------- UI ---------------
        self.setWindowTitle("FlowMap – Workflow Designer")
        self.setMinimumSize(1200, 720)
        self._build_menu()
        self._build_toolbar()
        self._build_body()
        self._build_status_bar()
        self._apply_global_style()

        # --------------- wire signals ---------------
        self.canvas.node_dropped.connect(self._on_node_dropped)
        self.canvas.node_selected.connect(self._on_node_selected)
        self.canvas.edge_created.connect(self._on_edge_created)
        self.canvas.edge_selected.connect(self._on_edge_selected)
        self.canvas.background_clicked.connect(self._on_bg_clicked)
        self.prop_panel.condition_changed.connect(self._on_condition_changed)
        self.canvas.node_moved_update.connect(self._on_node_moved_update)
        self.prop_panel.params_changed.connect(self._on_params_changed)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_menu(self):
        bar = self.menuBar()
        bar.setStyleSheet(
            f"QMenuBar {{ background: {PANEL_BG}; color: {TEXT_COLOR}; "
            f"font-size: 13px; padding: 2px 8px; }}"
            f"QMenuBar::item:selected {{ background: {NODE_BG}; }}"
            f"QMenu {{ background: {PANEL_BG}; border: 1px solid {ACCENT_DIM}; "
            f"border-radius: 6px; color: {TEXT_COLOR}; }}"
            f"QMenu::item:selected {{ background: {NODE_BG}; }}"
        )

        # File
        file_menu = bar.addMenu("File")
        file_menu.addAction("New Flow",  self._action_new)
        file_menu.addAction("Save Flow…", self._action_save)
        file_menu.addAction("Load Flow…", self._action_load)
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close)

        # Flow
        flow_menu = bar.addMenu("Flow")
        flow_menu.addAction("Export Python…", self._action_export_code)
        flow_menu.addAction("Run Flow",       self._action_run)
        flow_menu.addSeparator()
        flow_menu.addAction("Delete Selected", self._action_delete_selected)

    def _build_toolbar(self):
        tb = self.addToolBar("Main")
        tb.setStyleSheet(
            f"QToolBar {{ background: {PANEL_BG}; border-bottom: 1px solid {ACCENT_DIM}; "
            f"spacing: 4px; padding: 4px 12px; }}"
            f"QPushButton {{ background: {NODE_BG}; color: {TEXT_COLOR}; border: 1px solid "
            f"{ACCENT_DIM}; border-radius: 5px; padding: 4px 14px; font-size: 12px; }}"
            f"QPushButton:hover {{ border-color: {ACCENT}; }}"
            f"QPushButton:pressed {{ background: #45475a; }}"
        )
        tb.setMovable(False)

        for text, slot in [("＋ New", self._action_new),
                           ("💾 Save", self._action_save),
                           ("📂 Load", self._action_load),
                           ("📄 Export Code", self._action_export_code),
                           ("▶ Run", self._action_run)]:
            btn = QPushButton(text)
            btn.clicked.connect(slot)
            tb.addWidget(btn)

    def _build_body(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- Left palette ---
        palette_wrapper = QWidget()
        palette_wrapper.setFixedWidth(240)
        palette_wrapper.setStyleSheet(f"background: {PANEL_BG}; border-right: 1px solid {ACCENT_DIM};")
        pw_layout = QVBoxLayout(palette_wrapper)
        pw_layout.setContentsMargins(0, 0, 0, 0)
        self.palette_panel = PalettePanel(self.registry)
        pw_layout.addWidget(self.palette_panel)
        main_layout.addWidget(palette_wrapper)

        # --- Centre canvas ---
        self.canvas = FlowCanvas()
        main_layout.addWidget(self.canvas, stretch=1)

        # --- Right properties ---
        prop_wrapper = QWidget()
        prop_wrapper.setFixedWidth(240)
        prop_wrapper.setStyleSheet(f"background: {PANEL_BG}; border-left: 1px solid {ACCENT_DIM};")
        prw_layout = QVBoxLayout(prop_wrapper)
        prw_layout.setContentsMargins(0, 0, 0, 0)
        self.prop_panel = PropertyPanel(self.registry)
        prw_layout.addWidget(self.prop_panel)
        main_layout.addWidget(prop_wrapper)

    def _build_status_bar(self):
        self.status = self.statusBar()
        self.status.setStyleSheet(
            f"QStatusBar {{ background: {PANEL_BG}; color: {TEXT_DIM}; "
            f"font-size: 11px; border-top: 1px solid {ACCENT_DIM}; padding: 2px 8px; }}"
        )
        self.status.showMessage(f"Loaded {len(self.registry)} node classes  •  "
                                f"Categories: {', '.join(sorted(set(i['category'] for i in self.registry.values())))}")

    def _apply_global_style(self):
        self.setStyleSheet(f"QMainWindow {{ background: {DARK_BG}; }}")

    # ------------------------------------------------------------------
    # Canvas event handlers
    # ------------------------------------------------------------------

    def _on_node_dropped(self, class_name: str, pos):
        """A node was dropped from the palette onto the canvas."""
        info = self.registry.get(class_name)
        if not info:
            return
        default_params = {p["name"]: p["default"] for p in info["params"]}
        flow_node = self.graph.add_node(
            class_name = class_name,
            position   = {"x": pos.x(), "y": pos.y()},
            **default_params,
        )
        self.canvas.add_node(flow_node, info["display_name"], info["color"])
        self.status.showMessage(f"Added  {info['display_name']}")

    def _on_node_selected(self, node_id: str):
        """A node on the canvas was clicked."""
        # find in IR
        node = self._find_node(node_id)
        if node:
            self.canvas.select_node(node_id)
            self.prop_panel.show_node(node_id, node.class_name, node.params)
            self.status.showMessage(f"Selected  {node.class_name}")
        # refresh edges (positions may have shifted during drag)
        self.canvas.refresh_edges(self.graph.edges)

    def _on_bg_clicked(self):
        self.canvas.deselect_all()
        self.prop_panel.clear()
        self.status.showMessage("")

    def _on_edge_selected(self, edge_id: str):
        """An edge was clicked — show its condition editor."""
        # find the IR edge
        edge = None
        for e in self.graph.edges:
            if e.edge_id == edge_id:
                edge = e
                break
        if not edge:
            return

        # highlight it on canvas, deselect nodes
        self.canvas.deselect_all()
        edge_item = self.canvas._edges.get(edge_id)
        if edge_item:
            edge_item.set_selected(True)

        # figure out what Result fields the source node exposes
        src_node = self._find_node(edge.source_id)
        upstream_fields: list[str] = []
        if src_node:
            info = self.registry_raw.get(src_node.class_name)
            if info and info.cls:
                upstream_fields = info.cls.result_fields()

        self.prop_panel.show_edge(edge_id, edge.condition, upstream_fields)
        self.status.showMessage(
            f"Edge  {edge.source_id[:8]}… → {edge.target_id[:8]}…  |  "
            f"condition: {edge.condition.condition_type}"
        )

    def _on_condition_changed(self, edge_id: str, condition):
        """Property panel updated an edge's condition — write it to IR."""
        for e in self.graph.edges:
            if e.edge_id == edge_id:
                e.condition = condition
                self.status.showMessage(
                    f"Condition updated: {condition.condition_type}"
                    + (f"  |  {condition.expression}" if condition.expression else "")
                )
                return

    def _on_node_moved_update(self, node_id: str):
        """Node is being dragged — keep IR position in sync and re-route edges."""
        canvas_node = self.canvas._nodes.get(node_id)
        if canvas_node:
            ir_node = self._find_node(node_id)
            if ir_node:
                pos = canvas_node.pos()
                ir_node.position = {"x": pos.x(), "y": pos.y()}
        self.canvas.refresh_edges(self.graph.edges)

    def _on_edge_created(self, src_id: str, tgt_id: str):
        """User completed a drag from an output port to an input port."""
        # prevent duplicate
        for e in self.graph.edges:
            if e.source_id == src_id and e.target_id == tgt_id:
                return
        edge = self.graph.add_edge(src_id, tgt_id)
        self.canvas.add_edge(edge)
        self.status.showMessage(f"Connected  {src_id[:8]}… → {tgt_id[:8]}…")

    def _on_params_changed(self, node_id: str, params: dict):
        """Property panel updated a node's params."""
        node = self._find_node(node_id)
        if node:
            node.params = params

    # ------------------------------------------------------------------
    # Actions (menu / toolbar)
    # ------------------------------------------------------------------

    def _action_new(self):
        self.graph = FlowGraph(name="New Flow")
        self.canvas.clear()
        self.prop_panel.clear()
        self.status.showMessage("New flow created")

    def _action_save(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Flow", "", "Flow JSON (*.json)")
        if path:
            with open(path, "w") as f:
                f.write(self.graph.to_json())
            self.status.showMessage(f"Saved  →  {path}")

    def _action_load(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load Flow", "", "Flow JSON (*.json)")
        if not path:
            return
        try:
            with open(path) as f:
                self.graph = FlowGraph.from_json(f.read())
            self._rebuild_canvas()
            self.status.showMessage(f"Loaded  ←  {path}")
        except Exception as exc:
            QMessageBox.critical(self, "Load Error", str(exc))

    def _action_export_code(self):
        """Generate a Python script from the current IR and save it."""
        code = self._generate_code()
        path, _ = QFileDialog.getSaveFileName(self, "Export Python", "flow_script.py", "Python (*.py)")
        if path:
            with open(path, "w") as f:
                f.write(code)
            self.status.showMessage(f"Exported  →  {path}")

    def _action_run(self):
        """Naive topological execution (no loops yet — stub for future)."""
        from collections import deque
        order = self._topological_sort()
        if order is None:
            QMessageBox.warning(self, "Run", "Cycle detected — cannot run.")
            return
        results: dict[str, object] = {}
        for nid in order:
            node = self._find_node(nid)
            if not node:
                continue
            info = self.registry_raw.get(node.class_name)
            if not info:
                continue
            cls = info.cls
            try:
                instance = cls(**node.params)
                # gather inputs
                inputs = {}
                for edge in self.graph.edges:
                    if edge.target_id == nid and edge.source_id in results:
                        inputs["input_data"] = results[edge.source_id]
                result = instance.execute(**inputs)
                results[nid] = result
            except Exception as exc:
                QMessageBox.critical(self, "Run Error",
                                     f"Error in {node.class_name}:\n{exc}")
                return
        QMessageBox.information(self, "Run Complete",
                                "\n".join(f"{k[:8]}…  →  {v}" for k, v in results.items()))

    def _action_delete_selected(self):
        """Delete whichever node is currently selected."""
        for n in self.canvas._nodes.values():
            if n._selected:
                self.graph.remove_node(n.node_id)
                self.canvas.remove_node(n.node_id)
                # remove edges from canvas too
                self.canvas._edges = {eid: item for eid, item in self.canvas._edges.items()
                                      if self.graph.edges}  # simplified
                self.prop_panel.clear()
                self.canvas.refresh_edges(self.graph.edges)
                self.status.showMessage("Node deleted")
                return

    # ------------------------------------------------------------------
    # Code generation  (IR → Python source)
    # ------------------------------------------------------------------

    def _generate_code(self) -> str:
        """
        Produce a standalone Python script that, when run, executes
        the current flow in topological order.  Condition expressions
        reference ``result.<field>`` — the generated code binds
        ``result`` to the Result instance returned by each execute().
        """
        order = self._topological_sort() or [n.node_id for n in self.graph.nodes]

        lines = [
            '\"\"\"',
            f' Auto-generated flow script: {self.graph.name}',
            ' Generated by FlowMap',
            '\"\"\"',
            "",
            "import sys, os",
            "sys.path.insert(0, os.path.dirname(__file__))",
            "",
        ]

        # imports
        imported = set()
        for nid in order:
            node = self._find_node(nid)
            if node and node.class_name not in imported:
                info = self.registry.get(node.class_name)
                if info:
                    lines.append(f"from measurements.examples import {node.class_name}")
                    imported.add(node.class_name)
        lines += ["", "", "def run_flow():"]

        # nodes
        lines.append("    results = {}   # nid -> Result instance")
        for i, nid in enumerate(order):
            node = self._find_node(nid)
            if not node:
                continue
            var  = f"step_{i}"
            params_str = ", ".join(f"{k}={repr(v)}" for k, v in node.params.items())
            lines.append("")
            lines.append(f"    # -- {node.class_name} --")
            lines.append(f"    {var} = {node.class_name}({params_str})")

            # gather input
            has_input = False
            for edge in self.graph.edges:
                if edge.target_id == nid:
                    if edge.source_id in order:
                        lines.append(f"    {var}_input = results['{edge.source_id}']")
                        has_input = True
                        break

            # find condition on incoming edge
            cond = None
            for edge in self.graph.edges:
                if edge.target_id == nid and edge.condition.condition_type != "always":
                    cond = edge.condition
                    break

            # helper: the execute call (with or without input)
            exec_call = (f"{var}.execute(input_data={var}_input)"
                         if has_input else f"{var}.execute()")

            if cond and cond.condition_type == "repeat_n":
                lines.append(f"    for _i in range({cond.repeat_count}):")
                lines.append(f"        result = {exec_call}")
                lines.append(f"    results['{nid}'] = result")

            elif cond and cond.condition_type == "repeat_while":
                lines.append(f"    for _i in range({cond.max_iterations}):")
                lines.append(f"        result = {exec_call}")
                lines.append(f"        if not ({cond.expression}):")
                lines.append(f"            break")
                lines.append(f"    results['{nid}'] = result")

            elif cond and cond.condition_type in ("if_gt", "if_lt", "if_eq"):
                lines.append(f"    result = {exec_call}")
                if cond.expression:
                    lines.append(f"    results['{nid}'] = result if ({cond.expression}) else None")
                else:
                    lines.append(f"    results['{nid}'] = result")

            else:
                # always / default — run once, bind result for any
                # downstream expression that might reference it
                lines.append(f"    results['{nid}'] = {exec_call}")
                lines.append(f"    result = results['{nid}']")

            lines.append("    print(f\"" + node.class_name + " -> {results['" + nid + "']}\"")

        lines += ["", "    return results", "", "",
                  'if __name__ == "__main__":', "    run_flow()"]
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _find_node(self, node_id: str) -> FlowNode | None:
        for n in self.graph.nodes:
            if n.node_id == node_id:
                return n
        return None

    def _rebuild_canvas(self):
        """Re-create all canvas items from the current IR graph."""
        self.canvas.clear()
        self.prop_panel.clear()
        for node in self.graph.nodes:
            info = self.registry.get(node.class_name)
            if info:
                self.canvas.add_node(node, info["display_name"], info["color"])
        for edge in self.graph.edges:
            self.canvas.add_edge(edge)

    def _topological_sort(self) -> list[str] | None:
        """Kahn's algorithm.  Returns None if a cycle is detected."""
        from collections import deque
        node_ids  = {n.node_id for n in self.graph.nodes}
        in_degree = {nid: 0 for nid in node_ids}
        adj       = {nid: [] for nid in node_ids}
        for e in self.graph.edges:
            if e.source_id in node_ids and e.target_id in node_ids:
                adj[e.source_id].append(e.target_id)
                in_degree[e.target_id] += 1
        queue  = deque(nid for nid, deg in in_degree.items() if deg == 0)
        order  = []
        while queue:
            nid = queue.popleft()
            order.append(nid)
            for tgt in adj[nid]:
                in_degree[tgt] -= 1
                if in_degree[tgt] == 0:
                    queue.append(tgt)
        return order if len(order) == len(node_ids) else None


# ===========================================================================
# Entry point
# ===========================================================================

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")                 # cross-platform look
    window = FlowMapMainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()