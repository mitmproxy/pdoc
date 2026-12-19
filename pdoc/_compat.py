# fmt: off
import sys
from typing import TypeGuard

if sys.version_info >= (3, 12):
    from ast import TypeAlias as ast_TypeAlias
else:  # pragma: no cover
    class ast_TypeAlias:
        pass

try:
    from typing_extensions import TypeAliasType as BackportedTypeAliasType
except ImportError:  # pragma: no cover
    class BackportedTypeAliasType:  # type: ignore[no-redef]
        """Placeholder class for TypeAliasType."""

if sys.version_info >= (3, 12):
    from typing import TypeAliasType
else:  # pragma: no cover
    TypeAliasType = BackportedTypeAliasType


def is_type_alias_type(value: object) -> TypeGuard[TypeAliasType | BackportedTypeAliasType]:
    return isinstance(value, (TypeAliasType, BackportedTypeAliasType))

if (3, 10) <= sys.version_info < (3, 10, 1):  # pragma: no cover
    import inspect
    import types

    def formatannotation(annotation) -> str:
        """
        https://github.com/python/cpython/pull/29212
        """
        if isinstance(annotation, types.GenericAlias):
            return str(annotation)
        return inspect.formatannotation(annotation)
else:
    from inspect import formatannotation


__all__ = [
    "ast_TypeAlias",
    "TypeAliasType",
    "formatannotation",
    "is_type_alias_type",
]
