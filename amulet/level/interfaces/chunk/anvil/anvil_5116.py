from __future__ import annotations

import numpy

from amulet_nbt import AnyNBT, StringTag, LongArrayTag, CompoundTag

from amulet.utils.world_utils import (
    decode_long_array,
    encode_long_array,
)
from amulet.api.chunk import Chunk, StatusFormats

from .base_anvil_interface import ChunkPathType
from .anvil_5013 import (
    Anvil5013Interface as ParentInterface,
)


class Anvil5116Interface(ParentInterface):
    """
    Biomes are now 16x16x16 per sub-chunk
    Status -> status

    The updator moves the 4x biome array to noise_biomes and updates status.
    """

    Status: ChunkPathType = (
        "region",
        [("status", StringTag)],
        StringTag("minecraft:full"),
    )
    BiomesSectionShape = (16, 16, 16)

    def __init__(self):
        super().__init__()
        self._set_feature("status", StatusFormats.Java_5116)

    @staticmethod
    def minor_is_valid(key: int):
        return 5116 <= key <= 5200


export = Anvil5116Interface
