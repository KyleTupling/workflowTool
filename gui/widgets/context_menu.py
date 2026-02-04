from typing import Optional, Callable
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLineEdit, QTreeWidget, 
    QTreeWidgetItem, QLabel, QFrame
)
from PyQt5.QtCore import Qt, QPoint, pyqtSignal
from PyQt5.QtGui import QFont

from core.models import NodeDefinition
from core.registry import NodeRegistry
from gui.theme import Theme


class NodeContextMenu(QFrame):
    """
    Context menu for adding nodes.
    Shows a searchable tree of available nodes organised by category.
    """

    node_selected = pyqtSignal(object)
    cancelled = pyqtSignal()

    def __init__(self, registry: NodeRegistry, parent: Optional[QWidget] = None):
        super().__init__(parent)

        self.registry = registry

        self._setup_ui()
        self._apply_style()
        self._populate_tree()

    def _setup_ui(self):
        """Setup the menu UI."""
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Header
        header = QLabel("Add Node")
        header.setFont(Theme.get_pin_font())
        header.setAlignment(Qt.AlignCenter)
        header.setStyleSheet(f"""
            QLabel {{
                background-color: {Theme.PALETTE_CATEGORY_BACKGROUND.name()};
                color: {Theme.TEXT_COLOR.name()};
                padding: 10px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-weight: bold;
            }}
        """)
        layout.addWidget(header)
        
        # Search input
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search nodes...")
        self.search_input.textChanged.connect(self._filter_nodes)
        self.search_input.returnPressed.connect(self._select_first_visible)
        layout.addWidget(self.search_input)
        
        # Node tree
        self.tree_widget = QTreeWidget()
        self.tree_widget.setHeaderHidden(True)
        self.tree_widget.setRootIsDecorated(True)
        self.tree_widget.setIndentation(16)
        self.tree_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree_widget.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.tree_widget)
        
        # Set size
        self.setFixedWidth(250)
        self.setFixedHeight(350)
    
    def _apply_style(self):
        """Apply styling to the menu."""
        self.setStyleSheet(f"""
            NodeContextMenu {{
                background-color: {Theme.MENU_BACKGROUND.name()};
                border: 1px solid {Theme.MENU_BORDER.name()};
                border-radius: 6px;
            }}
            
            QLineEdit {{
                background-color: {Theme.PALETTE_SEARCH_BACKGROUND.name()};
                border: none;
                border-bottom: 1px solid {Theme.MENU_BORDER.name()};
                padding: 10px 14px;
                color: {Theme.TEXT_COLOR.name()};
                font-size: 12px;
            }}
            
            QTreeWidget {{
                background-color: transparent;
                border: none;
                outline: none;
                font-size: 11px;
            }}
            
            QTreeWidget::item {{
                padding: 5px 8px;
                color: {Theme.TEXT_COLOR.name()};
            }}
            
            QTreeWidget::item:hover {{
                background-color: {Theme.PALETTE_ITEM_HOVER.name()};
            }}
            
            QTreeWidget::item:selected {{
                background-color: {Theme.MENU_ITEM_HOVER.name()};
            }}
            
            QTreeWidget::branch {{
                background-color: transparent;
            }}
        """)
    
    def _populate_tree(self):
        """Populate the tree with nodes organized by category."""
        self.tree_widget.clear()
        
        # Group by category
        categories = {}
        for defn in self.registry.get_all():
            if defn.category not in categories:
                categories[defn.category] = []
            categories[defn.category].append(defn)
        
        # Create tree items
        for category in sorted(categories.keys()):
            category_item = QTreeWidgetItem([category])
            category_item.setFlags(category_item.flags() & ~Qt.ItemIsSelectable)
            category_item.setFont(0, Theme.get_pin_font())
            
            for defn in sorted(categories[category], key=lambda d: d.name):
                node_item = QTreeWidgetItem([defn.name])
                node_item.setData(0, Qt.UserRole, defn)
                node_item.setToolTip(0, defn.description or defn.name)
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
            
            # Hide category if no children visible
            category_item.setHidden(not any_visible)
            if any_visible:
                category_item.setExpanded(True)
    
    def _select_first_visible(self):
        """Select the first visible node."""
        for i in range(self.tree_widget.topLevelItemCount()):
            category_item = self.tree_widget.topLevelItem(i)
            if category_item.isHidden():
                continue
            
            for j in range(category_item.childCount()):
                node_item = category_item.child(j)
                if not node_item.isHidden():
                    defn = node_item.data(0, Qt.UserRole)
                    self.node_selected.emit(defn)
                    self.close()
                    return
    
    def _on_item_clicked(self, item: QTreeWidgetItem, column: int):
        """Handle single click - only on node items."""
        defn = item.data(0, Qt.UserRole)
        if defn is not None:
            # Single click could show preview/details
            pass
    
    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        """Handle double click to select node."""
        defn = item.data(0, Qt.UserRole)
        if defn is not None:
            self.node_selected.emit(defn)
            self.close()
    
    def show_at(self, global_pos: QPoint):
        """Show the menu at a global position."""
        self.move(global_pos)
        self.show()
        self.search_input.clear()
        self.search_input.setFocus()
        self._filter_nodes('')  # Reset filter
    
    def keyPressEvent(self, event):
        """Handle key presses."""
        if event.key() == Qt.Key_Escape:
            self.cancelled.emit()
            self.close()
        elif event.key() == Qt.Key_Down:
            self.tree_widget.setFocus()
        elif event.key() == Qt.Key_Up:
            self.tree_widget.setFocus()
        else:
            super().keyPressEvent(event)