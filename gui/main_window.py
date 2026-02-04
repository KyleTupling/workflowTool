from typing import Optional

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QStatusBar,
    QMenuBar, QMenu, QAction, QFileDialog, QMessageBox
)
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtGui import QKeySequence

from core.models import WorkflowModel
from core.registry import NodeRegistry, create_default_registry
from gui.scene import WorkflowScene
from gui.view import WorkflowView
from gui.widgets.palette import NodePalette
from gui.theme import STYLESHEET


class MainWindow(QMainWindow):
    """
    Main application window for the workflow editor.
    """

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)

        # Initialise core components
        self.model = WorkflowModel()
        self.registry = create_default_registry()

        # Setup UI
        self._setup_window()
        self._setup_central_widget()
        self._setup_palette()
        self._setup_menubar()
        self._setup_statusbar()
        
        # Apply stylesheet
        self.setStyleSheet(STYLESHEET)
        
        # Center view
        self.view.center_on_origin()

    def _setup_window(self):
        """Configure the main window."""
        self.setWindowTitle("Workflow Editor")
        self.setMinimumSize(1280, 720)
        self.resize(1280, 720)

    def _setup_central_widget(self):
        """Setup the central workflow view."""
        # Create scene and view
        self.scene = WorkflowScene(self.model, self.registry)
        self.view = WorkflowView(self.scene, self.registry)
        
        # Set as central widget
        self.setCentralWidget(self.view)
        
        # Connect signals
        self.scene.node_added.connect(self._on_node_added)
        self.scene.node_removed.connect(self._on_node_removed)
        self.scene.selection_changed.connect(self._on_selection_changed)
    
    def _setup_palette(self):
        """Setup the node palette dock."""
        self.palette = NodePalette(self.registry)
        self.palette.node_double_clicked.connect(self._on_palette_double_click)
        
        self.addDockWidget(Qt.LeftDockWidgetArea, self.palette)
    
    def _setup_menubar(self):
        """Setup the menu bar."""
        menubar = self.menuBar()
        
        # File menu
        file_menu = menubar.addMenu("&File")
        
        new_action = QAction("&New", self)
        new_action.setShortcut(QKeySequence.New)
        new_action.triggered.connect(self._on_new)
        file_menu.addAction(new_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("E&xit", self)
        exit_action.setShortcut(QKeySequence.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # Edit menu
        edit_menu = menubar.addMenu("&Edit")
        
        delete_action = QAction("&Delete", self)
        delete_action.setShortcut(QKeySequence.Delete)
        delete_action.triggered.connect(self.scene.delete_selected_nodes)
        edit_menu.addAction(delete_action)
        
        edit_menu.addSeparator()
        
        select_all_action = QAction("Select &All", self)
        select_all_action.setShortcut(QKeySequence.SelectAll)
        select_all_action.triggered.connect(self._on_select_all)
        edit_menu.addAction(select_all_action)
        
        # View menu
        view_menu = menubar.addMenu("&View")
        
        fit_action = QAction("&Fit to View", self)
        fit_action.setShortcut("F")
        fit_action.triggered.connect(self.view._fit_to_nodes)
        view_menu.addAction(fit_action)
        
        reset_zoom_action = QAction("&Reset Zoom", self)
        reset_zoom_action.setShortcut("Ctrl+1")
        reset_zoom_action.triggered.connect(self.view._reset_zoom)
        view_menu.addAction(reset_zoom_action)
        
        view_menu.addSeparator()
        
        toggle_palette_action = self.palette.toggleViewAction()
        toggle_palette_action.setText("&Node Palette")
        view_menu.addAction(toggle_palette_action)
        
        # Help menu
        help_menu = menubar.addMenu("&Help")
        
        about_action = QAction("&About", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)
    
    def _setup_statusbar(self):
        """Setup the status bar."""
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)
        self.statusbar.showMessage("Ready")

    # === SLOTS ===
    
    def _on_node_added(self, node_id: str):
        """Handle node addition."""
        count = len(self.model.nodes)
        self.statusbar.showMessage(f"Node added • {count} node{'s' if count != 1 else ''}")
    
    def _on_node_removed(self, node_id: str):
        """Handle node removal."""
        count = len(self.model.nodes)
        self.statusbar.showMessage(f"Node removed • {count} node{'s' if count != 1 else ''}")
    
    def _on_selection_changed(self, selected_ids: list):
        """Handle selection change."""
        count = len(selected_ids)
        if count > 0:
            self.statusbar.showMessage(f"{count} node{'s' if count != 1 else ''} selected")
        else:
            self.statusbar.showMessage("Ready")
    
    def _on_palette_double_click(self, definition):
        """Handle double-click on palette item to add node at center."""
        # Get center of the view in scene coordinates
        center = self.view.mapToScene(self.view.viewport().rect().center())
        self.scene.add_node(definition, center)
    
    def _on_new(self):
        """Create a new empty workflow."""
        if self.model.nodes:
            reply = QMessageBox.question(
                self,
                "New Workflow",
                "Clear current workflow?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return
        
        self.model.clear()
        self.statusbar.showMessage("New workflow created")
    
    def _on_select_all(self):
        """Select all nodes."""
        for node_id, item in self.scene._node_items.items():
            item.setSelected(True)
    
    def _on_about(self):
        """Show about dialog."""
        QMessageBox.about(
            self,
            "About Workflow Editor",
            "<h3>Workflow Editor</h3>"
            "<p>A node-based workflow tool for measurement systems.</p>"
            "<p><b>Features:</b></p>"
            "<ul>"
            "<li>Drag nodes from the palette</li>"
            "<li>Connect pins by dragging</li>"
            "<li>Drag off Result pins to extract parameters</li>"
            "<li>Right-click to add nodes</li>"
            "<li>Middle-mouse to pan</li>"
            "<li>Scroll wheel to zoom</li>"
            "</ul>"
        )