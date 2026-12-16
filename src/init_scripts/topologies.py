"""
Qubit topologies for the init scripts.

A :class:`Topology` is a plain description (qubit names, couplings, drawing positions) that
``helper_configure_topology`` in ``_common`` turns into device elements, edges and feedlines.
No hardware package is imported here, so the generators can be inspected anywhere::

    from init_scripts.topologies import ladder, square, hexagonal, heavy_hex, star, surface_code

    t = surface_code(distance=3, n_logical=2)   # the 3x7 lattice of arXiv:2611.23165
    t.with_role("data"), t.groups["L1"], t.neighbours("x1")
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

Namer = Callable[[int], str]
_q: Namer = "q{}".format


@dataclass
class Topology:
    """Qubit names, the couplings between them and where to draw them.

    ``edges`` are ``(a, b)`` pairs in the order the edge factories use (``(control, target)``,
    ``(child, parent)`` or ``(auxiliary, data)``); ``roles`` and ``groups`` are optional
    labels (e.g. ``"data"`` / ``"x"`` / ``"z"`` and the logical patches of a surface code).
    """

    qubits: list[str]
    edges: list[tuple[str, str]]
    positions: dict[str, tuple[float, float]] = field(default_factory=dict)
    roles: dict[str, str] = field(default_factory=dict)
    groups: dict[str, list[str]] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.qubits)

    def with_role(self, role: str) -> list[str]:
        """The qubits labelled ``role`` (all of them when the topology has no roles)."""
        return [q for q in self.qubits if self.roles.get(q, role) == role]

    def neighbours(self, name: str) -> list[str]:
        """The qubits coupled to ``name``."""
        return [b if a == name else a for a, b in self.edges if name in (a, b)]

    def degree(self, name: str) -> int:
        return len(self.neighbours(name))


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------

def ladder(qubits: int | Sequence[str], name: Namer = _q) -> Topology:
    """A chain: ``n`` qubits (or the given names), each coupled to the next one."""
    names = [name(i) for i in range(qubits)] if isinstance(qubits, int) else list(qubits)
    return Topology(
        qubits=names,
        edges=list(zip(names, names[1:])),
        positions={q: (i, 0) for i, q in enumerate(names)},
    )


def square(rows: int, cols: int, name: Namer = _q) -> Topology:
    """A ``rows`` x ``cols`` grid, each qubit coupled to its horizontal and vertical neighbours.

    Qubit ``i`` sits at row ``i // cols``, column ``i % cols``.
    """
    grid = {(r, c): name(r * cols + c) for r in range(rows) for c in range(cols)}
    edges = []
    for (r, c), q in grid.items():
        if c + 1 < cols:
            edges.append((q, grid[r, c + 1]))
        if r + 1 < rows:
            edges.append((q, grid[r + 1, c]))
    return Topology(list(grid.values()), edges, {q: (c, r) for (r, c), q in grid.items()})


def hexagonal(rows: int, cols: int, name: Namer = _q) -> Topology:
    """A honeycomb (hexagonal) lattice: every qubit has at most three neighbours.

    Built as a ``rows`` x ``cols`` brick wall: all horizontal couplings of the grid, and the
    vertical coupling between rows ``r`` and ``r + 1`` only at the columns with ``(r + c)`` even.
    """
    grid = {(r, c): name(r * cols + c) for r in range(rows) for c in range(cols)}
    edges = []
    for (r, c), q in grid.items():
        if c + 1 < cols:
            edges.append((q, grid[r, c + 1]))
        if r + 1 < rows and (r + c) % 2 == 0:
            edges.append((q, grid[r + 1, c]))
    return Topology(list(grid.values()), edges, {q: (c, r) for (r, c), q in grid.items()})


def heavy_hex(rows: int, cols: int, name: Namer = _q) -> Topology:
    """An IBM-style heavy-hexagon lattice.

    ``rows`` horizontal chains of ``cols`` qubits (named first, row-major), joined by single
    bridge qubits every fourth column, offset by two columns between successive pairs of
    chains. Chain qubits have two or three neighbours, bridge qubits two.
    """
    chains = {(r, c): name(r * cols + c) for r in range(rows) for c in range(cols)}
    qubits = list(chains.values())
    positions = {q: (c, 2 * r) for (r, c), q in chains.items()}
    edges = [(chains[r, c], chains[r, c + 1]) for r in range(rows) for c in range(cols - 1)]
    roles = {q: "chain" for q in qubits}
    for r in range(rows - 1):
        for c in range(0 if r % 2 == 0 else 2, cols, 4):
            bridge = name(len(qubits))
            qubits.append(bridge)
            roles[bridge] = "bridge"
            positions[bridge] = (c, 2 * r + 1)
            edges += [(chains[r, c], bridge), (bridge, chains[r + 1, c])]
    return Topology(qubits, edges, positions, roles)


def star(n: int, centre: int = 0, name: Namer = _q) -> Topology:
    """``n`` qubits with qubit ``centre`` coupled to every other one (edges are ``(centre, leaf)``)."""
    names = [name(i) for i in range(n)]
    hub = names[centre]
    leaves = [q for q in names if q != hub]
    positions = {hub: (0.0, 0.0)}
    for k, q in enumerate(leaves):
        angle = 2 * math.pi * k / len(leaves)
        positions[q] = (round(math.cos(angle), 3), round(math.sin(angle), 3))
    return Topology(names, [(hub, q) for q in leaves], positions, {hub: "centre", **{q: "leaf" for q in leaves}})


def surface_code(
    distance: int,
    n_logical: int = 1,
    cols: int | None = None,
    data_name: Namer = "d{}".format,
    x_name: Namer = "x{}".format,
    z_name: Namer = "z{}".format,
) -> Topology:
    """A rotated surface code: ``distance`` rows of data qubits, ``n_logical`` patches side by side.

    The data qubits form a ``distance`` x ``cols`` grid (``cols = n_logical * distance + n_logical - 1``
    by default: the patches plus one column between each pair, as in the 3x7 lattice of
    arXiv:2611.23165). One auxiliary qubit sits on every stabilizer plaquette, coupled to its
    two (boundary) or four (bulk) data qubits; X-type plaquettes checkerboard with Z-type ones,
    with the weight-two X stabilizers on the top and bottom edges and the weight-two Z ones on
    the left and right edges. Names are 1-based: ``d1..`` row-major, ``x1..`` / ``z1..`` by
    column then row. Edges are ``(auxiliary, data)``. ``roles`` are ``"data"`` / ``"x"`` / ``"z"``
    and ``groups["L1"]``, ``groups["L2"]``, ... hold the data qubits of each logical patch.
    """
    d, w = distance, cols if cols is not None else n_logical * distance + n_logical - 1
    data = {(r, c): data_name(r * w + c + 1) for r in range(d) for c in range(w)}
    qubits = list(data.values())
    roles = {q: "data" for q in qubits}
    positions = {q: (c, r) for (r, c), q in data.items()}
    edges: list[tuple[str, str]] = []
    count = {"x": 0, "z": 0}
    # plaquette (r, c) covers data (r, c), (r, c+1), (r+1, c), (r+1, c+1); boundary rows/columns are -1 and d-1 / w-1
    for c in range(-1, w):
        for r in range(-1, d):
            kind = "x" if (r + c) % 2 == 0 else "z"
            in_rows, in_cols = 0 <= r < d - 1, 0 <= c < w - 1
            if not (
                (in_rows and in_cols)
                or (in_cols and r in (-1, d - 1) and kind == "x")
                or (in_rows and c in (-1, w - 1) and kind == "z")
            ):
                continue
            count[kind] += 1
            aux = (x_name if kind == "x" else z_name)(count[kind])
            qubits.append(aux)
            roles[aux] = kind
            positions[aux] = (c + 0.5, r + 0.5)
            edges += [(aux, data[rr, cc]) for rr in (r, r + 1) for cc in (c, c + 1) if (rr, cc) in data]
    groups = {}
    for k in range(n_logical):
        c0 = k * (distance + 1)
        groups[f"L{k + 1}"] = [data[r, c] for r in range(d) for c in range(c0, min(c0 + distance, w))]
    return Topology(qubits, edges, positions, roles, groups)
