from typing import Optional
from PyQt5.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QLineEdit, 
    QTreeWidget, QTreeWidgetItem, QLabel
)
from PyQt5.QtCore import Qt, QMimeData, pyqtSignal
from PyQt5.QtGui import QDrag, QPixmap, QPainter, QColor

from core.models import NodeDefinition, NodeType
from core.registry import NodeRegistry
from gui.theme import Theme

class DraggableTreeWidget(QTreeWidget):
    """
    Tree widget that supports drag operations.
    """

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)

        self.setDragEnabled(True)
        self.setDragDropMode(QTreeWidget.DragOnly)

    def startDrag(self, supportedActions):
        """Start a drag operation with the selected node."""
        item = self.currentItem()
        if item is None:
            return
        
        defn = item.data(0, Qt.UserRole)
        if defn is None:
            return  # Category item, not draggable
        
        # Create mime data with the definition ID
        mime_data = QMimeData()
        mime_data.setData('application/x-node-definition', defn.id.encode())
        
        # Create drag pixmap
        pixmap = self._create_drag_pixmap(defn)
        
        drag = QDrag(self)
        drag.setMimeData(mime_data)
        drag.setPixmap(pixmap)
        drag.setHotSpot(pixmap.rect().center())
        
        drag.exec_(Qt.CopyAction)
    
    def _create_drag_pixmap(self, defn: NodeDefinition) -> QPixmap:
        """Create a preview pixmap for dragging."""
        # Get node color
        color = Theme.get_node_type_color(defn.node_type)
        
        # Create pixmap
        width = 120
        height = 30
        pixmap = QPixmap(width, height)
        pixmap.fill(Qt.transparent)
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Draw rounded rect
        painter.setBrush(Theme.NODE_BACKGROUND)
        painter.setPen(color)
        painter.drawRoundedRect(0, 0, width - 1, height - 1, 6, 6)
        
        # Draw header bar
        painter.fillRect(0, 0, width, 8, color)
        
        # Draw text
        painter.setPen(Theme.TEXT_COLOR)
        painter.setFont(Theme.get_pin_font())
        painter.drawText(8, 22, defn.name)
        
        painter.end()
        
        return pixmap
    
class NodePalette(QDockWidget):
    """
    Dock widget containing the node palette.
    Shows all available nodes organized by category.
    """
    
    node_double_clicked = pyqtSignal(object)  # NodeDefinition
    
    def __init__(self, registry: NodeRegistry, parent=None):
        super().__init__("Node Palette", parent)
        self.registry = registry
        
        self._setup_ui()
        self._populate_tree()
    
    def _setup_ui(self):
        """Setup the palette UI."""
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.setMinimumWidth(200)
        
        # Container widget
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Search bar
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search nodes...")
        self.search_input.textChanged.connect(self._filter_nodes)
        layout.addWidget(self.search_input)
        
        # Drag instruction label
        instruction = QLabel("Drag nodes onto the canvas")
        instruction.setStyleSheet(f"""
            QLabel {{
                color: {Theme.TEXT_COLOR_SECONDARY.name()};
                padding: 8px;
                font-size: 10px;
                font-style: italic;
            }}
        """)
        layout.addWidget(instruction)
        
        # Node tree
        self.tree_widget = DraggableTreeWidget()
        self.tree_widget.setHeaderHidden(True)
        self.tree_widget.setRootIsDecorated(True)
        self.tree_widget.setIndentation(16)
        self.tree_widget.setAnimated(True)
        self.tree_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.tree_widget)
        
        self.setWidget(container)
    
    def _populate_tree(self):
        """Populate the tree with nodes."""
        self.tree_widget.clear()
        
        # Group by category
        categories = {}
        for defn in self.registry.get_all():
            if defn.category not in categories:
                categories[defn.category] = []
            categories[defn.category].append(defn)
        
        # Define category order
        category_order = ['Measurements', 'Math', 'Logic', 'Values', 'Debug']
        
        def get_order(cat):
            try:
                return category_order.index(cat)
            except ValueError:
                return len(category_order)
        
        # Create tree items
        for category in sorted(categories.keys(), key=get_order):
            category_item = QTreeWidgetItem([f"  {category}"])
            category_item.setFlags(category_item.flags() & ~Qt.ItemIsSelectable)
            
            # Style category header
            font = Theme.get_pin_font()
            font.setBold(True)
            category_item.setFont(0, font)
            
            for defn in sorted(categories[category], key=lambda d: d.name):
                node_item = QTreeWidgetItem([defn.name])
                node_item.setData(0, Qt.UserRole, defn)
                node_item.setToolTip(0, defn.description or defn.name)
                
                # Add icon indicator for measurement nodes
                if defn.node_type == NodeType.MEASUREMENT:
                    node_item.setText(0, f"● {defn.name}")
                
                category_item.addChild(node_item)
            
            self.tree_widget.addTopLevelItem(category_item)
            category_item.setExpanded(True)
    
    def _filter_nodes(self, text: str):
        """Filter visible nodes based on search text."""
        text = text.lower()
        
        for i in range(self.tree_widget.topLevelItemCount()):
            category_item = self.tree_widget.topLevelItem(i)
            any_visible = False
            
            for j in range(category_item.childCount()):
                node_item = category_item.child(j)
                defn = node_item.data(0, Qt.UserRole)
                
                matches = (
                    text in defn.name.lower() or
                    text in defn.category.lower() or
                    text in (defn.description or '').lower()
                )
                
                node_item.setHidden(not matches)
                if matches:
                    any_visible = True
            
            category_item.setHidden(not any_visible)
            if any_visible and text:
                category_item.setExpanded(True)
    
    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        """Handle double click on a node item."""
        defn = item.data(0, Qt.UserRole)
        if defn is not None:
            self.node_double_clicked.emit(defn)