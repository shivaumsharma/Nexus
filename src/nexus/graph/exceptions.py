"""
exceptions.py

Custom exceptions used throughout the Nexus graph engine.

Each error also subclasses the closest builtin exception type
(ValueError / TypeError / KeyError) so existing callers that catch
builtins keep working, while callers that want to be specific about
graph errors can catch GraphError (or a subtype) instead.
"""


class GraphError(Exception):
    """Base exception for all graph-related errors."""


class DuplicateNodeError(GraphError, ValueError):
    """Raised when attempting to add a node that already exists."""


class NodeNotFoundError(GraphError, ValueError):
    """Raised when a requested node does not exist."""


class DuplicateEdgeError(GraphError, ValueError):
    """Raised when attempting to add a duplicate edge."""


class InvalidEdgeError(GraphError, ValueError):
    """Raised when an edge violates graph constraints."""


class EdgeNotFoundError(GraphError, ValueError):
    """Raised when a requested edge does not exist."""


class GraphCycleError(GraphError, ValueError):
    """Raised when an operation that requires acyclicity encounters a cycle."""
