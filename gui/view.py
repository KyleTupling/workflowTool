from typing import Optional

from PyQt5.QtWidgets import QWidget, QGraphicsView, QApplication
from PyQt5.QtGui import QPainter, QWheelEvent, QMouseEvent
from PyQt5.QtCore import Qt, QPointF, QMimeData, pyqtSignal

from core.models import NodeDefinition
from core.registry import NodeRegistry
from gui.scene import WorkflowScene
from gui.theme import Theme


class WorkflowView(QGraphicsView):
    """
    Graphics view for the workflow editor.
    """

    # Zoom settings
    ZOOM_MIN = 0.1
    ZOOM_MAX = 3.0
    ZOOM_FACTOR = 1.15

    def __init__(
        self, 
        scene: WorkflowScene, 
        registry: NodeRegistry, 
        parent: Optional[QWidget] = None
    ):
        super().__init__(scene, parent)
        
        self.workflow_scene = scene
        self.registry = registry

        self._panning = False
        self._pan_start = QPointF()
        self._current_zoom = 1.0

        self._setup_view()

    def _setup_view(self):
        """Initialize view settings."""
        # Rendering
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self.setRenderHint(QPainter.TextAntialiasing)
        
        # Viewport settings
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        
        # Scrollbars
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        # Drag and drop
        self.setAcceptDrops(True)
        
        # Frame
        self.setFrameShape(QGraphicsView.NoFrame)
        
        # Background
        self.setBackgroundBrush(Theme.CANVAS_BACKGROUND)
        
        # Cache mode for better performance
        self.setCacheMode(QGraphicsView.CacheBackground)

    def wheelEvent(self, event: QWheelEvent):
        """Handle zoom with mouse wheel."""
        # Get the current position under the mouse
        old_pos = self.mapToScene(event.position().toPoint())
        
        # Calculate zoom direction
        if event.angleDelta().y() > 0:
            zoom_factor = self.ZOOM_FACTOR
        else:
            zoom_factor = 1.0 / self.ZOOM_FACTOR
        
        # Apply zoom limits
        new_zoom = self._current_zoom * zoom_factor
        if new_zoom < self.ZOOM_MIN or new_zoom > self.ZOOM_MAX:
            return
        
        self._current_zoom = new_zoom
        
        # Apply the transformation
        self.scale(zoom_factor, zoom_factor)
        
        # Re-center on the mouse position
        new_pos = self.mapToScene(event.position().toPoint())
        delta = new_pos - old_pos
        self.translate(delta.x(), delta.y())
    
    def mousePressEvent(self, event: QMouseEvent):
        """Handle mouse press for panning."""
        if event.button() == Qt.MiddleButton:
            # Start panning
            self._panning = True
            self._pan_start = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event: QMouseEvent):
        """Handle mouse move for panning."""
        if self._panning:
            # Calculate delta
            delta = event.pos() - self._pan_start
            self._pan_start = event.pos()
            
            # Pan the view
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - int(delta.x())
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - int(delta.y())
            )
            event.accept()
        else:
            super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event: QMouseEvent):
        """Handle mouse release to stop panning."""
        if event.button() == Qt.MiddleButton:
            self._panning = False
            self.setCursor(Qt.ArrowCursor)
            event.accept()
        else:
            super().mouseReleaseEvent(event)
    
    def keyPressEvent(self, event):
        """Handle keyboard shortcuts."""
        # Pass delete/backspace to scene
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.workflow_scene.keyPressEvent(event)
            return
        
        # Fit view
        if event.key() == Qt.Key_F and event.modifiers() == Qt.NoModifier:
            self._fit_to_nodes()
            event.accept()
            return
        
        # Reset zoom
        if event.key() == Qt.Key_1 and event.modifiers() == Qt.ControlModifier:
            self._reset_zoom()
            event.accept()
            return
        
        super().keyPressEvent(event)
    
    def _fit_to_nodes(self):
        """Fit the view to show all nodes."""
        if not self.workflow_scene._node_items:
            return
        
        # Get bounding rect of all nodes
        rect = self.workflow_scene.itemsBoundingRect()
        rect = rect.adjusted(-50, -50, 50, 50)  # Add padding
        
        self.fitInView(rect, Qt.KeepAspectRatio)
        
        # Update zoom level
        transform = self.transform()
        self._current_zoom = transform.m11()
    
    def _reset_zoom(self):
        """Reset zoom to 100%."""
        self.resetTransform()
        self._current_zoom = 1.0
    
    # === DRAG AND DROP ===
    
    def dragEnterEvent(self, event):
        """Handle drag enter from palette."""
        if event.mimeData().hasFormat('application/x-node-definition'):
            event.acceptProposedAction()
        else:
            event.ignore()
    
    def dragMoveEvent(self, event):
        """Handle drag move."""
        if event.mimeData().hasFormat('application/x-node-definition'):
            event.acceptProposedAction()
        else:
            event.ignore()
    
    def dropEvent(self, event):
        """Handle drop to create a new node."""
        if not event.mimeData().hasFormat('application/x-node-definition'):
            event.ignore()
            return
        
        # Get the definition ID from mime data
        data = event.mimeData().data('application/x-node-definition')
        definition_id = bytes(data).decode()
        
        # Look up the definition
        definition = self.registry.get(definition_id)
        if definition is None:
            event.ignore()
            return
        
        # Get drop position in scene coordinates
        scene_pos = self.mapToScene(event.pos())
        
        # Add the node
        self.workflow_scene.add_node(definition, scene_pos)
        
        event.acceptProposedAction()
    
    def center_on_origin(self):
        """Center the view on the origin."""
        self.centerOn(QPointF(0, 0))