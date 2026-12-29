"""
Utilities for geometric data transformations.
"""

import functools
import typing

import numpy as np
import pyproj
import shapely

from .._cache import _transform_point_type


# Data type

def transform_point_type(*pts, as_geom=True):
    """
    Transforms iterable data to geometric type or vice versa.

    :param pts: Iterable data representing points (e.g. list of lists/tuples).
    :type pts: list | tuple | shapely.geometry.Point
    :param as_geom: Whether to return points as `shapely.geometry.Point`_; defaults to ``True``.
    :type as_geom: bool
    :return: A sequence of points, including ``None`` if errors occur.
    :rtype: typing.Generator

    .. _`shapely.geometry.Point`: https://shapely.readthedocs.io/en/latest/manual.html#points

    **Examples**::

        >>> from pyhelpers.geom import transform_point_type
        >>> from pyhelpers._cache import example_dataframe
        >>> from shapely.geometry import Point
        >>> example_df = example_dataframe()
        >>> example_df
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418
        >>> pt1 = example_df.loc['London'].values  # array([-0.1276474, 51.5073219])
        >>> pt2 = example_df.loc['Birmingham'].values  # array([-1.9026911, 52.4796992])
        >>> geom_points = transform_point_type(pt1, pt2)
        >>> for x in geom_points:
        ...     print(x)
        POINT (-0.1276474 51.5073219)
        POINT (-1.9026911 52.4796992)
        >>> geom_points = transform_point_type(pt1, pt2, as_geom=False)
        >>> for x in geom_points:
        ...     print(x)
        [-0.1276474 51.5073219]
        [-1.9026911 52.4796992]
        >>> pt1, pt2 = map(lambda p: Point(p), (pt1, pt2))
        >>> geom_points = transform_point_type(pt1, pt2)
        >>> for x in geom_points:
        ...     print(x)
        POINT (-0.1276474 51.5073219)
        POINT (-1.9026911 52.4796992)
        >>> geom_points = transform_point_type(pt1, pt2, as_geom=False)
        >>> for x in geom_points:
        ...     print(x)
        (-0.1276474, 51.5073219)
        (-1.9026911, 52.4796992)
        >>> geom_points_ = transform_point_type(Point([1, 2, 3]), as_geom=False)
        >>> for x in geom_points_:
        ...     print(x)
        (1.0, 2.0, 3.0)
    """

    return _transform_point_type(*pts, as_geom=as_geom)


def get_point_coordinates(pt):
    """
    Extracts (x, y) coordinates from a point-like object.

    Supported types include Shapely Points, lists, tuples, and NumPy arrays.

    :param pt: A point-like object containing at least two coordinates.
    :type pt: shapely.geometry.Point | list | tuple | numpy.ndarray
    :return: A tuple of (x, y) coordinates.
    :rtype: tuple[float, float]
    :raises ValueError: If the input format is unrecognized or has insufficient length.

    **Examples**::

        >>> from pyhelpers.geom import get_point_coordinates
        >>> from shapely.geometry import Point
        >>> get_point_coordinates(Point(1.0, 2.0))
        (1.0, 2.0)
        >>> get_point_coordinates([1.5, 2.5, 0.0])
        (1.5, 2.5)
    """

    # Handle Shapely Points
    if hasattr(pt, 'x') and hasattr(pt, 'y'):
        return float(pt.x), float(pt.y)

    # Handle sequence types (list, tuple, ndarray)
    if hasattr(pt, '__getitem__'):
        try:
            if len(pt) >= 2:
                return float(pt[0]), float(pt[1])
        except (TypeError, IndexError):
            pass

    # Fallback/error
    raise ValueError(
        f"Invalid point format: {type(pt).__name__}. "
        "Expected Shapely Point or sequence of length >= 2."
    )


def get_coordinates_as_array(geom_obj, unique=False, dtype=None):
    # noinspection GrazieInspection,GrazieStyle
    """
    Retrieves an array of coordinates from the input geometry object.

    :param geom_obj: Input geometry object.
    :type geom_obj: numpy.ndarray | typing.Iterable | shapely.Geometry
    :param unique: Whether to remove duplicated points; defaults to ``False``.
    :type unique: bool
    :param dtype: The desired data-type for the array;
        if ``dtype=None`` (default), it takes the default ``dtype`` adopted by NumPy.
    :type dtype: None | type | str
    :return: Array of coordinates extracted from the geometry object.
    :rtype: numpy.ndarray

    **Examples**::

        >>> from pyhelpers.geom import get_coordinates_as_array
        >>> from pyhelpers._cache import example_dataframe
        >>> from shapely.geometry import Polygon, MultiPoint, MultiPolygon, GeometryCollection
        >>> from numpy import array_equal

        >>> example_df = example_dataframe()
        >>> example_df
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418
        >>> geom_obj_1 = example_df.to_numpy()
        >>> geom_coords_1 = get_coordinates_as_array(geom_obj=geom_obj_1)
        >>> geom_coords_1
        array([[-0.1276474, 51.5073219],
               [-1.9026911, 52.4796992],
               [-2.2451148, 53.4794892],
               [-1.5437941, 53.7974185]])
        >>> geom_obj_2 = Polygon(example_df.to_numpy())
        >>> geom_coords_2 = get_coordinates_as_array(geom_obj=geom_obj_2, unique=True)
        >>> array_equal(geom_coords_2, geom_coords_1)
        True
        >>> geom_obj_3 = MultiPoint(example_df.to_numpy())
        >>> geom_coords_3 = get_coordinates_as_array(geom_obj=geom_obj_3)
        >>> array_equal(geom_coords_3, geom_coords_1)
        True
        >>> geom_obj_4 = MultiPolygon([geom_obj_2, geom_obj_2])
        >>> geom_coords_4 = get_coordinates_as_array(geom_obj=geom_obj_4, unique=True)
        >>> array_equal(geom_coords_4, geom_coords_1)
        True
        >>> geom_obj_5 = GeometryCollection([geom_obj_2, geom_obj_3, geom_obj_4])
        >>> geom_coords_5 = get_coordinates_as_array(geom_obj=geom_obj_5, unique=True)
        >>> array_equal(geom_coords_5, geom_coords_1)
        True
    """

    if isinstance(geom_obj, np.ndarray):
        coords = geom_obj

    elif (isinstance(geom_obj, typing.Iterable) and
          not isinstance(geom_obj, (str, shapely.geometry.base.BaseGeometry))):
        coords = np.array(geom_obj)

    elif shapely.is_geometry(geom_obj) and hasattr(geom_obj, 'geom_type'):
        geom_type = geom_obj.geom_type.lower()

        if 'collection' in geom_type:  # Handle GeometryCollection
            # noinspection PyUnresolvedReferences
            coords = np.concatenate([get_coordinates_as_array(x) for x in geom_obj.geoms])
            coords = coords

        elif geom_type.startswith('multi'):  # Handle MultiLineString, MultiPoint, and MultiPolygon
            # noinspection PyUnresolvedReferences
            coords = np.vstack(
                [np.array(x.exterior.coords if geom_type.endswith('polygon') else x.coords)
                 for x in geom_obj.geoms])

        else:
            # noinspection PyUnresolvedReferences
            coords = np.array(
                geom_obj.exterior.coords if geom_type.endswith('polygon') else geom_obj.coords)

    else:
        raise TypeError(f"Unsupported geometry type: {type(geom_obj)}")

    if unique:
        _, idx = np.unique(coords, axis=0, return_index=True)
        coords = coords[np.sort(idx)]

    return coords.astype(dtype)


# Coordinate system

def wgs84_to_osgb36(longitudes, latitudes, as_array=False, **kwargs):
    """
    Converts latitude and longitude
    (`WGS84 <https://en.wikipedia.org/wiki/World_Geodetic_System>`_)
    to British national grid
    (`OSGB36 <https://en.wikipedia.org/wiki/Ordnance_Survey_National_Grid>`_).

    :param longitudes: Longitude of a point on Earth's surface in degrees;
        abbreviated as *long.*, *λ* or *lambda*.
    :type longitudes: int | float | typing.Iterable
    :param latitudes: Latitude of a point on Earth's surface in degrees;
        abbreviated as *lat.*, *φ* or *phi*.
    :type latitudes: int | float | typing.Iterable
    :param as_array: Whether to return an array; defaults to ``False``.
    :type as_array: bool
    :param kwargs: [Optional] Additional parameters for the function
        `pyproj.Transformer.transform`_.
    :return: Geographic Cartesian coordinates *(Easting, Northing)* or *(X, Y)*.
    :rtype: tuple | numpy.ndarry

    .. _`pyproj.Transformer.transform`:
        https://pyproj4.github.io/pyproj/stable/api/transformer.html?
        #pyproj.transformer.Transformer.transform

    .. _geom-wgs84_to_osgb36-example:

    **Examples**::

        >>> from pyhelpers.geom import wgs84_to_osgb36
        >>> from pyhelpers._cache import example_dataframe
        >>> example_df = example_dataframe()
        >>> example_df
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418
        >>> lon, lat = example_df.loc['London'].values
        >>> x, y = wgs84_to_osgb36(longitudes=lon, latitudes=lat)
        >>> print(f"London (Easting, Northing): {(x, y)}")
        London (Easting, Northing): (530039.558844505, 180371.68016544735)
        >>> lonlat_array = example_df.to_numpy()
        >>> lonlat_array
        array([[-0.1276474, 51.5073219],
               [-1.9026911, 52.4796992],
               [-2.2451148, 53.4794892],
               [-1.5437941, 53.7974185]])
        >>> lons, lats = lonlat_array.T  # lonlat_array[:, 0], lonlat_array[:, 1]
        >>> xs, ys = wgs84_to_osgb36(longitudes=lons, latitudes=lats)
        >>> xs
        array([530039.5588445 , 406705.8870136 , 383830.03903573, 430147.44735387])
        >>> ys
        array([180371.68016545, 286868.16664219, 398113.05583091, 433553.32711728])
        >>> xy_array = wgs84_to_osgb36(longitudes=lons, latitudes=lats, as_array=True)
        >>> xy_array
        array([[530039.5588445 , 180371.68016545],
               [406705.8870136 , 286868.16664219],
               [383830.03903573, 398113.05583091],
               [430147.44735387, 433553.32711728]])
    """

    wgs84 = 'EPSG:4326'  # LonLat with WGS84 datum used by GPS units and Google Earth
    osgb36 = 'EPSG:27700'  # UK Ordnance Survey, 1936 datum

    transformer = pyproj.Transformer.from_crs(crs_from=wgs84, crs_to=osgb36)
    xy_data = transformer.transform(xx=latitudes, yy=longitudes, **kwargs)  # easting, northing

    # if all(isinstance(coords, pd.Series) for coords in (latitude, longitude)):
    #     xy_data = tuple(map(pd.Series, xy_data))
    if as_array:
        xy_data = np.array(xy_data).T

    return xy_data


def osgb36_to_wgs84(eastings, northings, as_array=False, **kwargs):
    """
    Converts British national grid (`OSGB36`_) to latitude and longitude (`WGS84`_).

    .. _`OSGB36`: https://en.wikipedia.org/wiki/Ordnance_Survey_National_Grid
    .. _`WGS84`: https://en.wikipedia.org/wiki/World_Geodetic_System

    :param eastings: Easting (X) coordinate, eastward-measured distance.
    :type eastings: int | float | typing.Iterable
    :param northings: Northing (Y) coordinate, northward-measured distance.
    :type northings: int | float | typing.Iterable
    :param as_array: Whether to return an array; defaults to ``False``.
    :type as_array: bool
    :param kwargs: [Optional] Additional parameters for the function
        `pyproj.Transformer.transform`_.
    :return: Geographic coordinates *(Longitude, Latitude)*.
    :rtype: tuple | numpy.ndarray

    .. _`pyproj.Transformer.transform`:
        https://pyproj4.github.io/pyproj/stable/api/transformer.html?
        #pyproj.transformer.Transformer.transform

    .. _osgb36_to_wgs84-example:

    **Examples**::

        >>> from pyhelpers.geom import osgb36_to_wgs84
        >>> from pyhelpers._cache import example_dataframe
        >>> example_df = example_dataframe(osgb36=True)
        >>> example_df
                          Easting       Northing
        City
        London      530039.558844  180371.680166
        Birmingham  406705.887014  286868.166642
        Manchester  383830.039036  398113.055831
        Leeds       430147.447354  433553.327117
        >>> x, y = example_df.loc['London'].values
        >>> lon, lat = osgb36_to_wgs84(eastings=x, northings=y)
        >>> print(f"London (Longitude, Latitude): {(lon, lat)}")
        London (Longitude, Latitude): (-0.12764738749567286, 51.50732189539607)
        >>> xy_array = example_df.to_numpy()
        >>> xs, ys = xy_array.T  # xy_array[:, 0], xy_array[:, 1]
        >>> lons, lats = osgb36_to_wgs84(eastings=xs, northings=ys)
        >>> lons
        array([-0.12764739, -1.90269109, -2.24511479, -1.54379409])
        >>> lats
        array([51.5073219, 52.4796992, 53.4794892, 53.7974185])
        >>> lonlat_array = osgb36_to_wgs84(eastings=xs, northings=ys, as_array=True)
        >>> lonlat_array
        array([[-0.12764739, 51.5073219 ],
               [-1.90269109, 52.4796992 ],
               [-2.24511479, 53.4794892 ],
               [-1.54379409, 53.7974185 ]])
    """

    osgb36 = 'EPSG:27700'  # UK Ordnance Survey, 1936 datum
    wgs84 = 'EPSG:4326'  # LonLat with WGS84 datum used by GPS units and Google Earth

    transformer = pyproj.Transformer.from_crs(crs_from=osgb36, crs_to=wgs84)
    latlon_data = transformer.transform(xx=eastings, yy=northings, **kwargs)

    lonlat_data = [latlon_data[1], latlon_data[0]]
    # if all(isinstance(coords, pd.Series) for coords in (eastings, northings)):
    #     lonlat_data = tuple(map(pd.Series, lonlat_data))
    if as_array:
        lonlat_data = np.array(lonlat_data).T

    return lonlat_data


# Dimension / Projection

def drop_axis(geom, axis='z', as_array=False):
    """
    Drops an axis from a given 3D geometry object.

    :param geom: Geometry object that has *X*, *Y* and *Z* coordinates.
    :type geom: shapely.geometry.base.BaseGeometry
    :param axis: Axis to drop; options include ``'x'``, ``'y'`` and ``'z'`` (case-insensitive).
        Defaults to ``'z'``.
    :type axis: str
    :param as_array: Whether to return an array representation. Defaults to ``False``.
    :type as_array: bool
    :return: A two-dimensional geometry object of the same type without the specified axis,
        or an array representation of it.
    :rtype: shapely.geometry.base.BaseGeometry | numpy.ndarray
    :raises ValueError: If ``axis`` is not ``'x'``, ``'y'`` or ``'z'``.

    .. note::

        - The input geometry is not modified; a new geometry is returned.
        - If ``geom`` has no *Z* coordinates, the missing values are treated as ``NaN``.
        - For a polygon, ``as_array=True`` returns only the exterior ring; interior rings
          are ignored

    **Examples**::

        >>> from pyhelpers.geom import drop_axis
        >>> from shapely.geometry import Point, LineString, Polygon, MultiLineString

        >>> geom_1 = Point([1, 2, 3])
        >>> geom_1.wkt
        'POINT Z (1 2 3)'

        >>> geom_1_ = drop_axis(geom_1, 'x')
        >>> geom_1_.wkt
        'POINT (2 3)'

        >>> geom_1_ = drop_axis(geom_1, 'x', as_array=True)
        >>> geom_1_
        array([2., 3.])

        >>> geom_2 = LineString([[1, 2, 3], [2, 3, 4], [3, 4, 5]])
        >>> geom_2.wkt
        'LINESTRING Z (1 2 3, 2 3 4, 3 4 5)'

        >>> geom_2_ = drop_axis(geom_2, 'y')
        >>> geom_2_.wkt
        'LINESTRING (1 3, 2 4, 3 5)'

        >>> geom_2_ = drop_axis(geom_2, 'y', as_array=True)
        >>> geom_2_
        array([[1., 3.],
               [2., 4.],
               [3., 5.]])

        >>> geom_3 = Polygon([[6, 3, 5], [6, 3, 0], [6, 1, 0], [6, 1, 5], [6, 3, 5]])
        >>> geom_3.wkt
        'POLYGON Z ((6 3 5, 6 3 0, 6 1 0, 6 1 5, 6 3 5))'

        >>> geom_3_ = drop_axis(geom_3, 'z')
        >>> geom_3_.wkt
        'POLYGON ((6 3, 6 3, 6 1, 6 1, 6 3))'

        >>> geom_3_ = drop_axis(geom_3, 'z', as_array=True)
        >>> geom_3_
        array([[6., 3.],
               [6., 3.],
               [6., 1.],
               [6., 1.],
               [6., 3.]])

        >>> ls1 = LineString([[1, 2, 3], [2, 3, 4], [3, 4, 5]])
        >>> ls2 = LineString([[2, 3, 4], [1, 2, 3], [3, 4, 5]])
        >>> geom_4 = MultiLineString([ls1, ls2])
        >>> geom_4.wkt
        'MULTILINESTRING Z ((1 2 3, 2 3 4, 3 4 5), (2 3 4, 1 2 3, 3 4 5))'

        >>> geom_4_ = drop_axis(geom_4, 'z')
        >>> geom_4_.wkt
        'MULTILINESTRING ((1 2, 2 3, 3 4), (2 3, 1 2, 3 4))'

        >>> geom_4_ = drop_axis(geom_4, 'z', as_array=True)
        >>> geom_4_
        array([[[1., 2.],
                [2., 3.],
                [3., 4.]],
               [[2., 3.],
                [1., 2.],
                [3., 4.]]])
    """

    axis_ = axis.lower()
    kept_columns = {'x': [1, 2], 'y': [0, 2], 'z': [0, 1]}  # columns of (X, Y, Z) to keep

    if axis_ not in kept_columns:
        raise ValueError("`axis` must be 'x', 'y' or 'z'")

    coords = shapely.get_coordinates(geom, include_z=True)  # shape (N, 3); NaN if no Z

    # Writing back an (N, 2) array makes shapely return a 2D geometry of the same type
    geom_obj = shapely.set_coordinates(geom, coords[:, kept_columns[axis_]])

    if as_array:
        # Points are a special case in Shapely (coords[0] is the point)
        if geom_obj.geom_type == 'Point':
            return np.array(geom_obj.coords[0])

        if geom_obj.geom_type == 'Polygon':
            # Returns the exterior ring. Note: interiors are ignored for array output.
            return np.array(geom_obj.exterior.coords)

        # For Multi-geometries, iterate through parts
        if hasattr(geom_obj, 'geoms'):
            # Use a list as sub-geometries may have different lengths
            parts = []
            for g in geom_obj.geoms:
                if g.geom_type == 'Polygon':
                    parts.append(np.array(g.exterior.coords))
                else:
                    parts.append(np.array(g.coords))

            # Return as a single array if possible, otherwise a list of arrays
            try:
                return np.array(parts)
            except ValueError:
                return parts

        # For LineString and others
        geom_coords = geom_obj.coords if hasattr(geom_obj, 'coords') else geom_obj.exterior.coords
        return np.array(geom_coords)

    return geom_obj


def project_point_to_line(point, line, drop_dimension=None):
    """
    Finds the projected point from a given point to a line.

    :param point: Point geometry object representing the starting point.
    :type point: shapely.geometry.Point
    :param line: Line geometry object to which the point is projected; only its first and
        last vertices are used, i.e. the point is projected onto the straight line through
        them, and intermediate vertices are ignored.
    :type line: shapely.geometry.LineString
    :param drop_dimension: Dimension to drop from both geometries before projecting;
        options include ``'x'``, ``'y'`` and ``'z'`` (case-insensitive). Defaults to ``None``.
    :type drop_dimension: str | None
    :return: Tuple containing the original point (with all or partial dimensions,
        based on ``drop_dimension``) and the projected point.
    :rtype: tuple
    :raises ValueError: If ``drop_dimension`` is not ``'x'``, ``'y'``, ``'z'`` or ``None``.

    **Examples**::

        >>> from pyhelpers.geom import project_point_to_line
        >>> from shapely.geometry import Point, LineString, MultiPoint

        >>> pt = Point([399297, 655095, 43])
        >>> ls = LineString([[399299, 655091, 42], [399295, 655099, 42]])

        >>> _, pt_proj = project_point_to_line(point=pt, line=ls)
        >>> pt_proj.wkt
        'POINT Z (399297 655095 42)'

    This example is illustrated below (see :numref:`geom-project_point_to_line-demo`)::

        >>> import matplotlib.pyplot as plt
        >>> from pyhelpers.settings import mpl_preferences

        >>> mpl_preferences(font_size=12)

        >>> fig = plt.figure()
        >>> ax = fig.add_subplot(projection='3d')

        >>> ls_zs = list(map(lambda c: c[2], ls.coords))

        >>> ax.plot(ls.coords.xy[0], ls.coords.xy[1], ls_zs, label='Line')
        >>> ax.scatter(pt.x, pt.y, pt.z, label='Point')
        >>> ax.scatter(pt_proj.x, pt_proj.y, pt_proj.z, label='Projected point')

        >>> for i in MultiPoint([*ls.coords, pt, pt_proj]).geoms:
        ...     pos = tuple(map(int, i.coords[0]))
        ...     ax.text3D(pos[0], pos[1], pos[2], str(pos))
        >>> ax.legend(loc=3)

        >>> fig.tight_layout()

        >>> ax.set_xticklabels([])
        >>> ax.set_yticklabels([])
        >>> ax.set_zticklabels([])
        >>> fig.show()

        >>> # from pyhelpers.store import save_figure
        >>> # path_to_fig_ = "docs/source/_images/geom-project_point_to_line-demo"
        >>> # save_figure(fig, f"{path_to_fig_}.svg", verbose=True)
        >>> # save_figure(fig, f"{path_to_fig_}.pdf", verbose=True)

    .. figure:: ../_images/geom-project_point_to_line-demo.*
        :name: geom-project_point_to_line-demo
        :align: center
        :width: 85%

        An example of projecting a point onto a line.
    """

    if drop_dimension is not None:
        assert drop_dimension.lower() in {'x', 'y', 'z'}, \
            "`drop_dimension` must be one of {'x', 'y', 'z'}."
        point_, line_ = map(
            functools.partial(drop_axis, axis=drop_dimension),
            [point, line]
        )
    else:
        point_, line_ = point, line

    # Check for zero length on line_ (after optional axis dropping)
    if line_.length == 0 or np.array_equal(line_.coords[0], line_.coords[-1]):
        return point_, shapely.geometry.Point(line_.coords[0])

    u = np.array(line_.coords[0])
    v = np.array(line_.coords[-1])

    # Zero-length line, or one whose ends coincide: the projection is that single point.
    # Exact comparison on purpose: `np.allclose` would treat short lines as degenerate
    # when coordinates are large (e.g. British National Grid).
    if np.array_equal(u, v):
        return point_, shapely.geometry.Point(u)

    x = np.array(point_.coords[0])
    n = v - u
    n /= np.linalg.norm(n)

    proj_pt = shapely.geometry.Point(u + n * np.dot(x - u, n))

    return point_, proj_pt
