from enum import IntFlag


class BlendingHeights:
    """The height values to blend new terrain to."""

    def __init__(self) -> None:
        self.n: float = 64.0
        self.nne: float = 64.0
        self.ne: float = 64.0
        self.ene: float = 64.0
        self.e: float = 64.0
        self.ese: float = 64.0
        self.se: float = 64.0
        self.sse: float = 64.0
        self.s: float = 64.0
        self.ssw: float = 64.0
        self.sw: float = 64.0
        self.wsw: float = 64.0
        self.w: float = 64.0
        self.wnw: float = 64.0
        self.nw: float = 64.0
        self.nnw: float = 64.0


class BlendingNeighbours(IntFlag):
    """
    A bit-field tracking if a neighbour chunk exists.
    If the bit is set, the game won't blend in that direction.
    """

    North = 1
    NorthEast = 2
    East = 4
    SouthEast = 8
    South = 16
    SouthWest = 32
    West = 64
    NorthWest = 128


class Blending:
    def __init__(
        self,
        min_section: int,
        max_section: int,
        heights: BlendingHeights | None,
        version: int | None = None,
        neighbours: BlendingNeighbours = BlendingNeighbours(255),
    ) -> None:
        self.min_section = min_section
        self.max_section = max_section
        self.heights: BlendingHeights | None = heights
        self.version = version
        self.neighbours = neighbours
