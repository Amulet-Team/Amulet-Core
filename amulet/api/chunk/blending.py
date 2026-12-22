from enum import IntFlag
import sys

MaxPyFloat = sys.float_info.max


class BlendingHeights:
    """The height values to blend new terrain to."""

    def __init__(self) -> None:
        self.n: float = MaxPyFloat
        self.nne: float = MaxPyFloat
        self.ne: float = MaxPyFloat
        self.ene: float = MaxPyFloat
        self.e: float = MaxPyFloat
        self.ese: float = MaxPyFloat
        self.se: float = MaxPyFloat
        self.sse: float = MaxPyFloat
        self.s: float = MaxPyFloat
        self.ssw: float = MaxPyFloat
        self.sw: float = MaxPyFloat
        self.wsw: float = MaxPyFloat
        self.w: float = MaxPyFloat
        self.wnw: float = MaxPyFloat
        self.nw: float = MaxPyFloat
        self.nnw: float = MaxPyFloat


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
