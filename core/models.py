from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum, auto
import uuid

class PinDirection(Enum):
    INPUT = auto()
    OUTPUT = auto()


class PinType(Enum):
    EXECUTION = auto() # Flow control
    DATA = auto()       # Generic data
    RESULT = auto()     # Measurement result
    PARAMETER = auto()  # Result parameter


class NodeType(Enum):
    MEASUREMENT = auto() # Measurement nodes with result output
    DATA = auto()        # Data/parameter notes
    UTILITY = auto()     # Utility nodes


@dataclass
class PinDefinition:
    """
    Definition of a pin on a node.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    direction: PinDirection = PinDirection.INPUT
    pin_type: PinType = PinType.DATA
    data_type: Optional[str] = None # Optional type hint

    def __hash__(self):
        return hash(self.id)
    

@dataclass
class NodeDefinition:
    """
    Definition of a node type (template).
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    node_type: NodeType = NodeType.UTILITY
    category: str = "General"
    description: str = ""
    input_pins: List[PinDefinition] = field(default_factory=list)
    output_pins: List[PinDefinition] = field(default_factory=list)

    # For measurement nodes: the result parameters available
    result_parameters: List[str] = field(default_factory=list)

    # Visual properties
    color: Optional[str] = None


@dataclass
class NodeInstance:
    """
    An instance of a node placed on the canvas.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    definition: Optional[NodeDefinition] = None
    x: float = 0.0
    y: float = 0.0

    # Runtime state
    selected: bool = False

    def __hash__(self):
        return hash(self.id)
    

@dataclass
class Connection:
    """
    A connection between two pins.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_node_id: str = ""
    source_pin_id: str = ""
    target_node_id: str = ""
    target_pin_id: str = ""

    def __hash__(self):
        return hash(self.id)
    

class WorkflowModel:
    """
    Central model containing all workflow data.
    """

    def __init__(self):
        self.nodes: Dict[str, NodeInstance] = {}
        self.connections: Dict[str, Connection] = {}
        self._listeners = []

    def add_listener(self, listener):
        """
        Add a listener for model changes.
        """
        self._listeners.append(listener)

    def remove_listener(self, listener):
        """
        Remove a listener.
        """
        if listener in self._listeners:
            self._listeners.remove(listener)

    def _notify(self, event_type: str, data: Any = None):
        """
        Notify all listeners of a change.
        """
        for listener in self._listeners:
            listener(event_type, data)

    def add_node(self, node: NodeInstance) -> NodeInstance:
        """
        Add a node to the workflow.
        """
        self.nodes[node.id] = node
        self._notify('node_added', node)
        return node
    
    def remove_node(self, node_id: str):
        """
        Remove a node and its connections.
        """
        if node_id in self.nodes:
            # Remove all connections to/from this node
            connections_to_remove = [
                conn_id for conn_id, conn in self.connections.items()
                if conn.source_node_id == node_id or conn.target_node_id == node_id
            ]
            for conn_id in connections_to_remove:
                self.remove_connection(conn_id)
            
            node = self.nodes.pop(node_id)
            self._notify('node_removed', node)

    def add_connection(self, connection: Connection) -> Optional[Connection]:
        """
        Add a connection between pins.
        """
        # Validate connection
        if not self._validate_connection(connection):
            return None
        
        # Remove existing connection to target pin
        existing = self._find_connection_to_pin(
            connection.target_node_id,
            connection.target_pin_id
        )
        if existing:
            self.remove_connection(existing.id)

        self.connections[connection.id] = connection
        self._notify('connection_added', connection)
        return connection
    
    def remove_connection(self, connection_id: str):
        """
        Remove a connection.
        """
        if connection_id in self.connections:
            conn = self.connections.pop(connection_id)
            self._notify('connection_removed', conn)

    def _validate_connection(self, connection: Connection) -> bool:
        """
        Validate that a connection is valid.
        """
        source_node = self.nodes.get(connection.source_node_id)
        target_node = self.nodes.get(connection.target_node_id)

        if not source_node or not target_node:
            return False
        
        # Can't connect to self
        if source_node.id == target_node.id:
            return False
        
        # Find the pins
        source_pin = None
        target_pin = None

        for pin in source_node.definition.output_pins:
            if pin.id == connection.source_pin_id:
                source_pin = pin
                break

        for pin in target_node.definition.input_pins:
            if pin.id == connection.target_pin_id:
                target_pin = pin
                break

        if not source_pin or not target_pin:
            return False
        
        return True
    
    def _find_connection_to_pin(self, node_id: str, pin_id: str) -> Optional[Connection]:
        """
        Find an existing connection to a specific input pin.
        """
        for conn in self.connections.values():
            if conn.target_node_id == node_id and conn.target_pin_id == pin_id:
                return conn
            
        return None
    
    def get_node(self, node_id: str) -> Optional[NodeInstance]:
        """
        Get a node by ID.
        """
        return self.nodes.get(node_id)
    
    def clear(self):
        """
        Clear all nodes and connections.
        """
        self.nodes.clear()
        self.connections.clear()
        self._notify('cleared', None)