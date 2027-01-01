"""
Test the module :mod:`~pyhelpers.store.loaders`.
"""

import io
import logging
import warnings

import geopandas as gpd
import joblib
import pandas as pd
import pytest
import sklearn.linear_model
from shapely.geometry import Point

from pyhelpers._cache import _format_display_path, _get_relative_path, example_dataframe
from pyhelpers.store.loaders import load_csr_matrix, load_csv, load_data, load_geopackage, \
    load_parquet, load_spreadsheets


def test_load_csv(monkeypatch, tmp_path):
    csv_buffer = io.StringIO(
        "City,Coordinates,Coordinates\n,Longitude,Latitude\n"
        "London,-0.1276474,51.5073219\nBirmingham,-1.9026911,52.4796992\n"
        "Manchester,-2.2451148,53.4794892\nLeeds,-1.5437941,53.7974185\n"
    )

    # noinspection unused-parameter
    def _raise_parser_error(*args, **kwargs):
        raise pd.errors.ParserError("Force the manual CSV fallback.")

    with monkeypatch.context() as patch:
        # noinspection unresolved-references
        patch.setattr(pd, 'read_csv', _raise_parser_error)
        csv_data = load_csv(csv_buffer, header=[0, 1], index_col=0, verbose=True)

    assert isinstance(csv_data, pd.DataFrame)
    assert csv_data.index.tolist() == ["London", "Birmingham", "Manchester", "Leeds"]
    assert csv_data.columns.tolist() == [("Coordinates", "Longitude"), ("Coordinates", "Latitude")]
    assert csv_data.loc["London", ("Coordinates", "Longitude")] == "-0.1276474"
    assert csv_data.loc["Leeds", ("Coordinates", "Latitude")] == "53.7974185"

    # Exercise the manual fallback for files on disk and for a file without a header.
    csv_path = tmp_path / "fallback.csv"
    csv_path.write_text("City,Value\nLondon,1\n", encoding="utf-8")
    headerless_csv_path = tmp_path / "headerless.csv"
    headerless_csv_path.write_text("London,1\nBirmingham,2\n", encoding="utf-8")
    with monkeypatch.context() as patch:
        # noinspection unresolved-references
        patch.setattr(pd, 'read_csv', _raise_parser_error)
        csv_data = load_csv(csv_path)
        headerless_csv_data = load_csv(headerless_csv_path, header=None)

    pd.testing.assert_frame_equal(
        csv_data, pd.DataFrame([["London", "1"]], columns=["City", "Value"])
    )
    pd.testing.assert_frame_equal(
        headerless_csv_data,
        pd.DataFrame([["London", "1"], ["Birmingham", "2"]]),
    )

    # Preserve pandas' parsing error when fallback parsing also fails.
    invalid_csv_buffer = io.StringIO(r"City,Coordinates,Coordinates\n,Longitude,Latitude\n")

    with pytest.raises(pd.errors.ParserError, match="header"):
        load_csv(invalid_csv_buffer, header=[0, 1], index_col=0, raise_error=True)


def test_load_spreadsheets(store_data_dir, capfd):
    path_to_xlsx = store_data_dir / "dat.xlsx"

    wb_data = load_spreadsheets(path_to_xlsx, verbose=True, index_col=0)
    out, _ = capfd.readouterr()
    assert f'Loading {_format_display_path(_get_relative_path(path_to_xlsx))} ... \n' \
           '  \'TestSheet1\'. ... Done.\n' \
           '  \'TestSheet2\'. ... Done.\n' \
           '  \'TestSheet11\'. ... Done.\n' \
           '  \'TestSheet21\'. ... Done.\n' \
           '  \'TestSheet12\'. ... Done.\n' \
           '  \'TestSheet22\'. ... Done.\n' in out
    assert isinstance(wb_data, dict)

    wb_data = load_spreadsheets(path_to_xlsx, as_dict=False, index_col=0)
    assert isinstance(wb_data, list)
    assert all(isinstance(x, pd.DataFrame) for x in wb_data)

    # A single invalid keyword argument, then several
    _ = load_spreadsheets(path_to_xlsx, verbose=True, test_arg=True)
    out, _ = capfd.readouterr()
    assert "'test_arg' is an invalid keyword argument" in out

    _ = load_spreadsheets(path_to_xlsx, verbose=True, test_arg1=True, test_arg2=True)
    out, _ = capfd.readouterr()
    assert "are invalid keyword arguments" in out

    with pytest.raises(ValueError, match="invalid keyword argument"):
        load_spreadsheets(path_to_xlsx, test_arg=True, raise_error=True)

    # A per-sheet failure is reported and the sheet's data is None
    wb_data: dict = load_spreadsheets(path_to_xlsx, verbose=True, usecols=['NoSuchColumn'])
    out, _ = capfd.readouterr()
    assert "Failed." in out
    assert all(v is None for v in wb_data.values())


@pytest.mark.parametrize('engine', ['not-an-engine', None, 'pyarrow', 'fastparquet'])
@pytest.mark.parametrize('file_ext', [".parquet", ".geoparquet"])
@pytest.mark.parametrize('data_type', ['df', 'gdf'])
def test_load_parquet(engine, file_ext, data_type, tmp_path, capfd, monkeypatch):
    # Suppress the fastparquet generic timedelta warning
    warnings.filterwarnings(
        action="ignore",
        category=DeprecationWarning,
        message=".*generic.*unit for NumPy timedelta is deprecated"
    )

    # Suppress pandas' deprecation of the 'fastparquet' engine
    warnings.filterwarnings(
        action="ignore",
        category=DeprecationWarning,
        message=".*'fastparquet' engine is deprecated.*"
    )

    # import tempfile, pathlib; tmp_path = pathlib.Path(tempfile.mkdtemp())
    original_data = example_dataframe()
    path_to_parquet = tmp_path / f"test_data{file_ext}"

    if data_type == 'df':
        original_data.to_parquet(path_to_parquet, index=True)

    elif data_type == 'gdf':
        original_data['geometry'] = gpd.points_from_xy(
            original_data['Longitude'], original_data['Latitude'])
        original_data = gpd.GeoDataFrame(original_data, crs="EPSG:4326")
        original_data.to_parquet(path_to_parquet)

    if engine == 'not-an-engine':  # Test invalid engine fallback for all data types
        # Should trigger ValueError -> pq.read_table -> to_pandas()
        with pytest.warns(UserWarning, match="Falling back to PyArrow"):
            retrieved_data = load_parquet(path_to_parquet, engine=engine, verbose=True)
        out, _ = capfd.readouterr()
        assert "Loading" in out and "Done." in out
    else:
        retrieved_data = load_parquet(path_to_parquet, engine=engine, verbose=True)
        out, _ = capfd.readouterr()
        assert "Loading" in out and "Done." in out

    if data_type == 'gdf':
        # If fallback occurred for gdf, retrieved_data is a DataFrame with WKB geometry
        if (isinstance(retrieved_data, pd.DataFrame) and
                not isinstance(retrieved_data, gpd.GeoDataFrame)):
            retrieved_data = gpd.GeoDataFrame(
                retrieved_data,
                geometry=gpd.GeoSeries.from_wkb(retrieved_data['geometry']),
                crs="EPSG:4326"
            )

    # noinspection unresolved-references
    assert retrieved_data.equals(original_data)

    # Edge cases independent of the parameters; run once rather than for every combination
    if (engine, file_ext, data_type) == (None, ".parquet", "df"):
        # 'auto' is accepted and treated like None
        # noinspection unresolved-references
        assert load_parquet(path_to_parquet, engine='auto').equals(original_data)

        # kwargs are passed through to pandas
        retrieved_cols = load_parquet(path_to_parquet, columns=['Longitude'])
        # noinspection unresolved-references
        assert list(retrieved_cols.columns) == ['Longitude']

        # The fallback warns even when verbose=False, and prints nothing
        capfd.readouterr()  # clear captured output
        with pytest.warns(UserWarning, match="Falling back to PyArrow"):
            retrieved_data = load_parquet(path_to_parquet, engine='not-an-engine')
        out, _ = capfd.readouterr()
        assert "Done." not in out
        # noinspection unresolved-references
        assert retrieved_data.equals(original_data)

        # Both loaders fail: None by default, an exception with raise_error=True
        bad_path = tmp_path / "bad.parquet"
        bad_path.write_bytes(b"not a parquet file")
        assert load_parquet(bad_path, verbose=True) is None
        out, _ = capfd.readouterr()
        assert "Failed." in out
        with pytest.raises(Exception):
            load_parquet(bad_path, raise_error=True)

        # 'fastparquet' index repair: simulated, since real fastparquet rarely yields this
        real_read_parquet = pd.read_parquet
        n_rows = len(original_data)

        # (a) All-null index, but the real index is available as a column -> set_index()
        broken_resolvable = original_data.reset_index()  # 'City' becomes a column
        broken_resolvable.index = pd.Index([None] * n_rows, name=original_data.index.name)

        # (b) All-null index that cannot be resolved -> retry with pyarrow, with a warning
        broken_unresolved = original_data.reset_index(drop=True)
        broken_unresolved.index = pd.Index([None] * n_rows, name='unresolvable')

        def _fake_read_parquet(broken):
            def _read(path, **kw):
                if kw.get('engine') == 'fastparquet':
                    return broken.copy()
                return real_read_parquet(path, **kw)  # the pyarrow retry reads the real file
            return _read

        with monkeypatch.context() as m:
            m.setattr("pandas.read_parquet", _fake_read_parquet(broken_resolvable))
            retrieved_data = load_parquet(path_to_parquet, engine='fastparquet')
            # noinspection unresolved-references
            assert retrieved_data.equals(original_data)

        with monkeypatch.context() as m:
            m.setattr("pandas.read_parquet", _fake_read_parquet(broken_unresolved))
            with pytest.warns(UserWarning, match="failed to decode the index"):
                retrieved_data = load_parquet(path_to_parquet, engine='fastparquet')
            # noinspection unresolved-references
            assert retrieved_data.equals(original_data)

        # Conversion to pandas fails: the table is returned with a warning (keep this last,
        # since the monkeypatch changes pyarrow.parquet.read_table for the rest of the test)
        class _FakeTable:
            def to_pandas(self):
                raise ValueError("cannot convert")

        monkeypatch.setattr("pyarrow.parquet.read_table", lambda *a, **k: _FakeTable())
        with pytest.warns(UserWarning, match="Returning a `pyarrow.Table`"):
            retrieved_data = load_parquet(path_to_parquet, engine='not-an-engine')
        assert isinstance(retrieved_data, _FakeTable)


def test_load_geopackage(tmp_path):
    """
    Test loading single and multi-layer GeoPackage files.
    """
    # import tempfile, pathlib; tmp_path = pathlib.Path(tempfile.mkdtemp())
    crs = 4326  # Create mock data
    gdf1 = gpd.GeoDataFrame({'City': ['London'], 'geometry': [Point(-0.1276, 51.5073)]}, crs=crs)
    gdf2 = gpd.GeoDataFrame({'City': ['Paris'], 'geometry': [Point(2.3522, 48.8566)]}, crs=crs)

    gpkg_path = tmp_path / "test_data.gpkg"

    # Test single layer
    gdf1.to_file(gpkg_path, layer='cities', driver='GPKG')

    loaded_df = load_geopackage(gpkg_path)
    assert isinstance(loaded_df, gpd.GeoDataFrame)
    assert loaded_df.iloc[0]['City'] == 'London'
    # noinspection PyUnresolvedReferences
    assert loaded_df.crs.equals(crs)

    # Test Reprojection (target_crs), using EPSG:3857 (Web Mercator)
    test_crs = 3857
    loaded_df_3857 = load_geopackage(gpkg_path, target_crs=test_crs)
    assert isinstance(loaded_df_3857, gpd.GeoDataFrame)
    # noinspection PyUnresolvedReferences
    assert loaded_df_3857.crs.equals(test_crs)

    # Test multi-layer (returns a dict)
    gdf2.to_file(gpkg_path, layer='capitals', driver='GPKG')

    loaded_dict = load_geopackage(gpkg_path)
    assert isinstance(loaded_dict, dict)
    assert 'cities' in loaded_dict
    assert 'capitals' in loaded_dict
    assert loaded_dict['capitals'].iloc[0]['City'] == 'Paris'

    # Test specific layer loading via kwargs
    specific_layer = load_geopackage(gpkg_path, layer='capitals')
    assert isinstance(specific_layer, gpd.GeoDataFrame)
    assert len(specific_layer) == 1
    assert specific_layer.iloc[0]['City'] == 'Paris'

    # Test failure handling
    non_existent_path = tmp_path / "missing.gpkg"
    result = load_geopackage(non_existent_path, raise_error=False, verbose=False)
    assert result is None

    with pytest.raises(Exception):
        load_geopackage(non_existent_path, raise_error=True)


def test_load_csr_matrix(tmp_path, capfd):
    import scipy.sparse

    data_ = [1, 2, 3, 4, 5, 6]
    indices_ = [0, 2, 2, 0, 1, 2]
    indptr_ = [0, 2, 3, 6]

    csr_mat = scipy.sparse.csr_matrix((data_, indices_, indptr_), shape=(3, 3))

    assert list(csr_mat.data) == data_
    assert list(csr_mat.indices) == indices_
    assert list(csr_mat.indptr) == indptr_

    path_to_csr_npz = tmp_path / "dat.npz"
    scipy.sparse.save_npz(path_to_csr_npz, csr_mat)

    csr_mat_ = load_csr_matrix(path_to_csr_npz, verbose=True)
    out, _ = capfd.readouterr()
    assert f"Loading {_format_display_path(_get_relative_path(path_to_csr_npz))}" in out
    assert "Done." in out

    rslt = csr_mat != csr_mat_
    assert isinstance(rslt, scipy.sparse.csr_matrix)
    assert rslt.count_nonzero() == 0  # type: ignore[unresolved-references]
    assert rslt.nnz == 0  # type: ignore[unresolved-references]

    _ = load_csr_matrix("", verbose=True)
    out, _ = capfd.readouterr()
    assert "No such file or directory" in out


@pytest.mark.parametrize(
    'file_ext', [
        ".pickle", ".pickle.gz", ".pickle.xz", ".pickle.bz2",
        ".csv", ".xlsx", ".ods", ".json", ".feather", ".joblib", ".parquet", ".gpkg",
        ".processed.pkl.xz", ".gold.parquet"
    ]
)
@pytest.mark.parametrize('engine', ['ujson', 'orjson', 'rapidjson', None])
def test_load_data(store_data_dir, file_ext, engine, capfd, caplog, tmp_path):
    # Suppress the joblib NumPy array shape assignment warning
    warnings.filterwarnings(
        action="ignore",
        category=DeprecationWarning,
        message=".*Setting the shape on a NumPy array has been deprecated"
    )

    original_data = example_dataframe()

    path_to_file = store_data_dir / f"dat{file_ext}"
    if file_ext == ".joblib":
        path_to_file = tmp_path / path_to_file.name
        joblib.dump(sklearn.linear_model.LinearRegression(), path_to_file)

    args = {'path_to_file': path_to_file, 'verbose': True}
    if file_ext.endswith((".csv", ".xlsx", ".ods", ".feather")):
        args['index_col'] = 0
    elif file_ext.endswith((".json", ".parquet")):
        args['engine'] = engine

    if file_ext.endswith((".parquet", ".geoparquet")) and engine is not None:
        with pytest.warns(UserWarning):
            retrieved_data = load_data(**args)
    else:
        retrieved_data = load_data(**args)

    out, _ = capfd.readouterr()

    assert f"Loading {_format_display_path(_get_relative_path(path_to_file))} ... " in out
    assert "Done." in out

    if file_ext.endswith((".xlsx", ".ods")):
        assert isinstance(retrieved_data, dict)
        assert retrieved_data['TestSheet1'].equals(original_data)
    elif file_ext == ".json":
        assert list(retrieved_data.keys()) == original_data.index.to_list()
    elif file_ext == ".joblib":
        assert isinstance(retrieved_data, sklearn.linear_model.LinearRegression)
    elif file_ext == ".gpkg":
        assert retrieved_data.crs is not None
    else:
        # file_ext.endswith(
        #     (".pickle", ".pickle.gz", ".pickle.xz", ".pickle.bz2", ".processed.pkl.xz",
        #      ".csv", ".feather"))
        assert retrieved_data.astype(float).equals(original_data)

    if file_ext == ".gpkg":
        with pytest.warns(RuntimeWarning, match=r"does not support open option TEST_ARG"):
            _ = load_data(path_to_file=path_to_file, suppress_warnings=False, test_arg=True)
    else:
        _ = load_data(path_to_file=path_to_file, verbose=True, test_arg=True)
        out, _ = capfd.readouterr()
        if file_ext != ".gpkg":
            assert "'test_arg'" in out
            assert "invalid keyword argument" in out or "unexpected keyword argument" in out

    # with pytest.warns(UserWarning):
    with caplog.at_level(logging.WARNING):
        retrieved_data = load_data(path_to_file='none.test', verbose=True)
        assert retrieved_data is None


if __name__ == '__main__':
    pytest.main()
