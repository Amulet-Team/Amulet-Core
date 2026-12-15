from __future__ import annotations

from typing import Any
from copy import copy, deepcopy
from enum import IntEnum

import numpy
import numpy.typing


from amulet.api.partial_3d_array import UnboundedPartial3DArray

# A 16x16 2D numpy array
Biomes2DArray = numpy.typing.NDArray[numpy.uint32]

# An X*Y*Z section array
Biomes3DSectionArray = numpy.typing.NDArray[numpy.uint32]


def _resize_nearest(
    src: numpy.ndarray, new_shape: tuple[int, ...], fill_value: int = 0
) -> numpy.ndarray:
    """
    Nearest-neighbour resize of an N-D array using only NumPy.

    :param src: input array, any dtype, any number of dimensions
    :param new_shape: target shape. tuple of 1 or more non-negative integers
    :param fill_value: used only when the source has a zero-size axis but the target is non-empty (there is nothing to sample from)
    :return: A new array with shape new_shape scaled from src
    """
    if len(new_shape) == 0 or any(n < 0 for n in new_shape):
        raise ValueError("new_shape must be a tuple of at least one non-negative int")

    if 0 in new_shape:
        # Destination is an empty array
        return numpy.empty(new_shape, dtype=src.dtype)

    if 0 in src.shape:
        # src is an empty array
        return numpy.full(new_shape, fill_value, dtype=src.dtype)

    src_dim = src.ndim
    dst_dim = len(new_shape)
    if dst_dim > src_dim:
        # Add dimensions
        src = src.reshape(src.shape + (1,) * (dst_dim - src_dim))
    elif dst_dim < src_dim:
        # Take first slice of extra dimensions
        src = src[(slice(None),) * dst_dim + (0,) * (src_dim - dst_dim)]

    if src.shape == new_shape:
        return src.copy()

    # For each axis, map every output index to a source index.
    # Integer arithmetic (pixel-centre sampling): floor((2i+1) * s / (2n)).
    # Always lands in [0, s-1], so no clamping is needed and there are no
    # float rounding issues.
    idx = [
        ((2 * numpy.arange(n, dtype=numpy.int64) + 1) * s) // (2 * n)
        for s, n in zip(src.shape, new_shape)
    ]
    return src[numpy.ix_(*idx)]


class Biomes3D(UnboundedPartial3DArray):
    """
    The Biomes3D class is designed to represent a 3D integer array but with no vertical height limit.
    Section shape can vary between instances. Defaults to 4x4x4.

    See :class:`UnboundedPartial3DArray` for more information on how this works.
    """

    def __init__(
        self,
        input_array: dict[int, Biomes3DSectionArray] | Biomes3D | None = None,
        section_shape: tuple[int, int, int] = (4, 4, 4),
    ):
        """
        Construct a :class:`Biomes3D` class from the given data.

        :param input_array:
            a) a dictionary converting sub-chunk id to a numpy array.
            b) an instance of :class:`Biomes3D`
            c) None (converted to an empty dictionary)
            If an array shape does not match section_shape it will be sliced/padded to the correct size.
        :param section_shape:
            The shape of each section in the array.
        """
        if input_array is None:
            input_array = {}
        elif isinstance(input_array, Biomes3D):
            input_array: dict = deepcopy(input_array._sections)
        elif not isinstance(input_array, dict):
            raise Exception(
                f"input_array must be dict[int, Biomes3DSectionArray] | Biomes3D | None, got {input_array}"
            )
        input_array = {
            key: _resize_nearest(arr, section_shape) for key, arr in input_array.items()
        }
        super().__init__(numpy.uint32, 0, section_shape, (0, 16), sections=input_array)


class BiomesShape(IntEnum):
    """
    An enum of the different states the :class:`Biomes` class can be in.

    >>> ShapeNull = 0  # The biome array does not exist
    >>> Shape2D = 2  # The biome array is a 2D array
    >>> Shape3D = 3  # The biome array is a 3D array with 4x4x4 shape
    >>> Shape3DOther = 4  # The biome array is a 3D array with shape not equal to 4x4x4.
    """

    ShapeNull = 0  # doc: The biome array does not exist
    Shape2D = 2  # doc: The biome array is a 2D array
    Shape3D = 3  # doc: The biome array is a 3D array with 4x4x4 shape
    Shape3DOther = (
        4  # doc: The biome array is a 3D array with shape not equal to 4x4x4.
    )


class Biomes:
    """
    Biomes is a class used to store a 2D biome array and/or 3D biome array and facilitate switching between them.

    There are four states biomes can be in.

    The first is a blank state where no biomes are defined. This is used when a chunk is partially generated and the biomes array has not be created.

    The second is a 2D array of size (16, 16) used for old Java worlds and Bedrock worlds.

    The third is the 3D 4x4x4 state used since Java 1.15. See :class:`Biomes3D` for more information.

    The fourth is the 3D state with shape not equal to 4x4x4.
    """

    __slots__ = ("_array",)
    _array: Biomes2DArray | Biomes3D | None

    def __init__(
        self,
        array: Biomes2DArray | Biomes3D | dict[int, Biomes3DSectionArray] | None = None,
    ):
        """
        Construct a new instance of :class:`Biomes`

        :param array: The array to initialise with. Can be None or not defined to have the empty state.
        """
        if array is None:
            self._array = None
        elif isinstance(array, numpy.ndarray):
            if array.shape != (16, 16):
                raise TypeError("If Biomes is given an ndarray it must be 16x16")
            self._array = array.copy()
        elif isinstance(array, dict):
            self._array = Biomes3D(array, (4, 4, 4))
        elif isinstance(array, Biomes3D):
            self._array = array
        else:
            raise TypeError

    @property
    def dimension(self) -> BiomesShape:
        """
        The number of dimensions the data has

        :attr:`BiomesShape.ShapeNull` when there is no data.
        Will error if you try accessing data from it without converting to one of the other formats.

        :attr:`BiomesShape.Shape2D` when the data is a 2D (16, 16) numpy array.

        :attr:`BiomesShape.Shape3D` when the data is a 3D (4, inf, 4) :class:`Biomes3D` array made of sections of size 4x4x4.

        :attr:`BiomesShape.Shape3DOther` when the data is a 3D with a section shape not equal to 4x4x4.
        """
        if self._array is None:
            return BiomesShape.ShapeNull
        elif isinstance(self._array, numpy.ndarray):
            return BiomesShape.Shape2D
        elif isinstance(self._array, Biomes3D):
            if self._array.section_shape == (4, 4, 4):
                return BiomesShape.Shape3D
            else:
                return BiomesShape.Shape3DOther
        else:
            raise RuntimeError

    def convert_to_2d(self):
        """
        Convert the data to the 2D 16x16 format from whatever format it was in.

        If it was in the Null state it will be initialised with the first entry in the :obj:`~amulet.api.registry.biome_manager.BiomeManager`.

        In this mode this class will behave like a numpy array.
        """
        if self._array is None:
            self._array = numpy.zeros((16, 16), numpy.uint32)
        elif isinstance(self._array, Biomes3D):
            # convert from 3D
            self._array = _resize_nearest(
                numpy.asarray(self._array[:, 0, :])[:, 0, :], (16, 16)
            )

    def convert_to_3d(self, section_shape: tuple[int, int, int] = (4, 4, 4)):
        """
        Convert the data to the 3D (X, inf, Z) format from whatever format it was in.

        If it was in the Null state it will be initialised with the first entry in the :class:`~amulet.api.registry.biome_manager.BiomeManager`.

        In this mode this class will behave like the :class:`Biomes3D` class.
        """
        if self._array is None:
            self._array = Biomes3D({}, section_shape)
        elif isinstance(self._array, numpy.ndarray):
            # convert from 2D
            section = _resize_nearest(self._array.reshape((16, 1, 16)), section_shape)
            self._array = Biomes3D({cy: section for cy in range(-4, 20)}, section_shape)
        elif (
            isinstance(self._array, Biomes3D)
            and self._array.section_shape != section_shape
        ):
            self._array = Biomes3D(self._array, section_shape)

    def _get_active(self) -> Biomes2DArray | Biomes3D:
        if self._array is None:
            raise Exception(
                "You are trying to use Biomes but have not picked a format. Use one of the convert methods to specify the format."
            )
        return self._array

    def copy(self) -> Biomes:
        return copy(self)

    def __getstate__(self) -> tuple[Biomes2DArray | Biomes3D | None]:
        return (self._array,)

    def __setstate__(self, array: tuple[Biomes2DArray | Biomes3D | None]) -> None:
        self._array = array[0]

    def __getattr__(self, item: str) -> Any:
        if item == "__deepcopy__":
            raise AttributeError
        return getattr(self._get_active(), item)

    def __contains__(self, item):
        return item in self._get_active()

    def __getitem__(self, item):
        return self._get_active()[item]

    def __setitem__(self, key, value):
        self._get_active()[key] = value
