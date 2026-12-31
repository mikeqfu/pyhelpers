"""
Utilities for loading data of various formats.
"""

import bz2
import csv
import functools
import gzip
import inspect
import io
import logging
import lzma
import pathlib
import pickle  # nosec
import warnings

import numpy as np
import pandas as pd
import pyproj

from .utils import _check_loading_path, _is_parquet_geospatial, _resolve_json_engine, _set_index, \
    suppress_gpkg_warnings
from .._cache import _lazy_check_dependencies, _print_failure_message


def load_pickle(path_to_file, verbose=False, prt_kwargs=None, raise_error=False, **kwargs):
    # noinspection unresolved-references
    """
    Load data from a `Pickle`_ file.

    The function is intended for use with trusted data sources only.

    :param path_to_file: Path where the pickle file is saved.
    :type path_to_file: str | os.PathLike
    :param verbose: Whether to print relevant information to the console; defaults to ``False``.
    :type verbose: bool | int
    :param prt_kwargs: [Optional] Additional parameters for
        :func:`pyhelpers.store._check_loading_path`; defaults to ``None``.
    :type prt_kwargs: dict | None
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :type raise_error: bool
    :param kwargs: [Optional] Additional parameters for the function `pickle.load()`_.
    :return: Data retrieved from the specified path ``path_to_file``.
    :rtype: typing.Any

    .. _`Pickle`: https://docs.python.org/3/library/pickle.html
    .. _`pickle.load()`: https://docs.python.org/3/library/pickle.html#pickle.load

    .. note::

        - Ensure that ``path_to_file`` comes from a trusted source to avoid deserialization
          vulnerabilities.
        - Example data can be referred to the function :func:`~pyhelpers.store.save_pickle`.

    **Examples**::

        >>> from pyhelpers.store import load_pickle, save_pickle
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> pickle_pathname = cd(example_output_dir, "dat.pickle")
        >>> pickle_dat = example_dataframe()
        >>> save_pickle(pickle_dat, pickle_pathname, verbose=True)
        Saving "dat.pickle" to "pyhelpers_tutorial/data/" ... Done.

        >>> pickle_dat = load_pickle(pickle_pathname, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.pickle" ... Done.

        >>> pickle_dat  # doctest: +NORMALIZE_WHITESPACE
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    _check_loading_path(path=path_to_file, verbose=verbose, **(prt_kwargs or {}))

    try:
        # Determine the opener based on extension
        path_str = str(path_to_file).lower()

        if path_str.endswith((".pkl.gz", ".pkl.gzip", ".pickle.gz", ".pickle.gzip")):
            opener = gzip.open
        elif path_str.endswith((".pkl.xz", ".pkl.lzma", ".pickle.xz", ".pickle.lzma")):
            opener = lzma.open
        elif path_str.endswith((".pkl.bz2", ".pickle.bz2")):
            opener = bz2.open
        else:
            opener = open

        # Try standard pickle first. Fall back to pandas.read_pickle.
        try:
            with opener(path_to_file, mode='rb') as f:
                data = pickle.load(f, **kwargs)  # nosec
        except (ModuleNotFoundError, AttributeError, ImportError, pickle.UnpicklingError):
            # Fallback to Pandas for complex objects or dependency issues
            data = pd.read_pickle(path_to_file, **kwargs)  # nosec

        if verbose:
            print("Done.")

        return data

    except Exception as e:
        _print_failure_message(e=e, prefix="Failed.", verbose=verbose, raise_error=raise_error)


def load_csv(path_to_file, delimiter=',', header=0, index_col=None, verbose=False, prt_kwargs=None,
             raise_error=False, encoding='utf-8', **kwargs):
    # noinspection unresolved-references
    """
    Load data from a `CSV`_ file.

    A single header row (or none) read from an actual file on disk is parsed manually via
    `csv.reader()`_ for efficiency; a multi-row ``header`` or an in-memory file-like object
    (e.g. ``io.StringIO``) is instead passed directly to `pandas.read_csv()`_, which supports
    both natively. Which backend is used determines which of ``kwargs`` are accepted, since
    `csv.reader()`_ and `pandas.read_csv()`_ recognize different keyword arguments.

    :param path_to_file: Pathname of the `CSV`_ file, or an in-memory file-like object
        (e.g. ``io.StringIO``).
    :type path_to_file: str | os.PathLike | io.StringIO
    :param delimiter: Delimiter used between values in the data file; defaults to ``','``.
    :type delimiter: str
    :param header: Index number of the row(s) used as column names; a single integer (or
        ``None``, for no header) is handled via `csv.reader()`_, while a list of integers is
        handled via `pandas.read_csv()`_'s native multi-row header support. Defaults to ``0``.
    :type header: int | typing.List[int] | None
    :param index_col: Index number of the column(s) to use as the row labels of the dataframe;
        defaults to ``None``.
    :type index_col: str | int | list | None
    :param verbose: Whether to print relevant information to the console; defaults to ``False``.
    :type verbose: bool | int
    :param prt_kwargs: [Optional] Additional parameters for the function
        :func:`~pyhelpers.store._check_loading_path`; defaults to ``None``.
    :type prt_kwargs: dict | None
    :param raise_error: Whether to raise an exception if the data fails to load;
        if ``raise_error=False`` (default), the error is suppressed instead.
    :type raise_error: bool
    :param encoding: Character encoding used to read ``path_to_file``; defaults to ``'utf-8'``.
    :type encoding: str
    :param kwargs: [Optional] Additional parameters for `csv.reader()`_ or `pandas.read_csv()`_,
        depending on which backend is used (see above).
    :return: Data retrieved from the specified path ``path_to_file``.
    :rtype: pandas.DataFrame | None

    .. _`CSV`: https://en.wikipedia.org/wiki/Comma-separated_values
    .. _`csv.reader()`: https://docs.python.org/3/library/csv.html#csv.reader
    .. _`pandas.read_csv()`: https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html

    .. note::

        Example data can be referred to in :func:`~pyhelpers.store.save_spreadsheet`.

    **Examples**::

        >>> from pyhelpers.store import load_csv, save_spreadsheet
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> csv_pathname = cd(example_output_dir, "dat.csv")
        >>> csv_dat = example_dataframe()
        >>> save_spreadsheet(csv_dat, csv_pathname, index=True, verbose=True)
        Saving "dat.csv" to "pyhelpers_tutorial/data/" ... Done.

        >>> csv_dat = load_csv(csv_pathname, index_col=0, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.csv" ... Done.
        >>> csv_dat  # doctest: +NORMALIZE_WHITESPACE
                     Longitude    Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> from io import StringIO
        >>> multi_header_csv = StringIO(chr(10).join([
        ...     "City,Coordinates,Coordinates",
        ...     ",Longitude,Latitude",
        ...     "London,-0.1276474,51.5073219",
        ...     "Birmingham,-1.9026911,52.4796992",
        ...     "Manchester,-2.2451148,53.4794892",
        ...     "Leeds,-1.5437941,53.7974185",
        ... ]))
        >>> csv_dat = load_csv(multi_header_csv, header=[0, 1], index_col=0, verbose=True)
        Loading from in-memory buffer ... Done.
        >>> csv_dat.shape
        (4, 2)

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    if isinstance(path_to_file, io.StringIO):
        if verbose:
            print("Loading from in-memory buffer", end=" ... ")
    else:
        _check_loading_path(path_to_file, verbose=verbose, **(prt_kwargs or {}))

    try:
        data = pd.read_csv(
            path_to_file,
            delimiter=delimiter,
            header=header,
            index_col=index_col,
            encoding=encoding,
            **kwargs
        )

        if verbose:
            print("Done.")

        return data

    except Exception as read_error:  # noqa
        try:  # Fallback attempt: Manual Python iteration
            # Handle StringIO correctly if pandas failed
            csv_rows = []
            if isinstance(path_to_file, io.StringIO):
                path_to_file.seek(0)  # Reset the buffer cursor before rereading
                csv_data_ = csv.reader(path_to_file, delimiter=delimiter, **kwargs)
                csv_rows = list(csv_data_)
            else:
                with open(path_to_file, mode='r', encoding=encoding) as csv_file:
                    csv_data_ = csv.reader(csv_file, delimiter=delimiter, **kwargs)
                    csv_rows = list(csv_data_)

            if isinstance(header, list):
                header_rows = [csv_rows[row] for row in header]
                col_names = pd.MultiIndex.from_arrays(header_rows)
                dat = csv_rows[max(header) + 1:]
                data = pd.DataFrame(data=dat, columns=col_names)
            elif header is not None:
                col_names = csv_rows[header]
                dat = csv_rows[header + 1:]
                data = pd.DataFrame(data=dat, columns=list(col_names))
            else:
                data = pd.DataFrame(csv_rows, columns=header)

            data = _set_index(data, index_col=index_col)

            if verbose:
                print("Done.")

            return data

        except Exception as fallback_error:
            error = read_error if isinstance(header, list) else fallback_error
            _print_failure_message(error, "Failed.", verbose=verbose, raise_error=raise_error)
            return None


def load_spreadsheets(path_to_file, as_dict=True, verbose=False, prt_kwargs=None, raise_error=False,
                      **kwargs):
    # noinspection PyUnresolvedReferences,shadowing-names
    """
    Load one or multiple sheets from a `Microsoft Excel`_ or an `OpenDocument`_ format file.

    :param path_to_file: Path where the spreadsheet file is saved.
    :type path_to_file: str | os.PathLike
    :param as_dict: Whether to return the retrieved data as a dictionary; defaults to ``True``.
    :type as_dict: bool
    :param verbose: Whether to print relevant information to the console; defaults to ``False``.
    :type verbose: bool | int
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :type raise_error: bool
    :param prt_kwargs: [Optional] Additional parameters for the function
        :func:`pyhelpers.store._check_loading_path`; defaults to ``None``.
    :type prt_kwargs: dict | None
    :param kwargs: [Optional] Additional parameters for `pandas.read_excel()`_
        (except ``io``, ``sheet_name``, ``engine``, ``storage_options`` and ``engine_kwargs``).
    :return: Data of all worksheets in the file from the specified pathname ``path_to_file``.
    :rtype: list | dict | None

    .. _`Microsoft Excel`:
        https://en.wikipedia.org/wiki/Microsoft_Excel
    .. _`OpenDocument`:
        https://en.wikipedia.org/wiki/OpenDocument
    .. _`pandas.read_excel()`:
        https://pandas.pydata.org/docs/reference/api/pandas.read_excel.html

    .. note::

         - Example data can be referred to in the functions
           :func:`~pyhelpers.store.save_multiple_spreadsheets` and
           :func:`~pyhelpers.store.save_spreadsheet`.

    **Examples**::

        >>> from pyhelpers.store import load_spreadsheets, save_spreadsheets
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> spreadsheet_dat = example_dataframe()
        >>> path_to_xlsx = cd(example_output_dir, "dat.ods")
        >>> save_spreadsheets(
        ...     [spreadsheet_dat] * 2, path_to_xlsx, sheet_names=['TestSheet1', 'TestSheet2'],
        ...     verbose=True
        ... )
        Saving "dat.ods" to "pyhelpers_tutorial/data/" ...
          'TestSheet1' ... Done.
          'TestSheet2' ... Done.

        >>> wb_data = load_spreadsheets(path_to_xlsx, verbose=True, index_col=0)
        Loading "pyhelpers_tutorial/data/dat.ods" ...
          'TestSheet1'. ... Done.
          'TestSheet2'. ... Done.

        >>> list(wb_data.keys())  # doctest: +NORMALIZE_WHITESPACE
        ['TestSheet1', 'TestSheet2']

        >>> wb_data['TestSheet1']  # doctest: +NORMALIZE_WHITESPACE
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> path_to_xlsx = cd(example_output_dir, "dat.xlsx")
        >>> sheet_names = [
        ...     'TestSheet1',
        ...     'TestSheet2',
        ...     'TestSheet11',
        ...     'TestSheet21',
        ...     'TestSheet12',
        ...     'TestSheet22',
        ... ]
        >>> save_spreadsheets(
        ...     [spreadsheet_dat] * len(sheet_names),
        ...     path_to_file=path_to_xlsx,
        ...     sheet_names=sheet_names,
        ...     verbose=True
        ... )
        Saving "dat.xlsx" to "pyhelpers_tutorial/data/" ...
          'TestSheet1' ... Done.
          'TestSheet2' ... Done.
          'TestSheet11' ... Done.
          'TestSheet21' ... Done.
          'TestSheet12' ... Done.
          'TestSheet22' ... Done.

        >>> wb_data = load_spreadsheets(path_to_xlsx, verbose=True, index_col=0)
        Loading "pyhelpers_tutorial/data/dat.xlsx" ...
          'TestSheet1'. ... Done.
          'TestSheet2'. ... Done.
          'TestSheet11'. ... Done.
          'TestSheet21'. ... Done.
          'TestSheet12'. ... Done.
          'TestSheet22'. ... Done.

        >>> list(wb_data)  # doctest: +NORMALIZE_WHITESPACE
        ['TestSheet1',
         'TestSheet2',
         'TestSheet11',
         'TestSheet21',
         'TestSheet12',
         'TestSheet22']

        >>> wb_data = load_spreadsheets(path_to_xlsx, as_dict=False, index_col=0, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.xlsx" ...
          'TestSheet1'. ... Done.
          'TestSheet2'. ... Done.
          'TestSheet11'. ... Done.
          'TestSheet21'. ... Done.
          'TestSheet12'. ... Done.
          'TestSheet22'. ... Done.

        >>> type(wb_data)
        list
        >>> len(wb_data)
        6
        >>> wb_data[0]  # doctest: +NORMALIZE_WHITESPACE
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    # Parameters of `pandas.read_excel()` that this function sets itself, or that only apply
    # when opening a file (the file is opened once below with `pandas.ExcelFile`)
    valid_params = set(inspect.signature(pd.read_excel).parameters) - {
        'io', 'sheet_name', 'engine', 'storage_options', 'engine_kwargs'
    }

    invalid_kwargs = [k for k in kwargs if k not in valid_params]
    if len(invalid_kwargs) > 0:
        if len(invalid_kwargs) == 1:
            be, arg_, invalid_kwargs = "is an", "argument", f"'{invalid_kwargs[0]}'"
        else:
            be, arg_ = "are", "arguments"
        msg = f"{invalid_kwargs} {be} invalid keyword {arg_} for this function."
        if raise_error:
            raise ValueError(msg)
        if verbose:
            print(msg)

    _check_loading_path(path=path_to_file, verbose=verbose, end=" ... \n", **(prt_kwargs or {}))

    with pd.ExcelFile(path_to_file) as excel_file_reader:
        sheet_names = excel_file_reader.sheet_names
        data = []

        for sheet_name in sheet_names:
            if verbose:
                print(f"  '{sheet_name}'.", end=" ... ")

            try:
                sheet_dat = pd.read_excel(excel_file_reader, sheet_name=sheet_name, **kwargs)
                if verbose:
                    print("Done.")
            except Exception as e:
                sheet_dat = None
                _print_failure_message(e, "Failed.", verbose=verbose, raise_error=raise_error)

            data.append(sheet_dat)

    if as_dict:
        data = dict(zip(sheet_names, data))

    return data


@_resolve_json_engine
def load_json(path_to_file, engine=None, verbose=False, prt_kwargs=None, raise_error=False,
              **kwargs):
    # noinspection unresolved-references,GrazieInspection
    """
    Load data from a `JSON`_ file.

    :param path_to_file: Path where the JSON file is saved.
    :type path_to_file: str | os.PathLike
    :param engine: An open-source Python package for JSON serialization;
        valid options include ``None`` (default, for the built-in `json module`_),
        ``'ujson'`` (for `UltraJSON`_), ``'orjson'`` (for `orjson`_) and
        ``'rapidjson'`` (for `python-rapidjson`_); defaults to ``None``.
    :type engine: str | None
    :param verbose: Whether to print relevant information to the console; defaults to ``False``.
    :type verbose: bool | int
    :param prt_kwargs: [Optional] Additional parameters for the function
        :func:`pyhelpers.store._check_loading_path`; defaults to ``None``.
    :type prt_kwargs: dict | None
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :type raise_error: bool
    :param kwargs: [Optional] Additional parameters for `json.load()`_ (if ``engine=None``),
        `orjson.loads()`_ (if ``engine='orjson'``), `ujson.load()`_ (if ``engine='ujson'``) or
        `rapidjson.load()`_ (if ``engine='rapidjson'``).
    :return: Data retrieved from the specified path ``path_to_file``.
    :rtype: dict

    .. _`JSON`: https://www.json.org/json-en.html
    .. _`json module`: https://docs.python.org/3/library/json.html
    .. _`UltraJSON`: https://pypi.org/project/ujson/
    .. _`orjson`: https://pypi.org/project/orjson/
    .. _`python-rapidjson`: https://pypi.org/project/python-rapidjson
    .. _`orjson.loads()`: https://github.com/ijl/orjson#deserialize
    .. _`ujson.load()`: https://github.com/ultrajson/ultrajson/blob/main/python/JSONtoObj.c
    .. _`rapidjson.load()`: https://docs.python.org/3/library/functions.html#open
    .. _`json.load()`: https://docs.python.org/3/library/json.html#json.load

    .. note::

        - Example data can be referred to in the function :func:`~pyhelpers.store.save_json`.

    **Examples**::

        >>> from pyhelpers.store import load_json, save_json
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe
        >>> import json

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> json_path = cd(example_output_dir, "dat.json")
        >>> json_dat = json.loads(example_dataframe().to_json(orient='index'))
        >>> save_json(json_dat, json_path, indent=4, verbose=True)
        Saving "dat.json" to "pyhelpers_tutorial/data/" ... Done.
        >>> json_dat = load_json(json_path, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.json" ... Done.

        >>> json_dat  # doctest: +NORMALIZE_WHITESPACE
        {'London': {'Longitude': -0.1276474, 'Latitude': 51.5073219},
         'Birmingham': {'Longitude': -1.9026911, 'Latitude': 52.4796992},
         'Manchester': {'Longitude': -2.2451148, 'Latitude': 53.4794892},
         'Leeds': {'Longitude': -1.5437941, 'Latitude': 53.7974185}}

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    json_mod = kwargs.pop('json_mod')

    _check_loading_path(path=path_to_file, verbose=verbose, **(prt_kwargs or {}))

    try:
        if engine == 'orjson':
            with open(path_to_file, mode='rb') as json_in:
                data = json_mod.loads(json_in.read(), **kwargs)

        else:
            with open(path_to_file, mode='r') as json_in:
                data = json_mod.load(json_in, **kwargs)

        if verbose:
            print("Done.")

        return data

    except Exception as e:
        _print_failure_message(e=e, prefix="Failed.", verbose=verbose, raise_error=raise_error)


@_lazy_check_dependencies('joblib')
def load_joblib(path_to_file, verbose=False, prt_kwargs=None, raise_error=False, **kwargs):
    # noinspection unresolved-references
    """
    Load data from a `Joblib`_ file.

    :param path_to_file: Path where the `Joblib`_ file is saved.
    :type path_to_file: str | os.PathLike
    :param verbose: Whether to print relevant information in the console; defaults to ``False``.
    :type verbose: bool | int
    :param prt_kwargs: [Optional] additional parameters for the function
        :func:`pyhelpers.store._check_loading_path`; defaults to ``None``.
    :type prt_kwargs: dict | None
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :type raise_error: bool
    :param kwargs: [Optional] additional parameters for the function `joblib.load()`_.
    :return: Data retrieved from the specified path ``path_to_file``.
    :rtype: typing.Any

    .. _`Joblib`: https://pypi.org/project/joblib/
    .. _`joblib.load()`: https://joblib.readthedocs.io/en/latest/generated/joblib.load.html

    .. note::

        - Example data can be referred to in the function :func:`~pyhelpers.store.save_joblib`.

    **Examples**::

        >>> from pyhelpers.store import load_joblib, save_joblib
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> joblib_pathname = cd(example_output_dir, "dat.joblib")
        >>> joblib_dat = example_dataframe().to_numpy()
        >>> save_joblib(joblib_dat, joblib_pathname, verbose=True)
        Saving "dat.joblib" to "pyhelpers_tutorial/data/" ... Done.
        >>> joblib_dat = load_joblib(joblib_pathname, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.joblib" ... Done.

        >>> joblib_dat  # doctest: +NORMALIZE_WHITESPACE
        array([[-0.1276474, 51.5073219],
               [-1.9026911, 52.4796992],
               [-2.2451148, 53.4794892],
               [-1.5437941, 53.7974185]])

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    _check_loading_path(path=path_to_file, verbose=verbose, **(prt_kwargs or {}))

    try:
        data = joblib.load(filename=path_to_file, **kwargs)  # noqa

        if verbose:
            print("Done.")

        return data

    except Exception as e:
        _print_failure_message(e=e, prefix="Failed.", verbose=verbose, raise_error=raise_error)


def load_feather(path_to_file, index_col=None, verbose=False, prt_kwargs=None, raise_error=False,
                 **kwargs):
    # noinspection unresolved-references
    """
    Load a dataframe from a `Feather`_ file.

    :param path_to_file: Path where the feather file is saved.
    :type path_to_file: str | os.PathLike
    :param index_col: Index number or name of the column(s) to use as the row labels of the dataframe;
        defaults to ``None``.
    :type index_col: str | int | list | None
    :param verbose: Whether to print relevant information in the console; defaults to ``False``.
    :type verbose: bool | int
    :param prt_kwargs: [Optional] Additional parameters for the function
        :func:`pyhelpers.store._check_loading_path`; defaults to ``None``.
    :type prt_kwargs: dict | None
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :type raise_error: bool
    :param kwargs: [Optional] Additional parameters for the function `pandas.read_feather()`_:

        - ``columns``: Sequence of column names to read. If ``None``, all columns are read.
        - ``use_threads``: Whether to parallelize reading using multiple threads;
          defaults to ``True``.

    :return: Data retrieved from the specified path ``path_to_file``.
    :rtype: pandas.DataFrame

    .. _`Feather`:
        https://arrow.apache.org/docs/python/feather.html
    .. _`pandas.read_feather()`:
        https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.read_feather.html

    .. note::

        - Example data can be referred to in the function :func:`~pyhelpers.store.save_feather`.

    **Examples**::

        >>> from pyhelpers.store import load_feather, save_feather
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> feather_path = cd(example_output_dir, "dat.feather")
        >>> feather_dat = example_dataframe()
        >>> save_feather(feather_dat, feather_path, verbose=True)
        Saving "dat.feather" to "pyhelpers_tutorial/data/" ... Done.
        >>> feather_dat = load_feather(feather_path, index_col=0, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.feather" ... Done.

        >>> feather_dat  # doctest: +NORMALIZE_WHITESPACE
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    _check_loading_path(path=path_to_file, verbose=verbose, **(prt_kwargs or {}))

    try:
        data = pd.read_feather(path_to_file, **kwargs)

        data = _set_index(data, index_col=index_col)

        if verbose:
            print("Done.")

        return data

    except Exception as e:
        _print_failure_message(e=e, prefix="Failed.", verbose=verbose, raise_error=raise_error)


def _load_parquet(path_to_file, is_geospatial, engine, gpd_module, **kwargs):
    """
    Attempts to load data using the preferred high-level library (Pandas/GeoPandas).
    Handles specific edge cases for the 'fastparquet' engine.
    """

    valid_engines = {None, 'auto', 'pyarrow', 'fastparquet'}
    if engine not in valid_engines:
        raise ValueError(
            f"Invalid engine {engine!r}; expected None, 'pyarrow' or 'fastparquet' "
            f"('auto' is accepted for backward compatibility, and 'fastparquet' is "
            f"deprecated in Pandas)."
        )

    warn_message = ""

    # pandas deprecates passing `engine='auto'` explicitly; omit it if None or 'auto'
    engine_kwargs = {} if engine in {None, 'auto'} else {'engine': engine}

    if is_geospatial:
        return gpd_module.read_parquet(path_to_file, **kwargs), warn_message

    data = pd.read_parquet(path_to_file, **engine_kwargs, **kwargs)

    # Fix for potential 'fastparquet' issue where index is loaded as a column with nulls;
    # the length check avoids misfiring on empty data, where `.all()` is vacuously True
    if engine == 'fastparquet' and len(data) > 0 and data.index.get_level_values(0).isnull().all():
        index_name = data.index.name

        if index_name in data.columns:
            data = data.set_index(index_name)
        else:
            # If the index cannot be resolved
            warn_message = (
                f"`engine='fastparquet'` failed to decode the index '{index_name}'; "
                f"retried and resolved using `pyarrow`."
            )
            kwargs_copy = kwargs.copy()
            kwargs_copy['engine'] = 'pyarrow'
            data = pd.read_parquet(path_to_file, **kwargs_copy)

    return data, warn_message


@_lazy_check_dependencies(gpd='geopandas')
def _load_parquet_fallback(path_to_file, pq_module, is_geospatial, kwargs):
    """
    Last-resort loader using PyArrow directly.
    Returns a DataFrame if possible, otherwise a PyArrow Table.
    """

    # Remove 'engine' from kwargs as read_table doesn't accept it
    fallback_kwargs = kwargs.copy()
    fallback_kwargs.pop('engine', None)

    table = pq_module.read_table(path_to_file, **fallback_kwargs)
    try:
        df = table.to_pandas()
        if (is_geospatial and 'geometry' in df.columns and
                not isinstance(df, gpd.GeoDataFrame)):  # noqa
            # noinspection unresolved-references
            return gpd.GeoDataFrame(df, geometry=gpd.GeoSeries.from_wkb(df['geometry']))  # noqa
        return df
    except Exception:  # noqa
        return table


@_lazy_check_dependencies(pa='pyarrow', pq='pyarrow.parquet', gpd='geopandas')
def load_parquet(path_to_file, engine=None, verbose=False, prt_kwargs=None, raise_error=False,
                 **kwargs):
    # noinspection unresolved-references
    """
    Load data from a `Parquet`_ file.

    This function provides a flexible interface for loading Parquet files.
    It uses ``pandas.read_parquet`` or ``geopandas.read_parquet``. If the specified engine is
    invalid or unavailable, it falls back to ``pyarrow.parquet.read_table``.

    :param path_to_file: Path where the Parquet file is saved.
    :type path_to_file: str | os.PathLike
    :param engine: Parquet library to use; options are ``None`` (default), ``'pyarrow'`` or
        ``'fastparquet'`` (deprecated in Pandas); ``'auto'`` is also accepted for backward
        compatibility and is treated the same as ``None``, because Pandas deprecates
        passing ``engine='auto'`` explicitly. When ``engine`` is ``None`` (or ``'auto'``),
        the argument is not passed on and Pandas picks its default. For geospatial Parquet
        files, which are read by GeoPandas, the value is validated but otherwise not used.
        If the engine is invalid or unavailable, the function falls back to PyArrow (see the
        note below).
    :type engine: str | None
    :param verbose: Whether to print progress information; defaults to ``False``.
    :type verbose: bool | int
    :param prt_kwargs: [Optional] Additional parameters for
        :func:`pyhelpers.store._check_loading_path`; defaults to ``None``.
    :type prt_kwargs: dict | None
    :param raise_error: Whether to raise exceptions; if ``False`` (default), errors are caught,
        a failure message is printed when ``verbose`` is true, and ``None`` is returned.
    :param kwargs: [Optional] Additional parameters for `pandas.read_parquet()`_,
        `geopandas.read_parquet()`_ or `pyarrow.parquet.read_table()`_.
    :return: Data retrieved from the specified path.
    :rtype: pandas.DataFrame | geopandas.GeoDataFrame | pyarrow.Table | None

    .. _`Parquet`: https://arrow.apache.org/docs/python/parquet.html
    .. _`pandas.read_parquet()`:
        https://pandas.pydata.org/docs/reference/api/pandas.read_parquet.html
    .. _`geopandas.read_parquet()`:
        https://geopandas.org/en/stable/docs/reference/api/geopandas.read_parquet.html
    .. _`pyarrow.parquet.read_table()`:
        https://arrow.apache.org/docs/python/generated/pyarrow.parquet.read_table.html

    .. note::
        If the primary loaders fail (e.g. due to an invalid ``engine``), the function
        falls back to PyArrow, issues a ``UserWarning`` (regardless of ``verbose``), and
        attempts to convert the resulting table back to a DataFrame. If conversion fails,
        a ``pyarrow.Table`` is returned.

    **Examples**::

        >>> from pyhelpers.store import load_parquet, save_parquet
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> parquet_pathname = cd(example_output_dir, "dat.parquet")
        >>> parquet_dat1 = example_dataframe()
        >>> save_parquet(parquet_dat1, parquet_pathname, verbose=True)
        Saving "dat.parquet" to "pyhelpers_tutorial/data/" ... Done.
        >>> parquet_dat1 = load_parquet(parquet_pathname, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.parquet" ... Done.

        >>> parquet_dat1  # doctest: +NORMALIZE_WHITESPACE
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> # Trigger fallback by providing an invalid engine.
        >>> import warnings
        >>> with warnings.catch_warnings(record=True) as caught:
        ...     warnings.simplefilter('always')
        ...     parquet_dat2 = load_parquet(parquet_pathname, engine='invalid', verbose=True)
        Loading "pyhelpers_tutorial/data/dat.parquet" ... Done.
        >>> bool(caught)
        True

        >>> parquet_dat2.equals(parquet_dat1)
        True

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.

    .. seealso::

        - Example data can be referred to in the function :func:`~pyhelpers.store.save_parquet`.
    """

    _check_loading_path(path=path_to_file, verbose=verbose, **(prt_kwargs or {}))

    try:
        is_geospatial = _is_parquet_geospatial(path_to_file, pq)  # noqa

        try:
            # Try the high-level loaders (includes the internal fastparquet fix)
            data, warn_message = _load_parquet(
                path_to_file=path_to_file,
                is_geospatial=is_geospatial,
                engine=engine,
                gpd_module=gpd,  # noqa
                **kwargs
            )

        except Exception as e:
            warn_message = f"Primary loader failed ({e}). Falling back to PyArrow."

            data = _load_parquet_fallback(
                path_to_file=path_to_file,
                pq_module=pq,  # noqa
                is_geospatial=is_geospatial,
                kwargs=kwargs
            )  # noqa

            if not isinstance(data, (pd.DataFrame, gpd.GeoDataFrame)):  # noqa
                warn_message += "\nDataFrame conversion also failed. Returning a `pyarrow.Table`."

    except Exception as e:
        _print_failure_message(e=e, prefix="Failed.", verbose=verbose, raise_error=raise_error)
        return None

    if verbose:
        print("Done.")

    # Emitted outside the try block, so a warning promoted to an error (e.g. by ``-W error``)
    # is no longer swallowed and turned into a silent ``None``; emitted regardless of
    # ``verbose``, because a fallback can silently change the type of the returned object
    if warn_message:
        warnings.warn(warn_message, UserWarning)

    return data


@_lazy_check_dependencies('fiona', 'shapely', gpd='geopandas')
def _read_gpkg_file(path_to_file, engine='geopandas', suppress_warnings=True, target_crs=None,
                    verbose=False, **kwargs):
    """
    Internal helper to read a single layer from a GeoPackage using a specified engine.

    :param path_to_file: Path to the GeoPackage file.
    :type path_to_file: str | pathlib.Path | os.PathLike
    :param engine: The parsing engine (``'geopandas'``/``'gpd'`` or ``'fiona'``).
    :type engine: str
    :param suppress_warnings: Whether to ignore non-critical OGR warnings.
    :type suppress_warnings: bool
    :param target_crs: Optional CRS to reproject the data into (e.g. 'EPSG:27700').
    :type target_crs: Any | None
    :param verbose: Whether to print progress or layer information. Defaults to ``False``.
    :type verbose: bool | int
    :param kwargs: Arguments passed to ``geopandas.read_file`` or ``fiona.open``.
    :return: A cleaned and downcast GeoDataFrame.
    :rtype: geopandas.GeoDataFrame
    """

    if not isinstance(engine, str):
        raise TypeError(f"Invalid engine type: {type(engine).__name__}. `engine` must be a string.")

    engine_ = engine.lower()
    if engine_ not in {'geopandas', 'gpd', 'fiona'}:
        raise ValueError(f"Invalid engine: '{engine}'. Choose 'geopandas' or 'fiona'.")

    if verbose == 2:
        lyr_name = kwargs.get('layer', 'default')
        engine_str = "'GeoPandas'" if engine_ in {'geopandas', 'gpd'} else "'Fiona'"
        print(f"\n  Parsing layer '{lyr_name}' using {engine_str}", end=" ... ", flush=True)

    if engine_ in {'geopandas', 'gpd'}:
        if suppress_warnings:
            with suppress_gpkg_warnings():
                gdf = gpd.read_file(path_to_file, **kwargs)  # noqa
        else:
            gdf = gpd.read_file(path_to_file, **kwargs)  # noqa

    elif engine_ == 'fiona':
        with fiona.open(path_to_file, **kwargs) as f:  # noqa
            crs = f.crs
            # features = [
            #     {
            #         'type': 'Feature',
            #         'properties': dict(feat.get('properties', {})),
            #         'geometry':
            #             shapely.geometry.shape(feat['geometry']) if feat.get('geometry') else None
            #     }
            #     for feat in f
            # ]
            gdf = gpd.GeoDataFrame.from_features(f, crs=crs)  # noqa

        # Ensure geometry is the last column
        cols = [c for c in gdf.columns if c != 'geometry']
        gdf = gdf[cols + ['geometry']]

    if target_crs is not None and gdf.crs is not None:
        target_crs_obj = pyproj.CRS.from_user_input(target_crs)
        # Use equals() to compare the underlying projection parameters
        if not gdf.crs.equals(target_crs_obj):
            gdf = gdf.to_crs(crs=target_crs_obj)

    return gdf


def _load_geopackage(path_to_file, layer=None, engine='geopandas', target_crs=None,
                     suppress_warnings=True, verbose=False, **kwargs):
    """
    Reads a GeoPackage file and returns data for all layers.

    If the GeoPackage contains multiple layers, returns a dictionary of GeoDataFrames.
    If it contains a single layer, returns a single GeoDataFrame.

    :param path_to_file: Path to the GeoPackage (.gpkg) file.
    :type path_to_file: str | pathlib.Path | os.PathLike
    :param layer: Name of a specific layer to read.
        If ``None`` (default), returns all layers as a dictionary or a single GeoDataFrame if only
        one layer exists.
    :type layer: str | None
    :param engine: Valid options include ``'geopandas'``, ``'gpd'``, and ``'fiona'``.
    :type engine: str
    :param target_crs: Optional CRS for reprojection.
    :type target_crs: Any | None
    :param suppress_warnings: Whether to hide underlying OGR or engine warnings.
        Defaults to ``True``.
    :type suppress_warnings: bool
    :param verbose: Whether to print progress or layer information. Defaults to ``False``.
    :type verbose: bool | int
    :param kwargs: Additional parameters passed to `geopandas.read_file` or `fiona.open`,
        depending on ``engine`` (e.g. ``bbox``, ``rows``, or ``where``).
    :return: A GeoDataFrame (single layer), or a dictionary mapping layer names to GeoDataFrames,
        or ``None`` if no valid layers found.
    :rtype: geopandas.GeoDataFrame | dict[str, geopandas.GeoDataFrame] | None

    :raises TypeError: If ``engine`` is not a string.
    :raises ValueError: If ``engine`` is not one of the supported options.
    """

    # Retrieve all layer names available in the GeoPackage
    with suppress_gpkg_warnings():
        layers_info = gpd.list_layers(path_to_file)  # noqa
        all_layers = layers_info['name'].tolist()

    # OGR sometimes exposes these as layers if the file is slightly malformed
    internal_layers = {
        'gpkg_contents',
        'gpkg_geometry_columns',
        'gpkg_spatial_ref_sys',
        'gpkg_tile_matrix',
        'gpkg_tile_matrix_set',
        'gpkg_extensions',
        'sqlite_sequence',
        'spatial_ref_sys',
    }
    # Filter out known SQLite/GPKG system or internal metadata layers
    valid_layers = [lyr for lyr in all_layers if lyr.lower() not in internal_layers]

    # Define metadata parameters to pass to the helper
    common_params = dict(
        path_to_file=path_to_file,
        engine=engine,
        target_crs=target_crs,
        suppress_warnings=suppress_warnings,
        verbose=verbose
    )

    if layer is not None:
        if layer in valid_layers:
            return _read_gpkg_file(layer=layer, **common_params, **kwargs)
        else:
            raise ValueError(
                f"Layer '{layer}' not found in {path_to_file}. "
                f"Available valid layers: {valid_layers}")

    if len(valid_layers) > 1:  # Load each layer into a dictionary
        return {lyr: _read_gpkg_file(layer=lyr, **common_params, **kwargs) for lyr in valid_layers}

    elif len(valid_layers) == 1:  # Load the single layer directly (layer=None or first in list)
        kwargs['layer'] = valid_layers[0]
        return _read_gpkg_file(**common_params, **kwargs)

    return None  # No layers found


def load_geopackage(path_to_file, layer=None, engine='geopandas', target_crs=None,
                    suppress_warnings=True, verbose=False, prt_kwargs=None, raise_error=False,
                    **kwargs):
    # noinspection unresolved-references
    """
    Load data from a GeoPackage file with support for multi-layer datasets.

    :param path_to_file: Path to the GeoPackage file.
    :type path_to_file: str | pathlib.Path | os.PathLike
    :param layer: Name of a specific layer to read.
        If ``None`` (default), returns all layers as a dictionary or a single GeoDataFrame if only
        one layer exists.
    :type layer: str | None
    :param engine: The parsing engine to use (``'geopandas'`` or ``'fiona'``).
        Defaults to ``'geopandas'``.
    :type engine: str
    :param target_crs: Optional CRS for reprojection.
    :type target_crs: Any | None
    :param suppress_warnings: If ``True``, silences common OGR 'Measured Geometry' warnings.
    :type suppress_warnings: bool
    :param verbose: If ``True``, prints the loading status and feature counts.
    :type verbose: bool | int
    :param prt_kwargs: Optional dictionary of keyword arguments for the internal
        path check printer (e.g., ``prefix``, ``suffix``).
    :type prt_kwargs: dict | None
    :param raise_error: If ``True``, re-raises any caught exceptions during loading.
        If ``False``, prints a failure message and returns ``None``.
    :type raise_error: bool
    :param kwargs: Additional arguments passed to the engine (e.g., ``layer``, ``bbox``, ``rows``).
    :return: A GeoDataFrame for single-layer files, or a dictionary of
        {layer_name: GeoDataFrame} for multi-layer files.
    :rtype: geopandas.GeoDataFrame | dict[str, geopandas.GeoDataFrame] | None

    **Examples**::

        >>> from pyhelpers.store import load_geopackage, save_geopackage
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe
        >>> import geopandas as gpd

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> gpkg_dat = example_dataframe().reset_index()
        >>> gpkg_dat = gpd.GeoDataFrame(
        ...     gpkg_dat,
        ...     geometry=gpd.points_from_xy(gpkg_dat['Longitude'], gpkg_dat['Latitude']),
        ...     crs='EPSG:4326'
        ... )
        >>> gpkg_pathname = cd(example_output_dir, "dat.gpkg")
        >>> save_geopackage(gpkg_dat, gpkg_pathname, verbose=True)
        Saving "dat.gpkg" to "pyhelpers_tutorial/data/" ... Done.

        >>> gpkg_dat = load_geopackage(gpkg_pathname, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.gpkg" ... Done.

        >>> gpkg_dat
                 City  Longitude   Latitude                   geometry
        0      London  -0.127647  51.507322  POINT (-0.12765 51.50732)
        1  Birmingham  -1.902691  52.479699   POINT (-1.90269 52.4797)
        2  Manchester  -2.245115  53.479489  POINT (-2.24511 53.47949)
        3       Leeds  -1.543794  53.797418  POINT (-1.54379 53.79742)

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    _check_loading_path(path=path_to_file, verbose=verbose, **(prt_kwargs or {}))

    try:
        data = _load_geopackage(
            path_to_file=path_to_file,
            layer=layer,
            engine=engine,
            target_crs=target_crs,
            suppress_warnings=suppress_warnings,
            verbose=verbose,
            **kwargs
        )

        if verbose:
            print("Done.")

        return data

    except Exception as e:
        _print_failure_message(e=e, prefix="Failed.", verbose=verbose, raise_error=raise_error)


@_lazy_check_dependencies(sp='scipy.sparse')
def load_csr_matrix(path_to_file, verbose=False, prt_kwargs=None, raise_error=False, **kwargs):
    # noinspection shadowing-names,unresolved-references
    """
    Load in a compressed sparse row (CSR) or compressed row storage (CRS).

    :param path_to_file: Path to the CSR file (e.g. with extension ".npz").
    :type path_to_file: str | os.PathLike
    :param verbose: Whether to print relevant information in console as the function runs;
        defaults to ``False``.
    :type verbose: bool | int
    :param prt_kwargs: [Optional] Additional parameters for
        :func:`pyhelpers.store._check_loading_path`; defaults to ``None``.
    :type prt_kwargs: dict | None
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :type raise_error: bool
    :param kwargs: [Optional] Additional parameters for the function `numpy.load()`_.
    :return: A compressed sparse row.
    :rtype: scipy.sparse.csr.csr_matrix

    .. _`numpy.load()`: https://numpy.org/doc/stable/reference/generated/numpy.load

    **Examples**::

        >>> from pyhelpers.store import load_csr_matrix
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from scipy.sparse import csr_matrix
        >>> from scipy.sparse import save_npz

        >>> data = [1, 2, 3, 4, 5, 6]
        >>> indices = [0, 2, 2, 0, 1, 2]
        >>> indptr = [0, 2, 3, 6]
        >>> csr_mat = csr_matrix((data, indices, indptr), shape=(3, 3))
        >>> csr_mat.shape, csr_mat.nnz
        ((3, 3), 6)

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> path_to_csr_npz = cd(example_output_dir, "csr_matrix.npz")
        >>> save_npz(path_to_csr_npz, csr_mat)
        >>> csr_mat_ = load_csr_matrix(path_to_csr_npz, verbose=True)
        Loading "pyhelpers_tutorial/data/csr_matrix.npz" ... Done.

        >>> # .nnz gets the count of explicitly-stored values (non-zeros)
        >>> (csr_mat != csr_mat_).count_nonzero() == 0
        np.True_

        >>> (csr_mat != csr_mat_).nnz == 0
        True

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    _check_loading_path(path=path_to_file, verbose=verbose, **(prt_kwargs or {}))

    try:
        csr_loader = np.load(path_to_file, **kwargs)

        data = csr_loader['data']
        indices = csr_loader['indices']
        indptr = csr_loader['indptr']
        shape = csr_loader['shape']

        csr_mat = sp.csr_matrix((data, indices, indptr), shape)  # noqa

        if verbose:
            print("Done.")

        return csr_mat

    except Exception as e:
        _print_failure_message(e, prefix="Failed.", verbose=verbose, raise_error=raise_error)


@functools.lru_cache(maxsize=64)
def _get_load_func(file_ext):
    """
    Finds the appropriate loader function based on a file extension.

    This function uses an LRU cache to ensure that once an extension is mapped
    to a loader, subsequent lookups are nearly instantaneous (``O(1)``).

    :param file_ext: The file extension string (e.g. ``".pickle.gz"`` or ``".parquet"``).
    :type file_ext: str
    :return: The loader function if a match is found; otherwise, ``None``.
    :rtype: typing.Callable | None

    .. note::

        **Logic**: The mapping follows a specific order where nested extensions
        (e.g. ``".pkl.gz"``) are prioritized over general compression extensions (e.g. ``".gz"``)
        to ensure the specialized loader is selected.

    **Examples**::

        >>> from pyhelpers.store.loaders import _get_load_func

        >>> _get_load_func(".parquet").__name__
        'load_parquet'
        >>> _get_load_func(".pkl.gz").__name__
        'load_pickle'
        >>> _get_load_func(".gz").__name__
        'load_joblib'
    """

    _mapping = {
        (".pickle", ".pickle.bz2", ".pickle.gz", ".pickle.gzip", ".pickle.lzma", ".pickle.xz",
         ".pkl", ".pkl.bz2", ".pkl.gz", ".pkl.gzip", ".pkl.lzma", ".pkl.xz"): load_pickle,
        (".csv", ".txt"): load_csv,
        (".xlsx", ".xls", ".ods"): load_spreadsheets,
        (".json",): load_json,
        (".fea", ".feather"): load_feather,
        (".parquet", ".geoparquet"): load_parquet,
        (".gpkg", ".geopackage"): load_geopackage,
        (".npz",): load_csr_matrix,
        (".joblib", ".sav", ".z", ".gz", ".bz2", ".xz", ".lzma"): load_joblib,
    }

    return next((func for ext, func in _mapping.items() if file_ext.endswith(ext)), None)


def load_data(path_to_file, verbose=False, show_warning=True, prt_kwargs=None, raise_error=False,
              **kwargs):
    # noinspection unresolved-references,GrazieInspection
    """
    Load data from a file.

    :param path_to_file: Pathname of the file; supported formats include
        `Pickle`_, `CSV`_, `Microsoft Excel`_ spreadsheet, `JSON`_, `Joblib`_, `Feather`_,
        `Parquet`_ and `GeoPackage`_.
    :type path_to_file: str | os.PathLike
    :param verbose: Whether to print relevant information in console as the function runs;
        defaults to ``False``.
    :type verbose: bool | int
    :param show_warning: Whether to show a warning message if an unknown error occurs;
        defaults to ``True``.
    :type show_warning: bool
    :param prt_kwargs: [Optional] Additional parameters for the function
        :func:`pyhelpers.store._check_loading_path`; defaults to ``None``.
    :type prt_kwargs: dict | None
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :type raise_error: bool
    :param kwargs: [Optional] Additional parameters for one of the following functions:
        :func:`~pyhelpers.store.load_pickle`,
        :func:`~pyhelpers.store.load_csv`,
        :func:`~pyhelpers.store.load_spreadsheets`,
        :func:`~pyhelpers.store.load_json`,
        :func:`~pyhelpers.store.load_joblib`,
        :func:`~pyhelpers.store.load_feather`,
        :func:`~pyhelpers.store.load_parquet`, or
        :func:`~pyhelpers.store.load_geopackage`.
    :return: Data retrieved from the specified path ``path_to_file``.
    :rtype: typing.Any

    .. _`CSV`: https://en.wikipedia.org/wiki/Comma-separated_values
    .. _`Pickle`: https://docs.python.org/3/library/pickle.html
    .. _`Microsoft Excel`: https://en.wikipedia.org/wiki/Microsoft_Excel
    .. _`JSON`: https://www.json.org/json-en.html
    .. _`Joblib`: https://pypi.org/project/joblib/
    .. _`Feather`: https://arrow.apache.org/docs/python/feather.html
    .. _`Parquet`: https://arrow.apache.org/docs/python/parquet.html
    .. _`GeoPackage`: https://www.geopackage.org/

    .. note::

        - Example data can be referred to in the function :func:`~pyhelpers.store.save_data`.

    **Examples**::

        >>> from pyhelpers.store import (
        ...     load_data,
        ...     save_feather,
        ...     save_joblib,
        ...     save_json,
        ...     save_pickle,
        ...     save_spreadsheet
        ... )
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)
        >>> data = example_dataframe()

        >>> dat_pathname = cd(example_output_dir, "dat.pkl")
        >>> save_pickle(data, dat_pathname, verbose=True)
        Saving "dat.pkl" to "pyhelpers_tutorial/data/" ... Done.

        >>> dat_pathname = cd(example_output_dir, "dat.csv")
        >>> save_spreadsheet(data, dat_pathname, index=True, verbose=True)
        Saving "dat.csv" to "pyhelpers_tutorial/data/" ... Done.

        >>> dat_pathname = cd(example_output_dir, "dat.json")
        >>> json_dat = data.T.to_dict()
        >>> save_json(json_dat, dat_pathname, indent=4, verbose=True)
        Saving "dat.json" to "pyhelpers_tutorial/data/" ... Done.

        >>> dat_pathname = cd(example_output_dir, "dat.feather")
        >>> save_feather(data, dat_pathname, verbose=True)
        Saving "dat.feather" to "pyhelpers_tutorial/data/" ... Done.

        >>> dat_pathname = cd(example_output_dir, "dat.joblib")
        >>> save_joblib(data.to_numpy(), dat_pathname, verbose=True)
        Saving "dat.joblib" to "pyhelpers_tutorial/data/" ... Done.

        >>> dat_pathname = cd(example_output_dir, "dat.pkl")
        >>> pickle_dat = load_data(dat_pathname, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.pkl" ... Done.

        >>> pickle_dat  # doctest: +NORMALIZE_WHITESPACE
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> dat_pathname = cd(example_output_dir, "dat.csv")
        >>> csv_dat = load_data(dat_pathname, index_col=0, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.csv" ... Done.

        >>> csv_dat  # doctest: +NORMALIZE_WHITESPACE
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> dat_pathname = cd(example_output_dir, "dat.json")
        >>> json_dat = load_data(dat_pathname, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.json" ... Done.

        >>> json_dat  # doctest: +NORMALIZE_WHITESPACE
        {'London': {'Longitude': -0.1276474, 'Latitude': 51.5073219},
         'Birmingham': {'Longitude': -1.9026911, 'Latitude': 52.4796992},
         'Manchester': {'Longitude': -2.2451148, 'Latitude': 53.4794892},
         'Leeds': {'Longitude': -1.5437941, 'Latitude': 53.7974185}}

        >>> dat_pathname = cd(example_output_dir, "dat.feather")
        >>> feather_dat = load_data(dat_pathname, index_col=0, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.feather" ... Done.

        >>> feather_dat  # doctest: +NORMALIZE_WHITESPACE
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> dat_pathname = cd(example_output_dir, "dat.joblib")
        >>> joblib_dat = load_data(dat_pathname, verbose=True)
        Loading "pyhelpers_tutorial/data/dat.joblib" ... Done.

        >>> joblib_dat  # doctest: +NORMALIZE_WHITESPACE
        array([[-0.1276474, 51.5073219],
               [-1.9026911, 52.4796992],
               [-2.2451148, 53.4794892],
               [-1.5437941, 53.7974185]])

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    file_ext = "".join(pathlib.Path(path_to_file).suffixes).lower()

    # Find the loader function
    load_func = _get_load_func(file_ext)

    if load_func:
        return load_func(
            path_to_file=path_to_file,
            verbose=verbose,
            prt_kwargs=prt_kwargs,
            raise_error=raise_error,
            **kwargs
        )

    # Fallback for unrecognized formats
    if show_warning:
        logging.getLogger(__name__).warning(
            'Warning: The file format/extension "%s" is not recognized by `load_data()`.',
            file_ext)

    return None
