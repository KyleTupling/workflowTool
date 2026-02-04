from typing import Dict, Optional, Tuple, List
from PyQt5.QtWidgets import (
    QGraphicsScene, QGraphicsItem, QGraphicsRectItem,
    QApplication
)
from PyQt5.QtGui import QPainter, QPen, QBrush, QColor
from PyQt5.QtCore import Qt, QObject, QPointF, QRectF, pyqtSignal

from core.models import (
    WorkflowModel, NodeInstance, NodeDefinition, Connection,
    PinDirection, PinType, NodeType
)
from core.registry import NodeRegistry, create_parameter_node
from gui.theme import Theme
from gui.graphics.node_item import NodeItem
from gui.graphics.pin_item import PinItem
from gui.graphics.connection_item import ConnectionItem, TempConnectionItem
from gui.widgets.parameter_popup import ParameterPopup
from gui.widgets.context_menu import NodeContextMenu


class WorkflowScene(QGraphicsScene):
    """
    The main graphics scene for the workflow editor.
    Manages nodes, connections, and user interactions.
    """

    # Signals
    node_added = pyqtSignal(str)         # node_id
    node_removed = pyqtSignal(str)       # node_id
    connection_added = pyqtSignal(str)   # connection_id
    selection_changed = pyqtSignal(list) # list of node_ids

    def __init__(
        self, 
        model: WorkflowModel, 
        registry: NodeRegistry, 
        parent: Optional[QObject] = None
    ):
        super().__init__(parent)
        self.model = model
        self.registry = registry

        # Track graphics items
        self._node_items: Dict[str, NodeItem] = {}
        self._connection_items: Dict[str, ConnectionItem] = {}

        # Interaction state
        self._temp_connection: Optional[TempConnectionItem] = None
        self._drag_source_pin: Optional[PinItem] = None
        self._drag_source_node: Optional[NodeItem] = None
        self._context_menu: Optional[NodeContextMenu] = None
        self._parameter_popup: Optional[ParameterPopup] = None
        self._pending_connection_pos: Optional[QPointF] = None

        # Selection box
        self._selection_start: Optional[QPointF] = None
        self._selection_rect: Optional[QGraphicsRectItem] = None
        
        # Setup
        self._setup_scene()
        self._connect_model_signals()

    def _setup_scene(self):
        """Initialize the scene."""
        self.setSceneRect(-5000, -5000, 10000, 10000)
        self.setBackgroundBrush(Theme.CANVAS_BACKGROUND)

    def _connect_model_signals(self):
        """Connect to model change notifications."""
        self.model.add_listener(self._on_model_changed)

    def _on_model_changed(self, event_type: str, data):
        """Handle model changes."""
        if event_type == 'node_added':
            self._create_node_item(data)
        elif event_type == 'node_removed':
            self._remove_node_item(data)
        elif event_type == 'connection_added':
            self._create_connection_item(data)
        elif event_type == 'connection_removed':
            self._remove_connection_item(data)
        elif event_type == 'cleared':
            self.clear()

    # === NODE MANAGEMENT ===
    
    def add_node(self, definition: NodeDefinition, pos: QPointF) -> NodeInstance:
        """Add a node to the scene at the given position."""
        instance = NodeInstance(
            definition=definition,
            x=pos.x(),
            y=pos.y()
        )
        self.model.add_node(instance)
        return instance
    
    def _create_node_item(self, node: NodeInstance):
        """Create the graphics item for a node."""
        item = NodeItem(node)
        self.addItem(item)
        self._node_items[node.id] = item
        
        # Connect pin signals
        for pin_item in item.get_all_pins():
            pin_item.signals.drag_started.connect(self._on_pin_drag_started)
            pin_item.signals.drag_ended.connect(self._on_pin_drag_ended)
            pin_item.signals.hovered.connect(self._on_pin_hovered)
        
        self.node_added.emit(node.id)
    
    def _remove_node_item(self, node: NodeInstance):
        """Remove the graphics item for a node."""
        if node.id in self._node_items:
            item = self._node_items.pop(node.id)
            self.removeItem(item)
            self.node_removed.emit(node.id)
    
    def delete_selected_nodes(self):
        """Delete all selected nodes."""
        selected_ids = [
            node_id for node_id, item in self._node_items.items()
            if item.isSelected()
        ]
        for node_id in selected_ids:
            self.model.remove_node(node_id)
            
     # === CONNECTION MANAGEMENT ===
    
    def _create_connection_item(self, connection: Connection):
        """Create the graphics item for a connection."""
        item = ConnectionItem(connection)
        
        source_item = self._node_items.get(connection.source_node_id)
        target_item = self._node_items.get(connection.target_node_id)
        
        if source_item and target_item:
            source_pin = source_item.get_pin_item(connection.source_pin_id)
            target_pin = target_item.get_pin_item(connection.target_pin_id)
            
            if source_pin and target_pin:
                item.set_endpoints(
                    source_pin.get_scene_pos(),
                    target_pin.get_scene_pos()
                )
                item.set_color_from_pin_type(source_pin.pin_def.pin_type)
                
                source_pin.connected = True
                target_pin.connected = True
        
        self.addItem(item)
        self._connection_items[connection.id] = item
        self.connection_added.emit(connection.id)
    
    def _remove_connection_item(self, connection: Connection):
        """Remove the graphics item for a connection."""
        if connection.id in self._connection_items:
            item = self._connection_items.pop(connection.id)
            self.removeItem(item)
            self._update_pin_connected_states()
    
    def _update_pin_connected_states(self):
        """Update the connected state of all pins."""
        connected_pins = set()
        for conn in self.model.connections.values():
            connected_pins.add((conn.source_node_id, conn.source_pin_id))
            connected_pins.add((conn.target_node_id, conn.target_pin_id))
        
        for node_id, node_item in self._node_items.items():
            for pin_item in node_item.get_all_pins():
                pin_item.connected = (node_id, pin_item.pin_def.id) in connected_pins
    
    def _update_connection_positions(self):
        """Update all connection positions after node movement."""
        for conn_id, conn_item in self._connection_items.items():
            conn = self.model.connections.get(conn_id)
            if conn:
                source_item = self._node_items.get(conn.source_node_id)
                target_item = self._node_items.get(conn.target_node_id)
                
                if source_item and target_item:
                    source_pin = source_item.get_pin_item(conn.source_pin_id)
                    target_pin = target_item.get_pin_item(conn.target_pin_id)
                    
                    if source_pin and target_pin:
                        conn_item.set_endpoints(
                            source_pin.get_scene_pos(),
                            target_pin.get_scene_pos()
                        )

    # === PIN INTERACTION ===
    
    def _on_pin_drag_started(self, pin_item: PinItem):
        """Handle starting a connection drag from a pin."""
        self._drag_source_pin = pin_item
        
        parent = pin_item.parentItem()
        if isinstance(parent, NodeItem):
            self._drag_source_node = parent
        
        self._temp_connection = TempConnectionItem(
            pin_item.get_scene_pos(),
            pin_item.pin_def.pin_type
        )
        self._temp_connection.is_from_output = (
            pin_item.pin_def.direction == PinDirection.OUTPUT
        )
        self.addItem(self._temp_connection)
    
    def _on_pin_drag_ended(self, pin_item: PinItem, scene_pos: QPointF):
        """Handle ending a connection drag."""
        if not self._temp_connection:
            return
        
        self.removeItem(self._temp_connection)
        self._temp_connection = None
        
        target_pin = self._find_pin_at(scene_pos)
        
        if target_pin and self._can_connect(pin_item, target_pin):
            self._create_connection_between_pins(pin_item, target_pin)
        elif pin_item.pin_def.pin_type == PinType.RESULT:
            self._show_parameter_popup(pin_item, scene_pos)
        
        self._drag_source_pin = None
        self._drag_source_node = None
    
    def _on_pin_hovered(self, pin_item: PinItem, is_hovering: bool):
        """Handle pin hover state for connection preview."""
        if self._temp_connection and self._drag_source_pin:
            if is_hovering:
                can_connect = self._can_connect(self._drag_source_pin, pin_item)
                self._temp_connection.set_valid(can_connect)
            else:
                self._temp_connection.set_valid(True)
    
    def _find_pin_at(self, scene_pos: QPointF) -> Optional[PinItem]:
        """Find a pin at the given scene position."""
        items = self.items(scene_pos)
        for item in items:
            if isinstance(item, PinItem):
                return item
        return None
    
    def _can_connect(self, source: PinItem, target: PinItem) -> bool:
        """Check if two pins can be connected."""
        if source.pin_def.direction == target.pin_def.direction:
            return False
        
        source_node = source.parentItem()
        target_node = target.parentItem()
        if source_node == target_node:
            return False
        
        if source.pin_def.direction == PinDirection.INPUT:
            source, target = target, source
        
        if source.pin_def.pin_type == PinType.EXECUTION:
            return target.pin_def.pin_type == PinType.EXECUTION
        if target.pin_def.pin_type == PinType.EXECUTION:
            return source.pin_def.pin_type == PinType.EXECUTION
        
        if source.pin_def.pin_type == PinType.RESULT:
            return target.pin_def.pin_type == PinType.RESULT
        
        return True
    
    def _create_connection_between_pins(self, pin1: PinItem, pin2: PinItem):
        """Create a connection between two pins."""
        if pin1.pin_def.direction == PinDirection.OUTPUT:
            source_pin, target_pin = pin1, pin2
        else:
            source_pin, target_pin = pin2, pin1
        
        source_node = source_pin.parentItem()
        target_node = target_pin.parentItem()
        
        if not isinstance(source_node, NodeItem) or not isinstance(target_node, NodeItem):
            return
        
        connection = Connection(
            source_node_id=source_node.node_instance.id,
            source_pin_id=source_pin.pin_def.id,
            target_node_id=target_node.node_instance.id,
            target_pin_id=target_pin.pin_def.id
        )
        
        self.model.add_connection(connection)
    
    def _show_parameter_popup(self, result_pin: PinItem, scene_pos: QPointF):
        """Show parameter selection popup when dragging off a Result pin."""
        parent_node = result_pin.parentItem()
        if not isinstance(parent_node, NodeItem):
            return
        
        defn = parent_node.node_instance.definition
        if not defn.result_parameters:
            return
        
        self._pending_connection_pos = scene_pos
        self._drag_source_pin = result_pin
        self._drag_source_node = parent_node
        
        view = self.views()[0] if self.views() else None
        if view:
            global_pos = view.mapToGlobal(view.mapFromScene(scene_pos))
            
            self._parameter_popup = ParameterPopup(defn.result_parameters)
            self._parameter_popup.parameter_selected.connect(self._on_parameter_selected)
            self._parameter_popup.cancelled.connect(self._on_parameter_cancelled)
            self._parameter_popup.show_at(global_pos)
    
    def _on_parameter_selected(self, parameter_name: str):
        """Handle parameter selection from the popup."""
        if not self._drag_source_pin or not self._drag_source_node:
            return
        
        source_defn = self._drag_source_node.node_instance.definition
        
        param_defn = create_parameter_node(
            source_node_name=source_defn.name,
            parameter_name=parameter_name,
            source_node_id=self._drag_source_node.node_instance.id,
            source_pin_id=self._drag_source_pin.pin_def.id
        )
        
        pos = self._pending_connection_pos or QPointF(0, 0)
        pos = QPointF(pos.x() + 50, pos.y() - 20)
        
        new_node = self.add_node(param_defn, pos)
        
        new_node_item = self._node_items.get(new_node.id)
        if new_node_item:
            for pin_item in new_node_item.input_pins.values():
                if pin_item.pin_def.pin_type == PinType.RESULT:
                    self._create_connection_between_pins(
                        self._drag_source_pin, 
                        pin_item
                    )
                    break
        
        self._clear_pending_connection()
    
    def _on_parameter_cancelled(self):
        """Handle parameter popup cancellation."""
        self._clear_pending_connection()
    
    def _clear_pending_connection(self):
        """Clear pending connection state."""
        self._pending_connection_pos = None
        self._drag_source_pin = None
        self._drag_source_node = None
        self._parameter_popup = None

    # === MOUSE EVENTS ===
    
    def mousePressEvent(self, event):
        """Handle mouse press events."""
        if event.button() == Qt.RightButton:
            self._show_context_menu(event.scenePos())
            event.accept()
            return
        
        if event.button() == Qt.LeftButton:
            item = self.itemAt(event.scenePos(), self.views()[0].transform() if self.views() else None)
            if item is None:
                self._start_selection_box(event.scenePos())
        
        super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """Handle mouse move events."""
        if self._temp_connection and self._drag_source_pin:
            self._temp_connection.update_end_point(event.scenePos())
        
        if self._selection_rect:
            self._update_selection_box(event.scenePos())
        
        self._update_connection_positions()
        
        super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event):
        """Handle mouse release events."""
        if self._selection_rect:
            self._finish_selection_box()
        
        super().mouseReleaseEvent(event)
    
    def keyPressEvent(self, event):
        """Handle key press events."""
        if event.key() == Qt.Key_Delete or event.key() == Qt.Key_Backspace:
            self.delete_selected_nodes()
            event.accept()
        else:
            super().keyPressEvent(event)
    
    # === CONTEXT MENU ===
    
    def _show_context_menu(self, scene_pos: QPointF):
        """Show the add node context menu."""
        view = self.views()[0] if self.views() else None
        if not view:
            return
        
        global_pos = view.mapToGlobal(view.mapFromScene(scene_pos))
        
        self._pending_connection_pos = scene_pos
        
        self._context_menu = NodeContextMenu(self.registry)
        self._context_menu.node_selected.connect(
            lambda defn: self._on_context_node_selected(defn, scene_pos)
        )
        self._context_menu.show_at(global_pos)
    
    def _on_context_node_selected(self, definition: NodeDefinition, scene_pos: QPointF):
        """Handle node selection from context menu."""
        self.add_node(definition, scene_pos)
    
    # === SELECTION BOX ===
    
    def _start_selection_box(self, pos: QPointF):
        """Start drawing a selection box."""
        self._selection_start = pos
        self._selection_rect = QGraphicsRectItem()
        self._selection_rect.setPen(QPen(Theme.SELECTION_BOX_BORDER, 1, Qt.DashLine))
        self._selection_rect.setBrush(QBrush(Theme.SELECTION_BOX_FILL))
        self._selection_rect.setZValue(1000)
        self.addItem(self._selection_rect)
    
    def _update_selection_box(self, pos: QPointF):
        """Update the selection box while dragging."""
        if self._selection_rect and self._selection_start:
            rect = QRectF(self._selection_start, pos).normalized()
            self._selection_rect.setRect(rect)
    
    def _finish_selection_box(self):
        """Finish selection box and select contained nodes."""
        if self._selection_rect and self._selection_start:
            rect = self._selection_rect.rect()
            
            modifiers = QApplication.keyboardModifiers()
            if not (modifiers & Qt.ControlModifier):
                self.clearSelection()
            
            for node_id, node_item in self._node_items.items():
                if rect.intersects(node_item.sceneBoundingRect()):
                    node_item.setSelected(True)
            
            self.removeItem(self._selection_rect)
            self._selection_rect = None
            self._selection_start = None
            
            selected = [nid for nid, item in self._node_items.items() if item.isSelected()]
            self.selection_changed.emit(selected)
    
    # === DRAWING ===
    
    def drawBackground(self, painter: QPainter, rect: QRectF):
        """Draw the grid background."""
        super().drawBackground(painter, rect)
        
        grid_size = Theme.GRID_SIZE
        
        left = int(rect.left()) - (int(rect.left()) % grid_size)
        top = int(rect.top()) - (int(rect.top()) % grid_size)
        
        # Minor grid lines
        painter.setPen(QPen(Theme.CANVAS_GRID_MINOR, 1))
        
        x = left
        while x < rect.right():
            if x % (grid_size * Theme.GRID_MAJOR_EVERY) != 0:
                painter.drawLine(int(x), int(rect.top()), int(x), int(rect.bottom()))
            x += grid_size
        
        y = top
        while y < rect.bottom():
            if y % (grid_size * Theme.GRID_MAJOR_EVERY) != 0:
                painter.drawLine(int(rect.left()), int(y), int(rect.right()), int(y))
            y += grid_size
        
        # Major grid lines
        painter.setPen(QPen(Theme.CANVAS_GRID_MAJOR, 1))
        
        x = left
        while x < rect.right():
            if x % (grid_size * Theme.GRID_MAJOR_EVERY) == 0:
                painter.drawLine(int(x), int(rect.top()), int(x), int(rect.bottom()))
            x += grid_size
        
        y = top
        while y < rect.bottom():
            if y % (grid_size * Theme.GRID_MAJOR_EVERY) == 0:
                painter.drawLine(int(rect.left()), int(y), int(rect.right()), int(y))
            y += grid_size