"""
Tests the :mod:`~pyhelpers.viz.maps` submodule.
"""

import folium
import geopandas as gpd
import pytest

from pyhelpers._cache import example_dataframe
from pyhelpers.viz.maps import create_base_folium_map


@pytest.mark.parametrize('fit_bounds', [True, False])
@pytest.mark.parametrize('tiles', [
    None,
    ['OpenStreetMap', 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png']
])
def test_create_base_folium_map(fit_bounds, tiles):
    data = example_dataframe().reset_index()
    gdf = gpd.GeoDataFrame(
        data,
        geometry=gpd.points_from_xy(data['Longitude'], data['Latitude']),
        crs="EPSG:4326"
    )

    # noinspection PyTypeChecker
    m1, gdf_4326_1 = create_base_folium_map(gdf, fit_bounds=fit_bounds, tiles=tiles)
    assert gdf_4326_1.crs.to_epsg() == 4326
    assert isinstance(m1, folium.Map)

    # noinspection PyTypeChecker
    m2, gdf_4326_2 = create_base_folium_map(
        gdf, fit_bounds=fit_bounds, tiles=tiles, initial_tile_name="Test tile")
    assert gdf_4326_2.crs.to_epsg() == 4326
    assert isinstance(m2, folium.Map)


if __name__ == '__main__':
    pytest.main()
