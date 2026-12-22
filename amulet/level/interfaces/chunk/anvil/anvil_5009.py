from __future__ import annotations

from amulet_nbt import ListTag, FloatTag

from .anvil_2844 import MaxFloat32, MaxPyFloat
from .anvil_5006 import (
    Anvil5006Interface as ParentInterface,
)


class Anvil5009Interface(ParentInterface):
    """
    blending_data.heights is ListTag[FloatTag]
    """

    @staticmethod
    def minor_is_valid(key: int):
        return 5009 <= key < 5013

    @staticmethod
    def _encode_blending_heights(values: list[float]) -> ListTag:
        return ListTag(
            [FloatTag(MaxFloat32 if val == MaxPyFloat else val) for val in values]
        )


export = Anvil5009Interface
