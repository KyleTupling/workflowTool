from typing import Dict, Optional, List

from PyQt5.QtWidgets import (
    QGraphicsItem, QGraphicsRectItem, QGraphicsTextItem,
    QGraphicsDropShadowEffect, QStyleOptionGraphicsItem, QStyle
)
from PyQt5.QtGui import (
    QPainter, QPen, QBrush, QColor, QPainterPath, 
    QLinearGradient, QFont
)
from PyQt5.QtCore import Qt, QRectF, QPointF, pyqtSignal, QObject

from core.models import NodeInstance, PinDefinition, PinDirection, PinType, NodeType
from gui.theme import Theme
from gui.graphics.pin_item import PinItem


class NodeSignals(QObject):
    """
    Signals for node interactions.
    """
    moved = pyqtSignal(str, float, float)    # node_id, x, y
    selected_changed = pyqtSignal(str, bool) # node_id, selected
    double_clicked = pyqtSignal(str)         # node_id


class NodeItem(QGraphicsItem):
    """
    Visual representation of a node in the workflow.
    Contains header, body, and pins.
    """

    def __init__(self, node_instance: NodeInstance, parent: Optional[QGraphicsItem] = None):
        super().__init__(parent)

        self.node_instance = node_instance
        self.signals = NodeSignals()

        # Pin items mapped by pin ID
        self.input_pins: Dict[str, PinItem] = {}
        self.output_pins: Dict[str, PinItem] = {}

        # Setup flags
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)

        # Position
        self.setPos(node_instance.x, node_instance.y)

        # Calculate dimensions and create children
        self._calculate_size()
        self._create_pins()
        self._create_title()

        # Add shadow effect
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(15)
        shadow.setColor(Theme.NODE_SHADOW_COLOR)
        shadow.setOffset(Theme.NODE_SHADOW_OFFSET, Theme.NODE_SHADOW_OFFSET)
        self.setGraphicsEffect(shadow)

    def _calculate_size(self):
        """
        Calculate the node dimensions based on content.
        """
        defn = self.node_instance.definition

        # Count pins
        input_count = len(defn.input_pins)
        output_count = len(defn.output_pins)
        max_pins = max(input_count, output_count, 1)

        # Calculate height
        self._header_height = Theme.NODE_HEADER_HEIGHT
        pins_height = max_pins * Theme.NODE_PIN_SPACING + Theme.NODE_PADDING
        self._height = self._header_height + pins_height

        # Calculate width based on title and pin labels
        font = Theme.get_node_font()
        from PyQt5.QtGui import QFontMetrics
        fm = QFontMetrics(font)
        title_width = fm.horizontalAdvance(defn.name) + Theme.NODE_PADDING * 2
        
        pin_font = Theme.get_pin_font()
        pin_fm = QFontMetrics(pin_font)
        
        max_input_width = 0
        for pin in defn.input_pins:
            max_input_width = max(max_input_width, pin_fm.horizontalAdvance(pin.name))
        
        max_output_width = 0
        for pin in defn.output_pins:
            max_output_width = max(max_output_width, pin_fm.horizontalAdvance(pin.name))
        
        pins_width = max_input_width + max_output_width + Theme.NODE_PADDING * 4 + Theme.PIN_RADIUS * 4
        
        self._width = max(Theme.NODE_MIN_WIDTH, title_width, pins_width)

    def _create_title(self):
        """
        Create the title text item.
        """
        defn = self.node_instance.definition

        self._title = QGraphicsTextItem(self)
        self._title.setPlainText(defn.name)
        self._title.setFont(Theme.get_node_font())
        self._title.setDefaultTextColor(Theme.TEXT_COLOR)

        # Center title in header
        title_rect = self._title.boundingRect()
        title_x = (self._width - title_rect.width()) / 2
        title_y = (self._header_height - title_rect.height()) / 2
        self._title.setPos(title_x, title_y)

    def _create_pins(self):
        """
        Create pin items for all pins.
        """
        defn = self.node_instance.definition

        # Input pins on the left
        y_offset = self._header_height + Theme.NODE_PADDING
        for i, pin_def in enumerate(defn.input_pins):
            pin_item = PinItem(pin_def, self)
            pin_item.setPos(0, y_offset + i * Theme.NODE_PIN_SPACING)
            self.input_pins[pin_def.id] = pin_item

        # Output pins on the right
        for i, pin_def in enumerate(defn.output_pins):
            pin_item = PinItem(pin_def, self)
            pin_item.setPos(self._width, y_offset + i * Theme.NODE_PIN_SPACING)
            self.output_pins[pin_def.id] = pin_item

    def get_pin_item(self, pin_id: str) -> Optional[PinItem]:
        """
        Get a pin item by ID.
        """
        if pin_id in self.input_pins:
            return self.input_pins[pin_id]
        return self.output_pins.get(pin_id)
    
    def get_all_pins(self) -> List[PinItem]:
        """Get all pin items."""
        return list(self.input_pins.values()) + list(self.output_pins.values())
    
    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self._width, self._height)
    
    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addRoundedRect(self.boundingRect(), Theme.NODE_CORNER_RADIUS, Theme.NODE_CORNER_RADIUS)
        return path
    
    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        
        defn = self.node_instance.definition
        rect = self.boundingRect()
        is_selected = option.state & QStyle.State_Selected
        
        # Get node color from definition or type
        if defn.color:
            accent_color = QColor(defn.color)
        else:
            accent_color = Theme.get_node_type_color(defn.node_type)
        
        # === Draw main body ===
        body_path = QPainterPath()
        body_path.addRoundedRect(rect, Theme.NODE_CORNER_RADIUS, Theme.NODE_CORNER_RADIUS)
        
        # Background
        bg_color = Theme.NODE_BACKGROUND_SELECTED if is_selected else Theme.NODE_BACKGROUND
        painter.fillPath(body_path, QBrush(bg_color))
        
        # === Draw header ===
        header_rect = QRectF(0, 0, self._width, self._header_height)
        header_path = QPainterPath()
        header_path.setFillRule(Qt.WindingFill)
        
        # Top rounded corners only
        header_path.addRoundedRect(
            0, 0, self._width, self._header_height + Theme.NODE_CORNER_RADIUS,
            Theme.NODE_CORNER_RADIUS, Theme.NODE_CORNER_RADIUS
        )
        header_path.addRect(0, self._header_height, self._width, Theme.NODE_CORNER_RADIUS)
        
        # Header gradient
        gradient = QLinearGradient(0, 0, 0, self._header_height)
        gradient.setColorAt(0, accent_color.lighter(110))
        gradient.setColorAt(1, accent_color.darker(110))
        
        # Clip to header area
        painter.save()
        painter.setClipRect(header_rect)
        painter.fillPath(header_path, QBrush(gradient))
        painter.restore()
        
        # === Draw border ===
        if is_selected:
            pen = QPen(Theme.NODE_BORDER_SELECTED, Theme.NODE_BORDER_WIDTH_SELECTED)
        else:
            pen = QPen(Theme.NODE_BORDER, Theme.NODE_BORDER_WIDTH)
        
        painter.setPen(pen)
        painter.drawPath(body_path)
        
        # Header separator line
        painter.setPen(QPen(Theme.NODE_BORDER, 1))
        painter.drawLine(0, self._header_height, self._width, self._header_height)
    
    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            # Update model position
            pos = value
            self.node_instance.x = pos.x()
            self.node_instance.y = pos.y()
            self.signals.moved.emit(self.node_instance.id, pos.x(), pos.y())
        
        elif change == QGraphicsItem.ItemSelectedHasChanged:
            self.node_instance.selected = value
            self.signals.selected_changed.emit(self.node_instance.id, value)
            self.update()
        
        return super().itemChange(change, value)
    
    def mouseDoubleClickEvent(self, event):
        self.signals.double_clicked.emit(self.node_instance.id)
        super().mouseDoubleClickEvent(event)
    
    def contextMenuEvent(self, event):
        # Will be handled by the scene
        event.ignore()