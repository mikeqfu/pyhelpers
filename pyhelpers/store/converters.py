"""
Utilities for file extraction and format conversion

The functions and classes of this module take data objects and perform various operations,
including compression and conversion.
"""

import copy
import importlib.resources
import os
import pathlib
import subprocess  # nosec
import tempfile
import zipfile

from .._cache import _check_dependencies, _find_file_path, _format_display_path, \
    _get_relative_path, _print_failure_message


# ==================================================================================================
# Uncompress data
# ==================================================================================================

def unzip(zip_file_path, output_dir=None, return_output_dir=False, verbose=False, raise_error=False,
          as_str=False, **kwargs):
    # noinspection shadowing-names,unresolved-references
    """
    Unzip data from a `Zip
    <https://support.microsoft.com/en-gb/help/14200/windows-compress-uncompress-zip-files>`_
    (compressed) file.

    This function extracts all contents of a Zip archive to a specified directory.
    If no output directory is provided, a directory named after the Zip file
    (without extension) is created in the same location.

    :param zip_file_path: Path where the Zip file is saved.
    :type zip_file_path: str | pathlib.Path | os.PathLike
    :param output_dir: Directory where extracted data will be saved. Defaults to ``None``.
    :type output_dir: str | pathlib.Path | os.PathLike | None
    :param return_output_dir: Whether to return the path to the output directory after successful
        extraction. Defaults to ``False``.
    :type return_output_dir: bool
    :param as_str: Whether to return the output directory as a string. If ``False``, returns a
        ``pathlib.Path`` object. Only applies when ``return_output_dir=True``. Defaults to ``False``.
    :type as_str: bool
    :param verbose: Whether to print relevant information to the console. Defaults to ``False``.
    :type verbose: bool | int
    :param raise_error: Whether to raise an exception on failure. Defaults to ``False``.
    :type raise_error: bool
    :param kwargs: [Optional] Additional parameters for the method `zipfile.ZipFile.extractall()`_.
    :return: The output directory if ``return_output_dir=True`` and extraction succeeds;
        otherwise, ``None``.
    :rtype: pathlib.Path | str | None

    .. _`zipfile.ZipFile.extractall()`:
        https://docs.python.org/3/library/zipfile.html#zipfile.ZipFile.extractall

    **Examples**::

        >>> from pyhelpers.store import unzip
        >>> from pathlib import Path
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> import zipfile

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)

        >>> zip_file_path = example_output_dir / "sample.zip"
        >>> with zipfile.ZipFile(zip_file_path, mode='w') as archive:
        ...     archive.writestr("zipped.txt", "test")

        >>> output_dir_1 = unzip(zip_file_path, return_output_dir=True, verbose=True)
        Extracting "pyhelpers_tutorial/data/sample.zip" to "pyhelpers_tutorial/data/sample/" .....
        >>> (output_dir_1 / "zipped.txt").read_text(encoding='utf-8')
        'test'

        >>> output_dir_2 = example_output_dir / "alternate"
        >>> output_dir_2 = unzip(
        ...     zip_file_path, output_dir=output_dir_2, return_output_dir=True,
        ...     as_str=True, verbose=True
        ... )
        Extracting "pyhelpers_tutorial/data/sample.zip" to "pyhelpers_tutorial/data/alternate/"...
        >>> Path(output_dir_2, "zipped.txt").read_text(encoding='utf-8')
        'test'

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    if output_dir is None:
        output_dir_ = os.path.splitext(os.fspath(zip_file_path))[0]
    else:
        output_dir_ = os.fspath(output_dir)

    os.makedirs(output_dir_, exist_ok=True)

    if verbose:
        rel_path, out_dir = map(
            lambda x: _format_display_path(_get_relative_path(x)), [zip_file_path, output_dir_]
        )
        print(f'Extracting {rel_path} to {out_dir}', end=" ... ")

    try:
        with zipfile.ZipFile(file=zip_file_path) as zf:
            zf.extractall(path=output_dir_, **kwargs)

        if verbose:
            print("Done.")

        if return_output_dir:
            return output_dir_ if as_str else pathlib.Path(output_dir_)

    except Exception as e:
        _print_failure_message(e, "Failed.", verbose=verbose, raise_error=raise_error)


def seven_zip(zip_file_path, output_dir=None, mode='aoa', return_output_dir=False, verbose=False,
              raise_error=False, seven_zip_exe=None, as_str=False):
    # noinspection PyShadowingNames,unresolved-references
    """
    Extract data from a compressed file using `7-Zip <https://www.7-zip.org/>`_.

    This function extracts contents from supported compressed archives using the 7-Zip
    executable. If no output directory is specified, an extraction directory named
    after the archive is generated automatically.

    :param zip_file_path: Path where the compressed file is saved.
    :type zip_file_path: str | pathlib.Path | os.PathLike
    :param output_dir: Directory where extracted data will be saved. Defaults to ``None``.
    :type output_dir: str | pathlib.Path | os.PathLike | None
    :param mode: Extraction mode flag passed to 7-Zip. Defaults to ``'aoa'``.
    :type mode: str
    :param return_output_dir: Whether to return the path to the output directory after successful
        extraction. Defaults to ``False``.
    :type return_output_dir: bool
    :param as_str: Whether to return the output directory as a string. If ``False``, returns a
        ``pathlib.Path`` object. Only applies when ``return_output_dir=True``. Defaults to ``False``.
    :type as_str: bool
    :param verbose: Whether to print relevant information to the console. Defaults to ``False``.
    :type verbose: bool | int
    :param raise_error: Whether to raise an exception on failure. Defaults to ``False``.
    :type raise_error: bool
    :param seven_zip_exe: Path to the 7-Zip executable (e.g. "*7z.exe*"). If ``None``, the default
        installation path is used, e.g. "*C:\\Program Files\\7-Zip\\7z.exe*" (on Windows).
        Defaults to ``None``.
    :type seven_zip_exe: str | pathlib.Path | os.PathLike | None
    :return: The output directory if ``return_output_dir=True`` and extraction succeeds;
        otherwise, ``None``.
    :rtype: pathlib.Path | str | None

    **Examples**::

        >>> from pyhelpers.store import seven_zip
        >>> from pathlib import Path
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> import zipfile

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)

        >>> zip_file_path = example_output_dir / "sample.zip"
        >>> with zipfile.ZipFile(zip_file_path, mode='w') as archive:
        ...     archive.writestr("zipped.txt", "test")
        >>> output_dir = seven_zip(zip_file_path, return_output_dir=True)
        >>> (output_dir / "zipped.txt").read_text(encoding='utf-8')
        'test'

        >>> output_dir_str = seven_zip(zip_file_path, return_output_dir=True, as_str=True)
        >>> Path(output_dir_str, "zipped.txt").read_text(encoding='utf-8')
        'test'

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    zf_path = os.fspath(zip_file_path)

    exe_name = "7z"
    optional_pathnames = {exe_name, f'{exe_name}.exe', f'C:/Program Files/7-Zip/{exe_name}.exe'}
    exe_exists, exe = _find_file_path(
        name=exe_name,
        options=optional_pathnames,
        target=seven_zip_exe,
        as_str=True
    )

    if exe_exists:
        if output_dir is None:
            output_dir = os.path.splitext(zf_path)[0]
        else:
            output_dir = os.path.normpath(os.fspath(output_dir))

        try:
            command_args = [exe, 'x', zf_path, f'-o{output_dir}', f'-{mode}']
            if not verbose:
                command_args += ['-bso0', '-bsp0']

            rslt = subprocess.run(command_args, check=True)  # nosec

            if verbose:
                print("\nDone." if rslt.returncode == 0 else "\nFailed.")

            if return_output_dir:
                return output_dir if as_str else pathlib.Path(output_dir)

        except Exception as e:
            _print_failure_message(e, "Error:", verbose=verbose, raise_error=raise_error)

    else:
        if raise_error:
            raise FileNotFoundError(
                '"7-Zip" (https://www.7-zip.org/) is required to run this function; '
                'however, it is not found on this device.\nInstall it and then try again.'
            )

        return None


# ==================================================================================================
# Convert data
# ==================================================================================================


def _markdown_to_rst_print(abs_input_path, abs_output_path, verbose):
    if verbose:
        rel_input_path, rel_output_path = map(
            lambda x: pathlib.Path(_get_relative_path(x)), (abs_input_path, abs_output_path))

        if not os.path.exists(abs_output_path):
            msg = (f'Converting {_format_display_path(rel_input_path)} '
                   f'to {_format_display_path(rel_output_path)}')
        else:
            msg = (f'Updating "{rel_output_path.name}" '
                   f'in {_format_display_path(rel_output_path.parent)}')
        print(msg, end=" ... ")


def _markdown_to_rst_b_by_pandoc(pandoc_exists, pandoc_exe_, abs_input_path, abs_output_path,
                                 arg_f, arg_t, reverse):
    if pandoc_exists:
        cmd_args = [
            pandoc_exe_, '--wrap=preserve', abs_input_path, '-f', arg_f, '-t', arg_t]
        if reverse:
            cmd_args += ['-o', abs_output_path]
        else:
            cmd_args += ['-s', '-o', abs_output_path]

        rslt = subprocess.run(cmd_args, check=True)  # nosec
        ret_code = rslt.returncode

    else:
        ret_code = -1

    return ret_code


def _markdown_to_rst_by_pypandoc(abs_input_path, arg_t, abs_output_path, **kwargs):
    py_pandoc = _check_dependencies('pypandoc')

    if 'extra_args' in kwargs:
        kwargs['extra_args'].append(['--wrap=preserve'])
    else:
        kwargs.update({'extra_args': ['--wrap=preserve']})

    rslt = py_pandoc.convert_file(
        source_file=str(abs_input_path), to=arg_t, outputfile=str(abs_output_path),
        **kwargs)

    ret_code = 0 if rslt == '' else -2

    return ret_code


def markdown_to_rst(path_to_md, path_to_rst, reverse=False, engine=None, pandoc_exe=None,
                    verbose=False, raise_error=False, **kwargs):
    # noinspection GrazieInspection,unresolved-references
    """
    Convert a `Markdown <https://daringfireball.net/projects/markdown/>`_ (.md) file to a
    `reStructuredText <https://docutils.readthedocs.io/en/sphinx-docs/user/rst/quickstart.html>`_
    (.rst) file.

    This function relies on `Pandoc <https://pandoc.org/>`_ or
    `pypandoc <https://github.com/bebraw/pypandoc>`_, given the specified ``engine``.

    :param path_to_md: The path where the Markdown file is saved.
    :type path_to_md: str | os.PathLike
    :param path_to_rst: The path where the reStructuredText file will be saved.
    :type path_to_rst: str | os.PathLike
    :param reverse: Specifies whether to convert an .rst file to a .md file; defaults to ``False``.
    :type reverse: bool
    :param engine: The engine/module used for performing the conversion;
        if ``engine=None`` (default), the function utilizes `Pandoc <https://pandoc.org/>`_,
        ``'pypandoc'`` otherwise.
    :type engine: None | str
    :param pandoc_exe: The path to the executable "*pandoc.exe*";
        If ``pandoc_exe=None`` (default), the default installation path will be used, e.g.
        "*C:\\\\Program Files\\\\Pandoc\\\\pandoc.exe*" (on Windows).
    :type pandoc_exe: str | None
    :param verbose: Whether to print relevant information to the console; defaults to ``False``.
    :type verbose: bool | int
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :type raise_error: bool
    :param kwargs: [Optional] Additional parameters for the function `pypandoc.convert_file()`_
        (if ``engine='pypandoc'``).

    .. _`pypandoc.convert_file()`: https://github.com/NicklasTegner/pypandoc#usage

    **Examples**::

        >>> from pyhelpers.store import markdown_to_rst
        >>> from pyhelpers.dirs import cd, delete_dir

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data", mkdir=True)

        >>> md_file_path = cd(example_output_dir, "readme.md")
        >>> md_file_path.write_text("# Example", encoding='utf-8')

        >>> rst_file_path = cd(example_output_dir, "readme.rst")
        >>> markdown_to_rst(md_file_path, rst_file_path, engine='pypandoc', verbose=True)
        Converting "pyhelpers_tutorial/data/readme.md" to "pyhelpers_tutorial/data/readme.rst" ...

        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    exe_name = "pandoc"
    optional_pathnames = {exe_name, f"{exe_name}.exe", f"C:/Program Files/Pandoc/{exe_name}.exe"}
    pandoc_exists, pandoc_exe_ = _find_file_path(
        name=exe_name, options=optional_pathnames, target=pandoc_exe, as_str=True)

    input_path, output_path = path_to_md, path_to_rst
    arg_f, arg_t = 'markdown+smart', 'rst+smart'
    if reverse:
        input_path, output_path = output_path, input_path
        arg_f, arg_t = arg_t, arg_f

    abs_input_path, abs_output_path = map(pathlib.Path, [input_path, output_path])
    # assert abs_from_path.suffix == ".md" and abs_to_path.suffix == ".rst"

    _markdown_to_rst_print(
        abs_input_path=abs_input_path, abs_output_path=abs_output_path, verbose=verbose)

    try:
        if engine is None:
            ret_code = _markdown_to_rst_b_by_pandoc(
                pandoc_exists=pandoc_exists, pandoc_exe_=pandoc_exe_, abs_input_path=abs_input_path,
                abs_output_path=abs_output_path, arg_f=arg_f, arg_t=arg_t, reverse=reverse)

        else:
            ret_code = _markdown_to_rst_by_pypandoc(
                abs_input_path=abs_input_path, arg_t=arg_t, abs_output_path=abs_output_path,
                **kwargs)

        if verbose:
            if ret_code == 0:
                print("Done.")
            elif ret_code == -1:
                print(
                    "Failed.\n"
                    "\"Pandoc\" (https://pandoc.org/) is required to proceed with `engine=None`; "
                    "however, it is not found on this device.\n"
                    "Install it and then try again; or, try instead `engine='pypandoc'`")
            else:
                print("Failed.")

    except Exception as e:
        _print_failure_message(e, "Error:", verbose=verbose, raise_error=raise_error)


def _xlsx_to_csv_prep(path_to_xlsx, path_to_csv=None, vbscript=None, as_str=False):
    """
    Prepare the VBScript and CSV file paths for converting an Excel spreadsheet (*.xlsx*/*.xls*)
    to a `CSV <https://en.wikipedia.org/wiki/Comma-separated_values>`_ file.

    :param path_to_xlsx: The path to the Excel spreadsheet (in .xlsx format).
    :type path_to_xlsx: str | os.PathLike
    :param path_to_csv: The path to the CSV file:

        - When ``path_to_csv=None``, a temporary file is generated;
        - When ``path_to_csv=""``, the CSV file is generated in the same directory as the source
          Excel spreadsheet;
        - Otherwise, it specifies a specific path.

    :type path_to_csv: str | os.PathLike | None
    :param vbscript: The path to the VBScript used to convert *.xlsx*/*.xls* files to *.csv*;
        when ``vbscript=None``, the default script is used.
    :type vbscript: str | os.PathLike | None
    :param as_str: Whether to return the CSV path as a string. If ``False``, returns a
        ``pathlib.Path`` object. Defaults to ``False``.
    :type as_str: bool
    :return: A tuple containing the VBScript path and the CSV file path.
    :rtype: tuple[str, pathlib.Path | str]
    """

    if vbscript is None:
        vbscript_ = str(importlib.resources.files(__package__).joinpath("../data/xlsx2csv.vbs"))
    else:
        vbscript_ = os.fspath(copy.copy(vbscript))

    if path_to_csv is None:
        temp_file = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
        csv_pathname = pathlib.Path(temp_file.name)
        temp_file.close()  # Close OS handle immediately to avoid resource leak warnings on GC
    elif path_to_csv == "":
        csv_pathname = pathlib.Path(path_to_xlsx).with_suffix(".csv")
    else:
        csv_pathname = pathlib.Path(copy.copy(path_to_csv))

    if as_str:
        csv_pathname = os.fspath(csv_pathname)

    return vbscript_, csv_pathname


def _xlsx_to_csv(xlsx_pathname, csv_pathname, sheet_name='1', vbscript=None):
    """
    Convert a `Microsoft Excel <https://en.wikipedia.org/wiki/Microsoft_Excel>`_ spreadsheet
    (*.xlsx*/*.xls*) to a `CSV <https://en.wikipedia.org/wiki/Comma-separated_values>`_ file
    using `VBScript <https://en.wikipedia.org/wiki/VBScript>`_.

    Reference: https://stackoverflow.com/questions/1858195/.

    :param xlsx_pathname: The path to the `Microsoft Excel`_ spreadsheet (.xlsx or .xls format).
    :type xlsx_pathname: str | os.PathLike
    :param csv_pathname: The path to the CSV file.
    :type csv_pathname: str | os.PathLike
    :param sheet_name: The name of the worksheet to convert in the `Microsoft Excel`_ file;
        defaults to ``'1'``.
    :type sheet_name: str | int
    :param vbscript: The path to the VBScript used to convert Excel spreadsheets to CSV files;
        if ``None`` (default), the default script is used.
    :type vbscript: str | os.PathLike | None
    :return: The result code from running the VBScript.
    :rtype: int

    .. _`Microsoft Excel`: https://en.wikipedia.org/wiki/Microsoft_Excel
    .. _`CSV`: https://en.wikipedia.org/wiki/Comma-separated_values
    """

    command_args = [
        "cscript.exe", "//Nologo", os.fspath(vbscript), os.fspath(xlsx_pathname),
        os.fspath(csv_pathname), str(sheet_name) if isinstance(sheet_name, int) else sheet_name
    ]
    if os.name == 'posix':
        command_args = ["wine"] + command_args

    rslt = subprocess.run(command_args, check=True)  # nosec
    ret_code = rslt.returncode

    return ret_code


def _xlsx_to_csv_sheet_options(sheet_name):
    try:
        sheet_id = int(sheet_name)
    except (TypeError, ValueError):
        if isinstance(sheet_name, str) and sheet_name:
            return None, sheet_name
        raise ValueError("sheet_name must be a positive index or non-empty name")

    if sheet_id < 1:
        raise ValueError("sheet_name must be a positive 1-based worksheet index")

    return sheet_id, None


def _xlsx_to_csv_using_vbscript(path_to_xlsx, path_to_csv, if_exists, vbscript, sheet_name,
                                ret_null, verbose, as_str):
    vbscript_, csv_pathname = _xlsx_to_csv_prep(
        path_to_xlsx=path_to_xlsx, path_to_csv=path_to_csv, vbscript=vbscript, as_str=as_str)

    if os.path.exists(csv_pathname):
        if if_exists == 'replace':
            os.remove(csv_pathname)
        if if_exists == 'pass':
            if verbose:
                print("Canceled.")
            return csv_pathname

    ret_code = _xlsx_to_csv(
        xlsx_pathname=path_to_xlsx,
        csv_pathname=csv_pathname,
        sheet_name=sheet_name,
        vbscript=vbscript_
    )

    if verbose:
        print("Done." if ret_code == 0 else "Failed.")

    if not ret_null and ret_code == 0:
        return csv_pathname
    return None


def _xlsx_to_csv_using_xlsx2csv(path_to_xlsx, path_to_csv, if_exists, sheet_name, ret_null,
                                verbose, as_str, kwargs):
    xlsx2csv = _check_dependencies('xlsx2csv')
    _, csv_pathname = _xlsx_to_csv_prep(
        path_to_xlsx=path_to_xlsx, path_to_csv=path_to_csv, as_str=False)

    if os.path.exists(csv_pathname):
        if if_exists == 'replace':
            os.remove(csv_pathname)
        elif if_exists == 'pass':
            if verbose:
                print("Canceled.")
            return os.fspath(csv_pathname) if as_str else csv_pathname

    kwargs.update({'xlsxfile': os.fspath(path_to_xlsx)})
    converter = xlsx2csv.Xlsx2csv(**kwargs)
    sheet_id, sheet_name_ = _xlsx_to_csv_sheet_options(sheet_name)
    converter.convert(os.fspath(csv_pathname), sheetid=sheet_id or 1, sheetname=sheet_name_)

    if verbose:
        print("Done.")

    if not ret_null:
        return os.fspath(csv_pathname) if as_str else csv_pathname
    return None


def xlsx_to_csv(path_to_xlsx, path_to_csv=None, engine=None, if_exists='replace', vbscript=None,
                sheet_name='1', ret_null=False, verbose=False, raise_error=False, as_str=False,
                **kwargs):
    # noinspection PyUnresolvedReferences
    """
    Convert a `Microsoft Excel`_ spreadsheet to a `CSV`_ file.

    See also [`STORE-XTC-1 <https://stackoverflow.com/questions/1858195/>`_].

    :param path_to_xlsx: The path of the Microsoft Excel spreadsheet (in *.xlsx* format).
    :type path_to_xlsx: str | os.PathLike
    :param path_to_csv: The path of the CSV file:

        - When ``path_to_csv=None`` (default), a temporary file is generated
          using `tempfile.NamedTemporaryFile()`_.
        - When ``path_to_csv=""``, the CSV file is generated in the same directory as the source
          Microsoft Excel spreadsheet.
        - Otherwise, it specifies a specific path.

    :type path_to_csv: str | os.PathLike | None
    :param engine: The engine used for converting an Excel spreadsheet to CSV:

        - When ``engine=None`` (default), ``'vbscript'`` is selected on Windows and
          ``'xlsx2csv'`` on POSIX systems.
        - When ``engine='vbscript'``, the bundled `VBScript`_ is used. It requires Excel automation;
          on POSIX, a configured Wine and Excel environment is also required.
        - When ``engine='xlsx2csv'``, the function relies on the portable `xlsx2csv`_ package and
          supports *.xlsx* files. Install it with ``pip install xlsx2csv`` if it is not available.

    :type engine: str | None
    :param if_exists: The action to take if the target CSV file exists; defaults to ``'replace'``.
    :type if_exists: str
    :param vbscript: The path of the VBScript used for converting *.xlsx*/*.xls* to *.csv*;
        defaults to ``None``.
    :type vbscript: str | os.PathLike | None
    :param sheet_name: The target worksheet. For ``'vbscript'``, provide its 1-based worksheet
        number (as a string or integer); for ``'xlsx2csv'``, provide either its 1-based number or
        its name. Defaults to ``'1'``.
    :type sheet_name: str | int
    :param ret_null: Whether to return ``None`` after conversion instead of the generated CSV path.
        Defaults to ``False``.
    :type ret_null: bool
    :param verbose: Whether to print relevant information to the console; defaults to ``False``.
    :type verbose: bool | int
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :param as_str: Whether to return the CSV path as a string. If ``False``, returns a
        ``pathlib.Path`` object. Defaults to ``False``.
    :type as_str: bool
    :param kwargs: [Optional] Additional parameters for the function `xlsx2csv.Xlsx2csv()`_
        (if ``engine='xlsx2csv'``).
    :return: The path of the generated CSV file, or ``None`` if conversion fails or
        ``ret_null=True``.
    :rtype: pathlib.Path | str | None

    .. _`Microsoft Excel`:
        https://en.wikipedia.org/wiki/Microsoft_Excel
    .. _`CSV`:
        https://en.wikipedia.org/wiki/Comma-separated_values
    .. _`VBScript`:
        https://en.wikipedia.org/wiki/VBScript
    .. _`tempfile.NamedTemporaryFile()`:
        https://docs.python.org/3/library/tempfile.html#tempfile.NamedTemporaryFile
    .. _`xlsx2csv`:
        https://github.com/dilshod/xlsx2csv
    .. _`xlsx2csv.Xlsx2csv()`:
        https://github.com/dilshod/xlsx2csv/blob/master/xlsx2csv.py#L180

    **Examples**::

        >>> from pyhelpers.store import xlsx_to_csv, load_csv, save_spreadsheet
        >>> from pyhelpers.dirs import cd, delete_dir
        >>> from pyhelpers._cache import example_dataframe

        >>> # Set the output directory for the example.
        >>> example_output_dir = cd("pyhelpers_tutorial", "data")
        >>> path_to_test_xlsx = cd(example_output_dir, "dat.xlsx")
        >>> save_spreadsheet(example_dataframe(), path_to_test_xlsx, index=True, verbose=True)
        Saving "dat.xlsx" to "pyhelpers_tutorial/data/" ... Done.

        >>> path_to_temp_csv = xlsx_to_csv(path_to_test_xlsx, verbose=True)
        Converting "pyhelpers_tutorial/data/dat.xlsx" to a (temporary) CSV file ... Done.

        >>> path_to_temp_csv.is_file()
        True

        >>> data = load_csv(path_to_temp_csv, index_col=0)
        >>> data
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> # Use `xlsx2csv`, which can also select a worksheet by name.
        >>> temp_csv_path = xlsx_to_csv(
        ...     path_to_test_xlsx, engine='xlsx2csv', sheet_name='Sheet1', verbose=True
        ... )
        Converting "pyhelpers_tutorial/data/dat.xlsx" to a (temporary) CSV file ... Done.

        >>> data_ = load_csv(temp_csv_path, index_col=0)
        >>> data_
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> data.astype('float16').equals(data_.astype('float16'))
        True

        >>> # Remove the temporary CSV file.
        >>> temp_csv_path.unlink()
        >>> # Remove the first temporary CSV file.
        >>> path_to_temp_csv.unlink()
        >>> # Remove the generated tutorial directory.
        >>> delete_dir(example_output_dir.parent, confirmation_required=False, verbose=True)
        Deleting "pyhelpers_tutorial/" ... Done.
    """

    if engine is None:
        engine = 'xlsx2csv' if os.name == 'posix' else 'vbscript'

    if verbose:
        rel_path = _get_relative_path(path_to_xlsx)
        print(f'Converting {_format_display_path(rel_path)} to a (temporary) CSV file', end=" ... ")

    try:
        if engine == 'vbscript':
            return _xlsx_to_csv_using_vbscript(
                path_to_xlsx=path_to_xlsx,
                path_to_csv=path_to_csv,
                if_exists=if_exists,
                vbscript=vbscript,
                sheet_name=sheet_name,
                ret_null=ret_null,
                verbose=verbose,
                as_str=as_str
            )

        if engine == 'xlsx2csv':
            return _xlsx_to_csv_using_xlsx2csv(
                path_to_xlsx=path_to_xlsx,
                path_to_csv=path_to_csv,
                if_exists=if_exists,
                sheet_name=sheet_name,
                ret_null=ret_null,
                verbose=verbose,
                as_str=as_str,
                kwargs=kwargs
            )

    except Exception as e:
        _print_failure_message(e, "Failed.", verbose=verbose, raise_error=raise_error)
