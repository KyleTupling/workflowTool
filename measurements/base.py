"""
Base classes for all measurement / workflow step classes.

BaseMeasurement  –  every concrete step inherits from this.
BaseResult       –  every concrete Result dataclass inherits from this.

The discovery system uses BaseMeasurement as the filter to auto-populate
the GUI palette.  BaseResult is purely a runtime / condition-eval helper
and is invisible to discovery.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, fields as dc_fields, asdict
from typing import Any, Optional
import time


# ===========================================================================
# BaseResult  –  structured return value from execute()
# ===========================================================================

@dataclass
class BaseResult:
    """
    Common base for every measurement's Result dataclass.

    Subclasses are plain ``@dataclass`` classes nested inside the
    measurement class (see examples.py).  They gain a few conveniences
    for free:

    * ``to_dict()``   – shallow dict of all fields (JSON-friendly).
    * ``fields()``    – list of field-name strings (useful for the GUI).
    * Attribute access works normally, so condition expressions such as
      ``result.scale_factor > 0.9`` evaluate with a plain ``eval()``.

    Timestamps
    ----------
    ``timestamp`` is populated automatically by ``BaseMeasurement`` after
    ``execute()`` returns — subclasses do **not** need to set it.
    """

    # Every Result gets a timestamp; declared here so it appears last
    # in every subclass without the subclass having to repeat it.
    # (dataclass inheritance puts parent fields first.)
    timestamp: float = 0.0

    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Shallow serialisation to a plain dict."""
        return asdict(self)

    @classmethod
    def fields(cls) -> list[str]:
        """Names of all dataclass fields (includes inherited ones)."""
        return [f.name for f in dc_fields(cls)]

    def __repr__(self) -> str:                      # pragma: no cover
        parts = ", ".join(f"{f.name}={getattr(self, f.name)!r}"
                          for f in dc_fields(self))
        return f"{type(self).__name__}({parts})"


# ===========================================================================
# BaseMeasurement  –  abstract base for every node type
# ===========================================================================

class BaseMeasurement(ABC):
    """
    Abstract base for every node type in a workflow.

    Subclass this and implement ``execute``.  The discovery engine will
    automatically pick up your class and expose it in the GUI palette,
    including all ``__init__`` parameters (with defaults, types, and
    docstrings).

    Each concrete subclass should also define an inner ``Result`` class
    (a ``@dataclass`` that inherits ``BaseResult``) and return an instance
    of it from ``execute``.  The runtime uses that structured result to
    evaluate edge conditions such as ``result.value > 50``.

    Class-level metadata
    --------------------
    display_name : str or None
        Human-readable name shown in the GUI.  Defaults to the class name
        with CamelCase split into words.
    category : str
        Palette group the node appears under (e.g. "Sensors", "Compute").
    description : str
        Short help text shown on hover in the palette.
    color : str
        Hex colour used to tint the node in the canvas.
    """

    # --- class-level metadata (override in subclasses) ---
    display_name: Optional[str] = None          # auto-derived if None
    category:     str            = "General"
    description:  str            = ""
    color:        str            = "#4A90D9"    # default blue

    # ------------------------------------------------------------------
    # Lifecycle  (override as needed)
    # ------------------------------------------------------------------

    def __init__(self):
        self._result: Optional[BaseResult] = None

    @abstractmethod
    def execute(self, **kwargs) -> "BaseResult":
        """
        Run this step.

        Must return an instance of this class's inner ``Result``
        dataclass.  The base class will stamp ``timestamp`` onto it
        automatically after this method returns.
        """
        ...

    def validate(self) -> list[str]:
        """Return a list of validation error strings (empty = OK)."""
        return []

    # ------------------------------------------------------------------
    # Helpers used by the discovery / code-gen layer
    # ------------------------------------------------------------------

    @classmethod
    def _get_display_name(cls) -> str:
        if cls.display_name:
            return cls.display_name
        # CamelCase → "Camel Case"
        import re
        return re.sub(r"(?<!^)(?=[A-Z])", " ", cls.__name__)

    @property
    def result(self) -> Optional[BaseResult]:
        return self._result

    # ------------------------------------------------------------------
    # Result-field introspection  (used by the GUI condition editor)
    # ------------------------------------------------------------------

    @classmethod
    def result_fields(cls) -> list[str]:
        """
        Return the field names of this class's inner Result, or []
        if no Result class is defined.  The GUI can call this to
        populate an autocomplete / hint list for condition expressions.
        """
        inner = getattr(cls, "Result", None)
        if inner is not None and hasattr(inner, "fields"):
            return inner.fields()
        return []