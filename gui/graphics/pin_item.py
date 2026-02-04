from typing import Optional

from PyQt5.QtWidgets import (
    QGraphicsItem, QGraphicsEllipseItem, QGraphicsTextItem,
    QGraphicsDropShadowEffect
)
from PyQt5.QtGui import QPainter, QPen, QBrush, QColor, QPainterPath
from PyQt5.QtCore import Qt, QRectF, QPointF, pyqtSignal, QObject

from core.models import PinDefinition, PinDirection, PinType
from gui.theme import Theme


class PinSignals(QObject):
    """
    Signals for pin interactions.
    """
    drag_started = pyqtSignal(object)       # PinItem
    drag_ended = pyqtSignal(object, object) # PinItem, QPointF
    hovered = pyqtSignal(object, bool)      # PinItem, is_hovering


class PinItem(QGraphicsItem):
    """
    Visual representation of a pin on a node.
    Handles connection dragging and hover states.
    """

    def __init__(self, pin_def: PinDefinition, parent: Optional[QGraphicsItem] = None):
        super().__init__(parent)
        
        self.pin_def = pin_def
        self.signals = PinSignals()

        self._connected = False
        self._hovered = False
        self._dragging = False

        # Visual properties
        self._radius = Theme.PIN_RADIUS
        self._color = Theme.get_pin_color(pin_def.pin_type)

        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, False)

        # Create label
        self._label = QGraphicsTextItem(self)
        self._label.setPlainText(pin_def.name)
        self._label.setFont(Theme.get_pin_font())
        self._label.setDefaultTextColor(Theme.TEXT_COLOR)
        self._position_label()

    def _position_label(self):
        """
        Position the label relative to the pin.
        """
        label_rect = self._label.boundingRect()

        if self.pin_def.direction == PinDirection.INPUT:
            # Label to the right of the pin
            self._label.setPos(self._radius + 6, -label_rect.height() / 2)
        else:
            # Label to the left of the pin
            self._label.setPos(-label_rect.width() - self._radius - 6, -label_rect.height() / 2)

    @property
    def connected(self) -> bool:
        return self._connected
    
    @connected.setter
    def connected(self, value: bool):
        self._connected = value
        self.update()

    def boundingRect(self) -> QRectF:
        r = self._radius + 4 # Extra padding for hover state
        return QRectF(-r, -r, r * 2, r * 2)

    def shape(self) -> QPainterPath:
        """Shape for hit testing - slightly larger than visual."""
        path = QPainterPath()
        path.addEllipse(self.boundingRect())
        return path
    
    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Determine radius based on hover state
        radius = Theme.PIN_HOVER_RADIUS if self._hovered else self._radius
        
        # Draw pin based on type
        if self.pin_def.pin_type == PinType.EXECUTION:
            # Execution pins are arrow/diamond shaped
            self._draw_execution_pin(painter, radius)
        else:
            # Other pins are circular
            self._draw_circular_pin(painter, radius)

    def _draw_circular_pin(self, painter: QPainter, radius: float):
        """Draw a circular pin."""
        rect = QRectF(-radius, -radius, radius * 2, radius * 2)
        
        # Border
        pen = QPen(self._color, Theme.PIN_BORDER_WIDTH)
        painter.setPen(pen)
        
        # Fill when connected or hovered
        if self._connected or self._hovered:
            painter.setBrush(QBrush(self._color))
        else:
            painter.setBrush(QBrush(Theme.NODE_BACKGROUND))
        
        painter.drawEllipse(rect)
    
    def _draw_execution_pin(self, painter: QPainter, radius: float):
        """Draw an execution pin (arrow shape)."""
        # Create arrow/chevron shape pointing right for output, left for input
        path = QPainterPath()
        
        if self.pin_def.direction == PinDirection.OUTPUT:
            # Arrow pointing right
            path.moveTo(-radius, -radius)
            path.lineTo(radius * 0.5, 0)
            path.lineTo(-radius, radius)
            path.lineTo(-radius * 0.3, 0)
            path.closeSubpath()
        else:
            # Arrow pointing left (into the node)
            path.moveTo(radius, -radius)
            path.lineTo(-radius * 0.5, 0)
            path.lineTo(radius, radius)
            path.lineTo(radius * 0.3, 0)
            path.closeSubpath()
        
        pen = QPen(self._color, Theme.PIN_BORDER_WIDTH)
        painter.setPen(pen)
        
        if self._connected or self._hovered:
            painter.setBrush(QBrush(self._color))
        else:
            painter.setBrush(QBrush(Theme.NODE_BACKGROUND))

        painter.drawPath(path)

    def get_scene_pos(self) -> QPointF:
        """Get the center position of this pin in scene coordinates."""
        return self.scenePos()
    
    def hoverEnterEvent(self, event):
        self._hovered = True
        self.signals.hovered.emit(self, True)
        self.update()
        super().hoverEnterEvent(event)
    
    def hoverLeaveEvent(self, event):
        self._hovered = False
        self.signals.hovered.emit(self, False)
        self.update()
        super().hoverLeaveEvent(event)
    
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self.signals.drag_started.emit(self)
            event.accept()
        else:
            super().mousePressEvent(event)
    
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            scene_pos = event.scenePos()
            self.signals.drag_ended.emit(self, scene_pos)
            event.accept()
        else:
            super().mouseReleaseEvent(event)
    
    def mouseMoveEvent(self, event):
        # Let the scene handle the visual feedback during drag
        if self._dragging:
            # The scene will draw the temp connection
            pass
        super().mouseMoveEvent(event)