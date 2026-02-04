from typing import Dict, List, Optional
from core.models import (
    NodeDefinition,
    NodeType,
    PinDefinition,
    PinDirection,
    PinType
)

from core.discovery import discover_classes

class NodeRegistry:

    def __init__(self):
        self._definitions: Dict[str, NodeDefinition] = {}
        self._categories: Dict[str, List[str]] = {}

    def register(self, definition: NodeDefinition):
        """
        Register a node definition.
        """
        self._definitions[definition.id] = definition

        # Track categories
        if definition.category not in self._categories:
            self._categories[definition.category] = []
        self._categories[definition.category].append(definition.id)

    def get(self, definition_id: str) -> Optional[NodeDefinition]:
        """
        Get a node definition by ID.
        """
        return self._definitions.get(definition_id)
    
    def get_by_name(self, name: str) -> Optional[NodeDefinition]:
        """
        Get a node definition by name.
        """
        for defn in self._definitions.values():
            if defn.name == name:
                return defn
        return None
    
    def get_all(self) -> List[NodeDefinition]:
        """
        Get all registered definitions
        """
        return list(self._definitions.values())
    
    def get_categories(self) -> List[str]:
        """Get all category names."""
        return list(self._categories.keys())
    
    def get_by_category(self, category: str) -> List[NodeDefinition]:
        """Get all definitions in a category."""
        ids = self._categories.get(category, [])
        return [self._definitions[id_] for id_ in ids if id_ in self._definitions]
    
    def get_measurements(self) -> List[NodeDefinition]:
        """Get all measurement node definitions."""
        return [d for d in self._definitions.values() if d.node_type == NodeType.MEASUREMENT]
    
def create_default_registry() -> NodeRegistry:
    registry = NodeRegistry()

    measurement_classes = discover_classes()

    for measurement in measurement_classes.values():
        meas_node = NodeDefinition(
            name=measurement.display_name,
            node_type=NodeType.MEASUREMENT,
            category=measurement.category,
            description=measurement.description,
            input_pins=[
                PinDefinition(name=param.name, direction=PinDirection.INPUT, pin_type=PinType.PARAMETER)
                for param in measurement.params
            ],
            output_pins=[]
        )
        registry.register(meas_node)

    # === UTILITY NODES ===
    
    # Math - Add
    math_add = NodeDefinition(
        name="Add",
        node_type=NodeType.UTILITY,
        category="Math",
        description="Adds two values",
        input_pins=[
            PinDefinition(name="A", direction=PinDirection.INPUT, pin_type=PinType.DATA),
            PinDefinition(name="B", direction=PinDirection.INPUT, pin_type=PinType.DATA),
        ],
        output_pins=[
            PinDefinition(name="Sum", direction=PinDirection.OUTPUT, pin_type=PinType.DATA),
        ],
        color="#607D8B"
    )
    registry.register(math_add)

    return registry

def create_parameter_node(
    source_node_name: str,
    parameter_name: str,
    source_node_id: str,
    source_pin_id: str
) -> NodeDefinition:
    """
    Create a node definition for extracting a specific parameter from a result.
    """
    return NodeDefinition(
        name=f"{parameter_name}",
        node_type=NodeType.DATA,
        category="Parameters",
        description=f"Extracts '{parameter_name}' from {source_node_name} result",
        input_pins=[
            PinDefinition(
                name="Result",
                direction=PinDirection.INPUT,
                pin_type=PinType.RESULT
            )
        ],
        output_pins=[
            PinDefinition(
                name=parameter_name,
                direction=PinDirection.OUTPUT,
                pin_type=PinType.PARAMETER,
                data_type=parameter_name
            )
        ],
        color="#FF9800"
    )