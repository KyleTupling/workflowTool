from typing import Optional

from PyQt5.QtWidgets import QGraphicsPathItem, QGraphicsItem
from PyQt5.QtGui import QPainter, QPen, QColor, QPainterPath
from PyQt5.QtCore import Qt, QPointF

from core.models import Connection, PinType
from gui.theme import Theme


class ConnectionItem(QGraphicsPathItem):
    """
    Visual representation of a connection between two pins.
    Draws a smooth bezier curve with color based on pin type.
    """

    def __init__(self, connection: Connection, parent: Optional[QGraphicsItem] = None):
        super().__init__(parent)
        self.connection = connection

        self._source_pos = QPointF(0, 0)
        self._target_pos = QPointF(0, 0)
        self._color = Theme.CONNECTION_COLOR_DEFAULT
        self._hovered = False

        self.setAcceptHoverEvents(True)
        self.setZValue(-1) # Draw behind nodes

        self._update_path()

    def set_color_from_pin_type(self, pin_type: PinType):
        """Set the connection color based on the source pin type."""
        self._color = Theme.get_pin_color(pin_type)
        self.update()
    
    def set_endpoints(self, source: QPointF, target: QPointF):
        """Update the connection endpoints."""
        self._source_pos = source
        self._target_pos = target
        self._update_path()
    
    def _update_path(self):
        """Recalculate the bezier path."""
        path = self._create_bezier_path(self._source_pos, self._target_pos)
        self.setPath(path)
    
    def _create_bezier_path(self, start: QPointF, end: QPointF) -> QPainterPath:
        """Create a smooth bezier curve between two points."""
        path = QPainterPath()
        path.moveTo(start)
        
        # Calculate control points for smooth curve
        dx = abs(end.x() - start.x())
        dy = abs(end.y() - start.y())
        
        # Adjust curvature based on distance
        ctrl_offset = max(dx * Theme.CONNECTION_CURVATURE, 50)
        
        # Control points extend horizontally from the endpoints
        ctrl1 = QPointF(start.x() + ctrl_offset, start.y())
        ctrl2 = QPointF(end.x() - ctrl_offset, end.y())
        
        path.cubicTo(ctrl1, ctrl2, end)
        
        return path
    
    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Determine line width
        width = Theme.CONNECTION_WIDTH_HOVER if self._hovered else Theme.CONNECTION_WIDTH
        
        # Draw the connection
        pen = QPen(self._color, width)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawPath(self.path())
    
    def hoverEnterEvent(self, event):
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)
    
    def hoverLeaveEvent(self, event):
        self._hovered = False
        self.update()
        super().hoverLeaveEvent(event)


class TempConnectionItem(QGraphicsPathItem):
    """
    Temporary connection shown while dragging from a pin.
    """
    
    def __init__(
        self, 
        start_pos: QPointF, 
        pin_type: PinType, 
        parent: Optional[QGraphicsItem] = None
    ):
        super().__init__(parent)
        
        self._start_pos = start_pos
        self._end_pos = start_pos
        self._color = Theme.get_pin_color(pin_type)
        self._valid = True
        self._from_output = True  # Whether dragging from an output pin
        
        self.setZValue(100)  # Draw on top
        
        self._update_path()
    
    @property
    def is_from_output(self) -> bool:
        return self._from_output
    
    @is_from_output.setter
    def is_from_output(self, value: bool):
        self._from_output = value
    
    def set_valid(self, valid: bool):
        """Set whether the current target is valid."""
        self._valid = valid
        self.update()
    
    def update_end_point(self, pos: QPointF):
        """Update the end position of the temp connection."""
        self._end_pos = pos
        self._update_path()
    
    def _update_path(self):
        """Recalculate the bezier path."""
        if self._from_output:
            start, end = self._start_pos, self._end_pos
        else:
            start, end = self._end_pos, self._start_pos
        
        path = QPainterPath()
        path.moveTo(start)
        
        dx = abs(end.x() - start.x())
        ctrl_offset = max(dx * Theme.CONNECTION_CURVATURE, 50)
        
        ctrl1 = QPointF(start.x() + ctrl_offset, start.y())
        ctrl2 = QPointF(end.x() - ctrl_offset, end.y())
        
        path.cubicTo(ctrl1, ctrl2, end)
        self.setPath(path)
    
    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Color based on validity
        if self._valid:
            color = self._color
        else:
            color = Theme.CONNECTION_COLOR_INVALID
        
        # Dashed line for temp connection
        pen = QPen(color, Theme.CONNECTION_WIDTH)
        pen.setStyle(Qt.DashLine)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawPath(self.path())