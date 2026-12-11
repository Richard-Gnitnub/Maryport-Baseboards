"""Small GEOS adapter for the in-workspace NC geometry checks."""
from ctypes import CDLL, POINTER, byref, c_byte, c_char_p, c_double, c_int, c_uint, c_void_p
from ctypes.util import find_library
from math import hypot

lib = CDLL(find_library("geos_c"))


def function(name, result, *arguments):
    fn = getattr(lib, name)
    fn.restype = result
    fn.argtypes = arguments
    return fn


pointer = c_void_p
context = function("GEOS_init_r", pointer)()
_create_reader = function("GEOSWKTReader_create_r", pointer, pointer)
_read = function("GEOSWKTReader_read_r", pointer, pointer, pointer, c_char_p)
_reader = _create_reader(context)
_destroy = function("GEOSGeom_destroy_r", None, pointer, pointer)
_clone = function("GEOSGeom_clone_r", pointer, pointer, pointer)
_union = function("GEOSUnion_r", pointer, pointer, pointer, pointer)
_unary_union = function("GEOSUnaryUnion_r", pointer, pointer, pointer)
_difference = function("GEOSDifference_r", pointer, pointer, pointer, pointer)
_intersect = function("GEOSIntersection_r", pointer, pointer, pointer, pointer)
_collection = function("GEOSGeom_createCollection_r", pointer, pointer, c_int, POINTER(pointer), c_uint)
_buffer = function("GEOSBuffer_r", pointer, pointer, pointer, c_double, c_int)
_simplify = function("GEOSTopologyPreserveSimplify_r", pointer, pointer, pointer, c_double)
_exterior = function("GEOSGetExteriorRing_r", pointer, pointer, pointer)
_size = function("GEOSGetNumGeometries_r", c_int, pointer, pointer)
_geom_at = function("GEOSGetGeometryN_r", pointer, pointer, pointer, c_int)
_type = function("GEOSGeomTypeId_r", c_int, pointer, pointer)
_area = function("GEOSArea_r", c_int, pointer, pointer, POINTER(c_double))
_dist = function("GEOSDistance_r", c_int, pointer, pointer, pointer, POINTER(c_double))
_hausdorff = function("GEOSHausdorffDistance_r", c_int, pointer, pointer, pointer, POINTER(c_double))
_contains = function("GEOSContains_r", c_byte, pointer, pointer, pointer)
_valid = function("GEOSisValid_r", c_byte, pointer, pointer)
_empty = function("GEOSisEmpty_r", c_byte, pointer, pointer)
_seq = function("GEOSGeom_getCoordSeq_r", pointer, pointer, pointer)
_count = function("GEOSCoordSeq_getSize_r", c_int, pointer, pointer, POINTER(c_uint))
_xy = function("GEOSCoordSeq_getXY_r", c_int, pointer, pointer, c_uint, POINTER(c_double), POINTER(c_double))


class Geometry:
    def __init__(self, handle):
        if not handle:
            raise ValueError("GEOS could not construct the requested geometry")
        self.handle = handle

    def __del__(self):
        if getattr(self, "handle", None):
            _destroy(context, self.handle)

    @classmethod
    def from_wkt(cls, wkt):
        return cls(_read(context, _reader, wkt.encode("ascii")))

    @property
    def type_id(self):
        return _type(context, self.handle)

    @property
    def valid(self):
        return _valid(context, self.handle) == 1

    @property
    def empty(self):
        return _empty(context, self.handle) == 1

    @property
    def area(self):
        value = c_double()
        if not _area(context, self.handle, byref(value)):
            raise ValueError("GEOS area calculation failed")
        return value.value

    def distance(self, other, operation=_dist):
        value = c_double()
        if not operation(context, self.handle, other.handle, byref(value)):
            raise ValueError("GEOS distance calculation failed")
        return value.value

    def hausdorff(self, other):
        return self.distance(other, _hausdorff)

    def contains(self, other):
        return _contains(context, self.handle, other.handle) == 1

    def buffer(self, amount, quadrants=12):
        return Geometry(_buffer(context, self.handle, amount, quadrants))

    def simplify(self, amount):
        return Geometry(_simplify(context, self.handle, amount))

    def difference(self, other):
        return Geometry(_difference(context, self.handle, other.handle))

    def intersection(self, other):
        return Geometry(_intersect(context, self.handle, other.handle))

    @classmethod
    def union(cls, items):
        handles = [_clone(context, obj.handle) for obj in items]
        many = cls(_collection(context, 7, (pointer * len(handles))(*handles), len(handles)))
        return cls(_unary_union(context, many.handle))

    def parts(self):
        for i in range(_size(context, self.handle)):
            yield Geometry(_clone(context, _geom_at(context, self.handle, i)))

    @property
    def exterior(self):
        return Geometry(_clone(context, _exterior(context, self.handle)))

    @property
    def coords(self):
        sequence = _seq(context, self.handle)
        count = c_uint()
        if not sequence or not _count(context, sequence, byref(count)):
            raise ValueError("GEOS coordinates unavailable")
        x, y = c_double(), c_double()
        points = []
        for i in range(count.value):
            if not _xy(context, sequence, i, byref(x), byref(y)):
                raise ValueError("GEOS coordinate unavailable")
            points.append((x.value, y.value))
        return points


def coord_text(points):
    return ",".join(f"{x:.9f} {y:.9f}" for x, y in points)


def point(xy):
    return Geometry.from_wkt(f"POINT ({coord_text([xy])})")


def line(points):
    return Geometry.from_wkt(f"LINESTRING ({coord_text(points)})")


def polygon(points, holes=()):
    rings = ",".join(f"({coord_text(ring)})" for ring in (points, *holes))
    return Geometry.from_wkt(f"POLYGON ({rings})")


def rectangle(x, y, w, h):
    return [(x, y), (x+w, y), (x+w, y+h), (x, y+h), (x, y)]


def area_signed(coords):
    return sum(ax*by-ay*bx for (ax, ay), (bx, by) in zip(coords, coords[1:])) / 2


def distance(a, b):
    return hypot(a[0]-b[0], a[1]-b[1])
