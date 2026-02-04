"""
Theme configuration for the workflow editor.
Clean, modern dark theme inspired by Unreal Engine blueprints.
"""

from PyQt5.QtGui import QColor, QFont, QPen, QBrush
from PyQt5.QtCore import Qt


class Theme:
    """Central theme configuration."""
    
    # === CANVAS ===
    CANVAS_BACKGROUND = QColor(30, 30, 30)
    CANVAS_GRID_MINOR = QColor(45, 45, 45)
    CANVAS_GRID_MAJOR = QColor(55, 55, 55)
    GRID_SIZE = 20
    GRID_MAJOR_EVERY = 5
    
    # === NODES ===
    NODE_BACKGROUND = QColor(45, 45, 48)
    NODE_BACKGROUND_SELECTED = QColor(55, 55, 60)
    NODE_BORDER = QColor(25, 25, 25)
    NODE_BORDER_SELECTED = QColor(255, 180, 0)
    NODE_BORDER_WIDTH = 1
    NODE_BORDER_WIDTH_SELECTED = 2
    NODE_CORNER_RADIUS = 8
    NODE_HEADER_HEIGHT = 28
    NODE_MIN_WIDTH = 160
    NODE_PADDING = 12
    NODE_PIN_SPACING = 24
    NODE_SHADOW_COLOR = QColor(0, 0, 0, 80)
    NODE_SHADOW_OFFSET = 4
    
    # === NODE TYPE COLORS (header accent) ===
    NODE_COLOR_MEASUREMENT = QColor(255, 127, 0)   # Orange
    NODE_COLOR_DATA = QColor(255, 152, 0)          # Orange
    NODE_COLOR_UTILITY = QColor(96, 125, 139)      # Blue-grey
    NODE_COLOR_DEFAULT = QColor(120, 120, 120)
    
    # === PINS ===
    PIN_RADIUS = 6
    PIN_HOVER_RADIUS = 8
    PIN_BORDER_WIDTH = 2
    
    # Pin colors by type
    PIN_COLOR_EXECUTION = QColor(255, 255, 255)    # White
    PIN_COLOR_DATA = QColor(0, 168, 243)           # Cyan-blue
    PIN_COLOR_RESULT = QColor(76, 175, 80)         # Green
    PIN_COLOR_PARAMETER = QColor(255, 152, 0)      # Orange
    
    PIN_BORDER_COLOR = QColor(200, 200, 200)
    PIN_CONNECTED_FILL = True  # Fill when connected
    
    # === CONNECTIONS ===
    CONNECTION_WIDTH = 2
    CONNECTION_WIDTH_HOVER = 3
    CONNECTION_COLOR_DEFAULT = QColor(180, 180, 180)
    CONNECTION_COLOR_VALID = QColor(100, 200, 100)
    CONNECTION_COLOR_INVALID = QColor(200, 100, 100)
    CONNECTION_CURVATURE = 0.5  # Bezier curve factor
    
    # === TEXT ===
    TEXT_COLOR = QColor(220, 220, 220)
    TEXT_COLOR_SECONDARY = QColor(160, 160, 160)
    TEXT_COLOR_DARK = QColor(40, 40, 40)
    
    FONT_FAMILY = "Segoe UI"
    FONT_SIZE_NODE_TITLE = 11
    FONT_SIZE_PIN_LABEL = 9
    FONT_SIZE_SMALL = 8
    
    # === PALETTE ===
    PALETTE_BACKGROUND = QColor(40, 40, 43)
    PALETTE_ITEM_HOVER = QColor(60, 60, 65)
    PALETTE_CATEGORY_BACKGROUND = QColor(50, 50, 55)
    PALETTE_SEARCH_BACKGROUND = QColor(35, 35, 38)
    
    # === CONTEXT MENU ===
    MENU_BACKGROUND = QColor(45, 45, 48)
    MENU_BORDER = QColor(65, 65, 70)
    MENU_ITEM_HOVER = QColor(65, 105, 155)
    MENU_SEPARATOR = QColor(60, 60, 65)
    
    # === SELECTION ===
    SELECTION_BOX_FILL = QColor(70, 130, 180, 40)
    SELECTION_BOX_BORDER = QColor(70, 130, 180, 180)
    
    @classmethod
    def get_pin_color(cls, pin_type) -> QColor:
        """Get color for a pin type."""
        from core.models import PinType
        colors = {
            PinType.EXECUTION: cls.PIN_COLOR_EXECUTION,
            PinType.DATA: cls.PIN_COLOR_DATA,
            PinType.RESULT: cls.PIN_COLOR_RESULT,
            PinType.PARAMETER: cls.PIN_COLOR_PARAMETER,
        }
        return colors.get(pin_type, cls.PIN_COLOR_DATA)
    
    @classmethod
    def get_node_type_color(cls, node_type) -> QColor:
        """Get accent color for a node type."""
        from core.models import NodeType
        colors = {
            NodeType.MEASUREMENT: cls.NODE_COLOR_MEASUREMENT,
            NodeType.DATA: cls.NODE_COLOR_DATA,
            NodeType.UTILITY: cls.NODE_COLOR_UTILITY,
        }
        return colors.get(node_type, cls.NODE_COLOR_DEFAULT)
    
    @classmethod
    def get_node_font(cls) -> QFont:
        """Get font for node titles."""
        font = QFont(cls.FONT_FAMILY, cls.FONT_SIZE_NODE_TITLE)
        font.setBold(True)
        return font
    
    @classmethod
    def get_pin_font(cls) -> QFont:
        """Get font for pin labels."""
        return QFont(cls.FONT_FAMILY, cls.FONT_SIZE_PIN_LABEL)
    
    @classmethod
    def get_small_font(cls) -> QFont:
        """Get small font for secondary text."""
        return QFont(cls.FONT_FAMILY, cls.FONT_SIZE_SMALL)


# Global stylesheet for widgets
STYLESHEET = """
QMainWindow {
    background-color: #1e1e1e;
}

QDockWidget {
    color: #dcdcdc;
    titlebar-close-icon: none;
    titlebar-normal-icon: none;
}

QDockWidget::title {
    background-color: #2d2d30;
    padding: 6px;
    font-weight: bold;
}

QTreeWidget {
    background-color: #28282b;
    border: none;
    color: #dcdcdc;
    font-size: 11px;
}

QTreeWidget::item {
    padding: 4px 8px;
    border-radius: 3px;
}

QTreeWidget::item:hover {
    background-color: #3c3c41;
}

QTreeWidget::item:selected {
    background-color: #094771;
}

QTreeWidget::branch {
    background-color: transparent;
}

QLineEdit {
    background-color: #23232a;
    border: 1px solid #3c3c3c;
    border-radius: 4px;
    padding: 6px 10px;
    color: #dcdcdc;
    font-size: 11px;
}

QLineEdit:focus {
    border-color: #007acc;
}

QScrollBar:vertical {
    background-color: #1e1e1e;
    width: 10px;
    border: none;
}

QScrollBar::handle:vertical {
    background-color: #5a5a5a;
    border-radius: 5px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #787878;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    background-color: #1e1e1e;
    height: 10px;
    border: none;
}

QScrollBar::handle:horizontal {
    background-color: #5a5a5a;
    border-radius: 5px;
    min-width: 30px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #787878;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

QMenu {
    background-color: #2d2d30;
    border: 1px solid #414146;
    border-radius: 4px;
    padding: 4px 0;
}

QMenu::item {
    padding: 6px 24px;
    color: #dcdcdc;
}

QMenu::item:selected {
    background-color: #094771;
}

QMenu::separator {
    height: 1px;
    background-color: #414146;
    margin: 4px 8px;
}

QToolTip {
    background-color: #2d2d30;
    border: 1px solid #414146;
    color: #dcdcdc;
    padding: 4px 8px;
    font-size: 11px;
}

QLabel {
    color: #dcdcdc;
}

QStatusBar {
    background-color: #FF7F00;
    color: white;
}
"""