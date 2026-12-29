"""Round trips through the seven WKT geometry types."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from true_wkt.model import (
    ORDINATES,
    Dim,
    GeometryCollection,
    LineString,
    MultiLineString,
    MultiPoint,
    MultiPolygon,
    Point,
    Polygon,
)
from true_wkt.parse import parse

if TYPE_CHECKING:
    from collections.abc import Iterable

    from true_wkt.model import Coordinate, Geometry


def _body(items: Iterable[str]) -> str:
    """Write a list with its parentheses, or EMPTY when it has no members."""
    text = ", ".join(items)
    return f"({text})" if text else "EMPTY"


def _line(points: tuple[Coordinate, ...]) -> str:
    """Write a line or ring without its geometry keyword."""
    return _body(" ".join(map(str, point)) for point in points)


def _point(position: Coordinate | None) -> str:
    """Write a point, distinguishing an empty point from an absent member."""
    return "EMPTY" if position is None else _line((position,))


def _surface(rings: tuple[tuple[Coordinate, ...], ...]) -> str:
    """Write a polygon, preserving empty rings in their original positions."""
    return _body(map(_line, rings))


@pytest.mark.parametrize("dim", list(Dim))
# The first example may also pay for compiling the grammar in an isolated run.
@settings(deadline=None)
@given(data=st.data())
def test_geometry_round_trip(dim: Dim, data: st.DataObject) -> None:
    """Keep each member and its dimension, even inside a nested collection.

    Dropping an empty ring, line or polygon can leave a readable geometry with
    different contents. Compare the whole result with the generated geometry.
    """
    size = ORDINATES[dim]
    tag = f" {dim.value}" if dim.value else ""
    position = st.lists(st.integers(-100, 100), min_size=size, max_size=size).map(tuple)
    line = st.lists(position, max_size=4).map(tuple)
    surface = st.lists(line, max_size=3).map(tuple)

    point = data.draw(st.none() | position)
    points = tuple(data.draw(st.lists(st.none() | position, max_size=4)))
    coordinates = data.draw(line)
    lines = tuple(data.draw(st.lists(line, max_size=3)))
    rings = data.draw(surface)
    surfaces = tuple(data.draw(st.lists(surface, max_size=3)))

    members: list[tuple[str, Geometry]] = [
        (f"POINT{tag} {_point(point)}", Point(dim, point)),
        (f"LINESTRING{tag} {_line(coordinates)}", LineString(dim, coordinates)),
        (f"POLYGON{tag} {_surface(rings)}", Polygon(dim, rings)),
        (
            f"MULTIPOINT{tag} {_body(map(_point, points))}",
            MultiPoint(dim, points),
        ),
        (
            f"MULTILINESTRING{tag} {_body(map(_line, lines))}",
            MultiLineString(dim, lines),
        ),
        (
            f"MULTIPOLYGON{tag} {_body(map(_surface, surfaces))}",
            MultiPolygon(dim, surfaces),
        ),
    ]
    for text, geometry in members:
        assert parse(text) == geometry

    inner = _body(text for text, _ in members)
    collection = GeometryCollection(dim, tuple(geometry for _, geometry in members))
    nested = f"GEOMETRYCOLLECTION{tag} (GEOMETRYCOLLECTION{tag} {inner})"
    assert parse(nested) == GeometryCollection(dim, (collection,))
