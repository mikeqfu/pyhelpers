"""
Fixtures for store tests.
"""

import bz2
import gzip
import lzma
import pickle

import geopandas as gpd
import pandas as pd
import pytest

from pyhelpers._cache import example_dataframe


@pytest.fixture(scope='session')
def store_data_dir(tmp_path_factory):
    """
    Create representative store inputs in pytest's temporary directory.
    """

    data_dir = tmp_path_factory.mktemp("store-data")
    data = example_dataframe()

    for extension, opener in [
        (".pickle", open),
        (".pickle.gz", gzip.open),
        (".pickle.xz", lzma.open),
        (".pickle.bz2", bz2.open),
        (".processed.pkl.xz", lzma.open),
    ]:
        with opener(data_dir / f"dat{extension}", "wb") as file:
            pickle.dump(data, file)

    data.to_csv(data_dir / "dat.csv")
    data.to_json(data_dir / "dat.json", orient='index')
    data.reset_index().to_feather(data_dir / "dat.feather")
    data.to_parquet(data_dir / "dat.parquet")
    data.to_parquet(data_dir / "dat.gold.parquet")

    with pd.ExcelWriter(data_dir / "dat.xlsx") as writer:
        for sheet_name in [
            'TestSheet1', 'TestSheet2', 'TestSheet11', 'TestSheet21', 'TestSheet12', 'TestSheet22'
        ]:
            data.to_excel(writer, sheet_name=sheet_name)

    with pd.ExcelWriter(data_dir / "dat.ods", engine='odf') as writer:
        data.to_excel(writer, sheet_name='TestSheet1')

    geopackage_data = gpd.GeoDataFrame(
        data,
        geometry=gpd.points_from_xy(data['Longitude'], data['Latitude']),
        crs="EPSG:4326"
    )
    geopackage_data.to_file(data_dir / "dat.gpkg", driver='GPKG')

    import scipy.sparse

    matrix = scipy.sparse.csr_matrix(
        ([1, 2, 3, 4, 5, 6], [0, 2, 2, 0, 1, 2], [0, 2, 3, 6]), shape=(3, 3)
    )
    scipy.sparse.save_npz(data_dir / "dat.npz", matrix)

    return data_dir
