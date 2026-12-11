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

    def __init__(self):
        super().__init__()
        self._set_feature("status", StatusFormats.Java_5116)

    @staticmethod
    def minor_is_valid(key: int):
        return 5116 <= key <= 5200

    def _decode_biome_array(
        self, data: AnyNBT | None, palette_size: int
    ) -> numpy.ndarray:
        if data is None:
            # case 1: palette contains one value and data does not exist (undefined zero array)
            # TODO: in the new biome system just leave this as the number
            return numpy.zeros((4, 4, 4), numpy.uint32)
        elif isinstance(data, LongArrayTag):
            # case 2: palette contains values and data is an index array
            return numpy.transpose(
                decode_long_array(
                    data.np_array,
                    16**3,
                    max(1, (palette_size - 1).bit_length()),
                    dense=self.LongArrayDense,
                )
                .astype(numpy.uint32)
                .reshape((16, 16, 16))[::4, ::4, ::4],
                (2, 0, 1),
            )
        else:
            raise TypeError("Expected LongArrayTag or None")

    def _encode_biome_section(
        self,
        chunk: Chunk,
        sections: dict[int, CompoundTag],
        cy: int,
    ):
        biome_sub_array = numpy.transpose(
            chunk.biomes.get_section(cy), (1, 2, 0)
        ).ravel()

        sub_palette_, biome_sub_array = numpy.unique(
            biome_sub_array, return_inverse=True
        )
        sub_palette = self._encode_biome_palette(chunk.biome_palette[sub_palette_])
        biomes = sections[cy]["biomes"] = CompoundTag({"palette": sub_palette})
        if len(sub_palette) != 1:
            biomes["data"] = LongArrayTag(
                encode_long_array(
                    numpy.kron(
                        biome_sub_array.reshape(4, 4, 4), numpy.ones((4, 4, 4))
                    ).ravel(),
                    dense=self.LongArrayDense,
                )
            )


export = Anvil5116Interface
