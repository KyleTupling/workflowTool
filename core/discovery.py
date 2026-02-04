import inspect
import importlib
import pkgutil
from dataclasses import dataclass, field
from typing import Any, Optional

import measurements as _measurements_pkg
from measurements.base import BaseMeasurement

@dataclass
class ParamInfo:
    name:       str
    annotation: Optional[str]   = None
    default:    Any             = None
    required:   bool            = True


@dataclass
class ClassInfo:
    class_name:   str
    display_name: str
    module:       str
    category:     str
    description:  str
    color:        str
    params:       list[ParamInfo] = field(default_factory=list)
    cls:          Any             = None   # actual class reference (not serialised)


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------

def _extract_params(cls: type) -> list[ParamInfo]:
    """Pull parameter info from __init__ signature (skips 'self')."""
    sig = inspect.signature(cls.__init__)
    params = []
    for name, p in sig.parameters.items():
        if name == "self":
            continue
        params.append(ParamInfo(
            name       = name,
            annotation = (
                str(p.annotation)
                if p.annotation is not inspect.Parameter.empty
                else None
            ),
            default  = (
                p.default
                if p.default is not inspect.Parameter.empty
                else None
            ),
            required = p.default is inspect.Parameter.empty,
        ))
    return params


def discover_classes(package=_measurements_pkg) -> dict[str, ClassInfo]:
    """
    Walk *package*, import every module, and collect concrete
    BaseMeasurement subclasses.

    Returns a dict keyed by class name.
    """
    registry: dict[str, ClassInfo] = {}

    for _importer, modname, _ispkg in pkgutil.walk_packages(
        path   = package.__path__,
        prefix = package.__name__ + ".",
    ):
        try:
            module = importlib.import_module(modname)
        except Exception as exc:                       # noqa: BLE001
            print(f"[discovery] failed to import {modname}: {exc}")
            continue

        for name, obj in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(obj, BaseMeasurement)
                and obj is not BaseMeasurement
                and not inspect.isabstract(obj)
            ):
                registry[name] = ClassInfo(
                    class_name   = name,
                    display_name = obj._get_display_name(),
                    module       = modname,
                    category     = obj.category,
                    description  = obj.description,
                    color        = obj.color,
                    params       = _extract_params(obj),
                    cls          = obj,
                )

    return registry


# ---------------------------------------------------------------------------
# Convenience: serialisable snapshot (no live class refs)
# ---------------------------------------------------------------------------

def registry_to_dict(registry: dict[str, ClassInfo]) -> dict:
    """Convert registry to a plain dict suitable for JSON / GUI consumption."""
    out = {}
    for key, info in registry.items():
        out[key] = {
            "class_name":   info.class_name,
            "display_name": info.display_name,
            "module":       info.module,
            "category":     info.category,
            "description":  info.description,
            "color":        info.color,
            "params": [
                {
                    "name":       p.name,
                    "annotation": p.annotation,
                    "default":    p.default,
                    "required":   p.required,
                }
                for p in info.params
            ],
        }
    return out