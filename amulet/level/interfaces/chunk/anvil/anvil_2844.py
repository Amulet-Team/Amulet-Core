from __future__ import annotations
from typing import Tuple, Dict, Optional
from math import prod
import sys

import numpy

from amulet_nbt import (
    CompoundTag,
    ListTag,
    ByteTag,
    IntTag,
    LongTag,
    FloatTag,
    DoubleTag,
    LongArrayTag,
    StringTag,
    AnyNBT,
)

from amulet.api.chunk import Chunk
from amulet.api.chunk.biomes import Biomes3D
from amulet.api.chunk.blending import Blending, BlendingNeighbours, BlendingHeights
from amulet.api.registry import BiomeManager
from amulet.api.data_types import AnyNDArray, BiomeType
from amulet.utils.world_utils import (
    decode_long_array,
    encode_long_array,
)

from .base_anvil_interface import (
    ChunkDataType,
    ChunkPathType,
)
from .anvil_2709 import (
    Anvil2709Interface as ParentInterface,
)

MaxPyFloat = sys.float_info.max
MaxFloat32 = numpy.finfo(numpy.float32).max
MaxFloat64 = numpy.finfo(numpy.float64).max


class Anvil2844Interface(ParentInterface):
    """
    Note that some of these changes happened in earlier snapshots
    Chunk restructuring
    Contents of Level tag moved into root
    Some tags renamed from PascalCase to snake_case
        2844
        Level.Entities -> entities.
        Level.TileEntities -> block_entities.
        Level.TileTicks and Level.ToBeTicked have moved to block_ticks.
        Level.LiquidTicks and Level.LiquidsToBeTicked have moved to fluid_ticks.
        Level.Sections -> sections.
        Level.Structures -> structures.
        Level.Structures.Starts -> structures.starts.
        Level.Sections[].block_states -> sections[].block_states.
        Level.Sections[].biomes -> sections[].biomes
        Added yPos the minimum section y position in the chunk.
        Added below_zero_retrogen containing data to support below zero generation.
        Added blending_data containing data to support blending new world generation with existing chunks.
        2836
        Level.Sections[].BlockStates & Level.Sections[].Palette -> Level.Sections[].block_states.
        Level.Biomes -> Level.Sections[].biomes.
        Level.CarvingMasks[] is now long[] instead of byte[].
    """

    OldLevel: ChunkPathType = ("region", [("Level", CompoundTag)], CompoundTag)
    Level: ChunkPathType = ("region", [], CompoundTag)
    Sections: ChunkPathType = ("region", [("sections", ListTag)], ListTag)
    isLightOn: ChunkPathType = ("region", [("isLightOn", ByteTag)], ByteTag)
    Entities: ChunkPathType = ("region", [("entities", ListTag)], ListTag)
    BlockEntities: ChunkPathType = ("region", [("block_entities", ListTag)], ListTag)
    BlockTicks: ChunkPathType = ("region", [("block_ticks", ListTag)], ListTag)
    ToBeTicked = None
    LiquidTicks: ChunkPathType = ("region", [("fluid_ticks", ListTag)], ListTag)
    LiquidsToBeTicked = None
    Structures: ChunkPathType = ("region", [("structures", CompoundTag)], CompoundTag)
    yPos: ChunkPathType = ("region", [("yPos", IntTag)], IntTag)
    Biomes = None
    BiomesSectionShape = (4, 4, 4)
    BlendingData = ("region", [("blending_data", CompoundTag)], CompoundTag)

    # Changed attributes not listed on the wiki
    xPos: ChunkPathType = ("region", [("xPos", IntTag)], IntTag)
    zPos: ChunkPathType = ("region", [("zPos", IntTag)], IntTag)
    LastUpdate: ChunkPathType = ("region", [("LastUpdate", LongTag)], LongTag)
    InhabitedTime: ChunkPathType = ("region", [("InhabitedTime", LongTag)], LongTag)
    Status: ChunkPathType = ("region", [("Status", StringTag)], StringTag("full"))
    PostProcessing: ChunkPathType = ("region", [("PostProcessing", ListTag)], ListTag)
    Heightmaps: ChunkPathType = ("region", [("Heightmaps", CompoundTag)], CompoundTag)

    def __init__(self):
        super().__init__()
        self._register_decoder(self._decode_blending)
        self._register_encoder(self._encode_blending)
        self._register_post_encoder(self._post_encode_remove_old_level)

    @staticmethod
    def minor_is_valid(key: int):
        return 2844 <= key <= 3337

    def _get_floor_cy(self, data: ChunkDataType):
        return self.get_layer_obj(data, self.yPos, pop_last=True).py_int

    def _decode_block_section(
        self, section: CompoundTag
    ) -> Optional[Tuple[numpy.ndarray, list]]:
        block_states = self.get_obj(section, "block_states", CompoundTag)
        if (
            isinstance(block_states, CompoundTag) and "palette" in block_states
        ):  # 1.14 makes block_palette/blocks optional.
            section_palette = self._decode_block_palette(block_states.pop("palette"))
            data = block_states.pop("data", None)
            if data is None:
                arr = numpy.zeros((16, 16, 16), numpy.uint32)
            else:
                decoded = decode_long_array(
                    data.np_array,
                    16**3,
                    max(4, (len(section_palette) - 1).bit_length()),
                    dense=self.LongArrayDense,
                ).astype(numpy.uint32)
                arr = numpy.transpose(decoded.reshape((16, 16, 16)), (2, 0, 1))
            return arr, section_palette
        else:
            return None

    @staticmethod
    def _decode_biome_palette(palette: ListTag) -> list[BiomeType]:
        return [entry.py_data for entry in palette]

    def _decode_biome_array(
        self, data: AnyNBT | None, palette_size: int
    ) -> numpy.ndarray:
        if data is None:
            # case 1: palette contains one value and data does not exist (undefined zero array)
            # TODO: in the new biome system just leave this as the number
            return numpy.zeros(self.BiomesSectionShape, numpy.uint32)
        elif isinstance(data, LongArrayTag):
            # case 2: palette contains values and data is an index array
            return numpy.transpose(
                decode_long_array(
                    data.np_array,
                    prod(self.BiomesSectionShape),
                    max(1, (palette_size - 1).bit_length()),
                    dense=self.LongArrayDense,
                )
                .astype(numpy.uint32)
                .reshape(self.BiomesSectionShape),
                (2, 0, 1),
            )
        else:
            raise TypeError("Expected LongArrayTag or None")

    def _decode_biome_section(
        self, section: CompoundTag
    ) -> Optional[Tuple[numpy.ndarray, list]]:
        biomes = self.get_obj(section, "biomes", CompoundTag)
        if isinstance(biomes, CompoundTag) and "palette" in biomes:
            section_palette = self._decode_biome_palette(biomes.pop("palette"))
            assert section_palette, "Biome palette cannot be empty"
            data = biomes.pop("data", None)
            arr = self._decode_biome_array(data, len(section_palette))
            return arr, section_palette
        else:
            return None

    def _decode_biomes(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ):
        biomes: Dict[int, numpy.ndarray] = {}
        palette = BiomeManager()

        for cy, section in self._iter_sections(data):
            data = self._decode_biome_section(section)
            if data is not None:
                arr, section_palette = data
                lut = numpy.array(
                    [palette.get_add_biome(biome) for biome in section_palette]
                )
                biomes[cy] = lut[arr].astype(numpy.uint32)

        chunk.biomes = Biomes3D(biomes, self.BiomesSectionShape)
        chunk.biome_palette = palette

    def _decode_block_ticks(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ):
        chunk.misc.setdefault("block_ticks", {}).update(
            self._decode_ticks(self.get_layer_obj(data, self.BlockTicks, pop_last=True))
        )

    def _decode_fluid_ticks(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ):
        chunk.misc.setdefault("fluid_ticks", {}).update(
            self._decode_ticks(
                self.get_layer_obj(data, self.LiquidTicks, pop_last=True)
            )
        )

    def _decode_blending(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ) -> None:
        blending_tag = self.get_layer_obj(data, self.BlendingData, pop_last=True)
        heights_tag = blending_tag.get("heights")
        if isinstance(heights_tag, ListTag):

            def unpack_float(tag: AnyNBT) -> float:
                if isinstance(tag, FloatTag):
                    val = tag.py_float
                    if val == MaxFloat32:
                        return MaxPyFloat
                    return val
                elif isinstance(tag, DoubleTag):
                    val = tag.py_float
                    if val == MaxFloat64:
                        return MaxPyFloat
                    return val
                else:
                    raise TypeError("Expected FloatTag or DoubleTag")

            heights = BlendingHeights()
            heights.nne = unpack_float(heights_tag[0])
            heights.n = unpack_float(heights_tag[1])
            heights.nnw = unpack_float(heights_tag[2])
            heights.nw = unpack_float(heights_tag[3])
            heights.wnw = unpack_float(heights_tag[4])
            heights.w = unpack_float(heights_tag[5])
            heights.wsw = unpack_float(heights_tag[6])
            heights.sw = unpack_float(heights_tag[7])
            heights.ssw = unpack_float(heights_tag[8])
            heights.s = unpack_float(heights_tag[9])
            heights.sse = unpack_float(heights_tag[10])
            heights.se = unpack_float(heights_tag[11])
            heights.ese = unpack_float(heights_tag[12])
            heights.e = unpack_float(heights_tag[13])
            heights.ene = unpack_float(heights_tag[14])
            heights.ne = unpack_float(heights_tag[15])
        else:
            heights = None
        chunk.blending = Blending(
            blending_tag.get("min_section", IntTag(floor_cy)).py_int,
            blending_tag.get("max_section", IntTag(floor_cy + height_cy)).py_int,
            heights,
            None,
            BlendingNeighbours(0),
        )

    def _encode_coords(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ):
        super()._encode_coords(chunk, data, floor_cy, height_cy)
        self.set_layer_obj(data, self.yPos, IntTag(floor_cy))

    def _encode_block_section(
        self,
        chunk: Chunk,
        sections: Dict[int, CompoundTag],
        palette: AnyNDArray,
        cy: int,
    ):
        block_sub_array = numpy.transpose(
            chunk.blocks.get_sub_chunk(cy), (1, 2, 0)
        ).ravel()

        sub_palette_, block_sub_array = numpy.unique(
            block_sub_array, return_inverse=True
        )
        sub_palette = self._encode_block_palette(palette[sub_palette_])
        section = sections.setdefault(cy, CompoundTag())
        block_states = section["block_states"] = CompoundTag({"palette": sub_palette})
        if len(sub_palette) != 1:
            block_states["data"] = LongArrayTag(
                encode_long_array(
                    block_sub_array, dense=self.LongArrayDense, min_bits_per_entry=4
                )
            )

    @staticmethod
    def _encode_biome_palette(palette: list[BiomeType]) -> ListTag:
        return ListTag([StringTag(entry) for entry in palette])

    def _encode_biome_section(
        self,
        chunk: Chunk,
        sections: Dict[int, CompoundTag],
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
                encode_long_array(biome_sub_array, dense=self.LongArrayDense)
            )

    def _encode_biomes(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ):
        sections = self._get_encode_sections(data, floor_cy, height_cy)
        ceil_cy = floor_cy + height_cy
        chunk.biomes.convert_to_3d(self.BiomesSectionShape)
        for cy in chunk.biomes.sections:
            if floor_cy <= cy < ceil_cy:
                self._encode_biome_section(chunk, sections, cy)

    def _encode_block_ticks(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ):
        self.set_layer_obj(
            data, self.BlockTicks, self._encode_ticks(chunk.misc.get("block_ticks", {}))
        )

    def _encode_fluid_ticks(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ):
        self.set_layer_obj(
            data,
            self.LiquidTicks,
            self._encode_ticks(chunk.misc.get("fluid_ticks", {})),
        )

    @staticmethod
    def _encode_blending_heights(values: list[float]) -> ListTag:
        return ListTag(
            [DoubleTag(MaxFloat64 if val == MaxPyFloat else val) for val in values]
        )

    def _encode_blending(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ):
        blending_tag = CompoundTag()
        blending = chunk.blending
        if blending is None:
            blending_tag["min_section"] = IntTag(floor_cy)
            blending_tag["max_section"] = IntTag(floor_cy + height_cy)
        else:
            blending_tag["min_section"] = IntTag(blending.min_section)
            blending_tag["max_section"] = IntTag(blending.max_section)
            heights = blending.heights
            if heights is not None:
                blending_tag["heights"] = self._encode_blending_heights(
                    [
                        heights.nne,
                        heights.n,
                        heights.nnw,
                        heights.nw,
                        heights.wnw,
                        heights.w,
                        heights.wsw,
                        heights.sw,
                        heights.ssw,
                        heights.s,
                        heights.sse,
                        heights.se,
                        heights.ese,
                        heights.e,
                        heights.ene,
                        heights.ne,
                    ]
                )
        self.set_layer_obj(
            data,
            self.BlendingData,
            blending_tag,
        )

    def _post_encode_remove_old_level(
        self, chunk: Chunk, data: ChunkDataType, floor_cy: int, height_cy: int
    ):
        self.get_layer_obj(data, self.OldLevel, pop_last=True)


export = Anvil2844Interface
