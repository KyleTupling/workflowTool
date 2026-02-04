from typing import List, Callable, Optional
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLineEdit, QListWidget, 
    QListWidgetItem, QLabel, QFrame
)
from PyQt5.QtCore import Qt, QPoint, pyqtSignal
from PyQt5.QtGui import QFont

from gui.theme import Theme


class ParameterPopup(QFrame):
    """
    Popup menu that appears when dragging off a Result pin.
    Shows available parameters from the measurement result.
    """

    parameter_selected = pyqtSignal(str) # parameter_name
    cancelled = pyqtSignal()

    def __init__(self, parameters: List[str], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.parameters = parameters
        self._filtered_parameters = parameters.copy()

        self._setup_ui()
        self._apply_style()

    def _setup_ui(self):
        """Setup the popup UI."""
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Header
        header = QLabel("Select Parameter")
        header.setFont(Theme.get_pin_font())
        header.setAlignment(Qt.AlignCenter)
        header.setStyleSheet(f"""
            QLabel {{
                background-color: {Theme.PALETTE_CATEGORY_BACKGROUND.name()};
                color: {Theme.TEXT_COLOR.name()};
                padding: 8px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }}
        """)
        layout.addWidget(header)
        
        # Search input
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search parameters...")
        self.search_input.textChanged.connect(self._filter_parameters)
        self.search_input.returnPressed.connect(self._select_first)
        layout.addWidget(self.search_input)
        
        # Parameter list
        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.itemDoubleClicked.connect(self._on_item_clicked)
        layout.addWidget(self.list_widget)
        
        self._populate_list()
        
        # Set size
        self.setFixedWidth(200)
        height = min(300, 60 + len(self.parameters) * 28)
        self.setFixedHeight(height)
    
    def _apply_style(self):
        """Apply styling to the popup."""
        self.setStyleSheet(f"""
            ParameterPopup {{
                background-color: {Theme.MENU_BACKGROUND.name()};
                border: 1px solid {Theme.MENU_BORDER.name()};
                border-radius: 6px;
            }}
            
            QLineEdit {{
                background-color: {Theme.PALETTE_SEARCH_BACKGROUND.name()};
                border: none;
                border-bottom: 1px solid {Theme.MENU_BORDER.name()};
                padding: 8px 12px;
                color: {Theme.TEXT_COLOR.name()};
                font-size: 11px;
            }}
            
            QListWidget {{
                background-color: transparent;
                border: none;
                outline: none;
            }}
            
            QListWidget::item {{
                padding: 6px 12px;
                color: {Theme.TEXT_COLOR.name()};
                border-radius: 0;
            }}
            
            QListWidget::item:hover {{
                background-color: {Theme.MENU_ITEM_HOVER.name()};
            }}
            
            QListWidget::item:selected {{
                background-color: {Theme.MENU_ITEM_HOVER.name()};
            }}
        """)
    
    def _populate_list(self):
        """Populate the list with parameters."""
        self.list_widget.clear()
        for param in self._filtered_parameters:
            item = QListWidgetItem(param)
            self.list_widget.addItem(item)
    
    def _filter_parameters(self, text: str):
        """Filter parameters based on search text."""
        text = text.lower()
        if text:
            self._filtered_parameters = [
                p for p in self.parameters if text in p.lower()
            ]
        else:
            self._filtered_parameters = self.parameters.copy()
        self._populate_list()
    
    def _select_first(self):
        """Select the first item in the filtered list."""
        if self._filtered_parameters:
            self.parameter_selected.emit(self._filtered_parameters[0])
            self.close()
    
    def _on_item_clicked(self, item: QListWidgetItem):
        """Handle item selection."""
        self.parameter_selected.emit(item.text())
        self.close()
    
    def show_at(self, global_pos: QPoint):
        """Show the popup at a global position."""
        self.move(global_pos)
        self.show()
        self.search_input.setFocus()
    
    def keyPressEvent(self, event):
        """Handle key presses."""
        if event.key() == Qt.Key_Escape:
            self.cancelled.emit()
            self.close()
        elif event.key() == Qt.Key_Down:
            self.list_widget.setFocus()
            if self.list_widget.count() > 0:
                self.list_widget.setCurrentRow(0)
        elif event.key() == Qt.Key_Up:
            self.list_widget.setFocus()
            if self.list_widget.count() > 0:
                self.list_widget.setCurrentRow(self.list_widget.count() - 1)
        else:
            super().keyPressEvent(event)
    
    def focusOutEvent(self, event):
        """Close on focus lost."""
        # Don't close if focus moves to child widget
        if self.search_input.hasFocus() or self.list_widget.hasFocus():
            return
        self.cancelled.emit()
        self.close()