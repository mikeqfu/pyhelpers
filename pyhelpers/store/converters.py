"""
Utilities for file extraction and format conversion

The functions and classes of this module take data objects and perform various operations,
including compression and conversion.
"""

import copy
import importlib.resources
import io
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
          **kwargs):
    # noinspection shadowing-names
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
    :type output_dir: str | pathlib.Path | None
    :param return_output_dir: Whether to return the path to the output directory.
        Defaults to ``False``.
    :type return_output_dir: bool
    :param verbose: Whether to print relevant information to the console. Defaults to ``False``.
    :type verbose: bool | int
    :param raise_error: Whether to raise an exception on failure. Defaults to ``False``.
    :type raise_error: bool
    :param kwargs: [Optional] Additional parameters for the method `zipfile.ZipFile.extractall()`_.

    .. _`zipfile.ZipFile.extractall()`:
        https://docs.python.org/3/library/zipfile.html#zipfile.ZipFile.extractall

    **Examples**::

        >>> from pyhelpers.store import unzip
        >>> from pyhelpers.dirs import cd, delete_dir

        >>> zip_file_path = cd("tests/data", "dat.zip")
        >>> unzip(zip_file_path, verbose=True)
        Extracting "tests/data/dat.zip" to "tests/data/dat/" ... Done.

        >>> output_dir_1 = cd("tests/data", "dat")
        >>> out_file_pathname = cd(output_dir_1, "zipped.txt")
        >>> with open(out_file_pathname) as f:
        ...     print(f.read())
        test

        >>> output_dir_2 = cd("tests/data", "dat_alt")
        >>> unzip(zip_file_path, output_dir=output_dir_2, verbose=True)
        Extracting "tests/data/dat.zip" to "tests/data/dat_alt/" ... Done.
        >>> out_file_pathname = cd(output_dir_2, "zipped.txt")
        >>> with open(out_file_pathname) as f:
        ...     print(f.read())
        test

        >>> # Delete the directories "tests/data/dat/" and "tests/data/dat_alt/"
        >>> delete_dir([output_dir_1, output_dir_2], verbose=True)
        Confirm deletion of the following directories:
          "tests/data/dat/" (Not empty)
          "tests/data/dat_alt/" (Not empty)
        ? [No]|Yes: yes
        Deleting:
          "tests/data/dat/" ... Done.
          "tests/data/dat_alt/" ... Done.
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
            return output_dir_

    except Exception as e:
        _print_failure_message(e=e, prefix="Failed.", verbose=verbose, raise_error=raise_error)


def seven_zip(zip_file_path, output_dir=None, mode='aoa', return_output_dir=False, verbose=False,
              raise_error=False, seven_zip_exe=None):
    # noinspection PyShadowingNames
    """
    Extract data from a compressed file using `7-Zip <https://www.7-zip.org/>`_.

    This function extracts contents from supported compressed archives using the 7-Zip
    executable. If no output directory is specified, an extraction directory named
    after the archive is generated automatically.

    :param zip_file_path: Path where the compressed file is saved.
    :type zip_file_path: str | pathlib.Path | os.PathLike
    :param output_dir: Directory where extracted data will be saved. Defaults to ``None``.
    :type output_dir: str | pathlib.Path | None
    :param mode: Extraction mode flag passed to 7-Zip. Defaults to ``'aoa'``.
    :type mode: str
    :param return_output_dir: Whether to return the path to the output directory. Defaults to ``False``.
    :type return_output_dir: bool
    :param verbose: Whether to print relevant information to the console. Defaults to ``False``.
    :type verbose: bool | int
    :param raise_error: Whether to raise an exception on failure. Defaults to ``False``.
    :type raise_error: bool
    :param seven_zip_exe: Path to the 7-Zip executable (e.g. "*7z.exe*"). Defaults to ``None``.
    :type seven_zip_exe: str | pathlib.Path | None
    :param seven_zip_exe: The path to the executable "*7z.exe*";
        If ``seven_zip_exe=None`` (default), the default installation path will be used, e.g.
        "*C:\\\\Program Files\\\\7-Zip\\\\7z.exe*" (on Windows).
    :type seven_zip_exe: str | None

    **Examples**::

        >>> from pyhelpers.store import seven_zip
        >>> from pyhelpers.dirs import cd, delete_dir

        >>> zip_file_path = cd("tests", "data", "dat.zip")
        >>> seven_zip(zip_file_path, verbose=True)
        7-Zip 26.01 (x64) : Copyright (c) 1999-2026 Igor Pavlov : 2026-04-27
        Scanning the drive for archives:
        1 file, 158 bytes (1 KiB)
        Extracting archive: .\\tests\\data\\dat.zip
        --
        Path = .\\tests\\data\\dat.zip
        Type = zip
        Physical Size = 158
        Everything is Ok
        Size:       4
        Compressed: 158
        Done.

        >>> output_dir_1 = cd("tests/data", "dat")
        >>> out_file_path = cd(output_dir_1, "zipped.txt")
        >>> with open(out_file_path) as f:
        ...     print(f.read())
        test

        >>> output_dir_2 = cd("tests", "data", "dat_alt")
        >>> seven_zip(zip_file_path, output_dir=output_dir_2, verbose=True)
        >>> out_file_path = cd("tests/data/dat_alt", "zipped.txt")
        >>> with open(out_file_path) as f:
        ...     print(f.read())
        test

        >>> # Extract a .7z file
        >>> zip_file_path = cd("tests", "data", "dat.7z")
        >>> seven_zip(zip_file_path, output_dir=output_dir_2)
        >>> out_file_path = cd("tests/data/dat", "zipped.txt")
        >>> with open(out_file_path) as f:
        ...     print(f.read())
        test

        >>> # Delete the directories "tests/data/dat/" and "tests/data/dat_alt/"
        >>> delete_dir([output_dir_1, output_dir_2], verbose=True)
        Confirm deletion of the following directories:
          "tests/data/dat/" (Not empty)
          "tests/data/dat_alt/" (Not empty)
        ? [No]|Yes: yes
        Deleting:
          "tests/data/dat/" ... Done.
          "tests/data/dat_alt/" ... Done.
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
                return output_dir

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
        >>> from pyhelpers.dirs import cd

        >>> dat_dir = cd("tests", "documents")
        >>> path_to_md_file = cd(dat_dir, "readme.md")
        >>> path_to_rst_file = cd(dat_dir, "readme.rst")

        >>> markdown_to_rst(path_to_md_file, path_to_rst_file, verbose=True)
        Converting "tests/documents/readme.md" to "tests/documents/readme.rst" ... Done.

        >>> markdown_to_rst(path_to_md_file, path_to_rst_file, engine='pypandoc', verbose=True)
        Updating "readme.rst" in "tests/documents/" ... Done.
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
        _print_failure_message(e=e, prefix="Error:", verbose=verbose, raise_error=raise_error)


def _xlsx_to_csv_prep(path_to_xlsx, path_to_csv=None, vbscript=None):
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
    :type vbscript: str | None
    :return: A tuple containing the VBScript path and the CSV file path.
    :rtype: tuple[str, str]
    """

    if vbscript is None:
        vbscript_ = str(importlib.resources.files(__package__).joinpath("../data/xlsx2csv.vbs"))
    else:
        vbscript_ = copy.copy(vbscript)

    if path_to_csv is None:
        temp_file = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
        csv_pathname = temp_file.name
        temp_file.close()  # Close OS handle immediately to avoid resource leak warnings on GC
    elif path_to_csv == "":
        csv_pathname = str(path_to_xlsx).replace(".xlsx", ".csv")
    else:
        csv_pathname = copy.copy(path_to_csv)

    return vbscript_, csv_pathname


def _xlsx_to_csv(xlsx_pathname, csv_pathname, sheet_name='1', vbscript=None):
    """
    Convert a `Microsoft Excel <https://en.wikipedia.org/wiki/Microsoft_Excel>`_ spreadsheet
    (*.xlsx*/*.xls*) to a `CSV <https://en.wikipedia.org/wiki/Comma-separated_values>`_ file
    using `VBScript <https://en.wikipedia.org/wiki/VBScript>`_.

    Reference: https://stackoverflow.com/questions/1858195/.

    :param xlsx_pathname: The path to the `Microsoft Excel`_ spreadsheet (.xlsx or .xls format).
    :type xlsx_pathname: str
    :param csv_pathname: The path to the CSV file.
    :type csv_pathname: str | None
    :param sheet_name: The name of the worksheet to convert in the `Microsoft Excel`_ file;
        defaults to ``'1'``.
    :type sheet_name: str
    :param vbscript: The path to the VBScript used to convert Excel spreadsheets to CSV files;
        if ``None`` (default), the default script is used.
    :type vbscript: str | None
    :return: The result code from running the VBScript.
    :rtype: int

    .. _`Microsoft Excel`: https://en.wikipedia.org/wiki/Microsoft_Excel
    .. _`CSV`: https://en.wikipedia.org/wiki/Comma-separated_values
    """

    command_args = ["cscript.exe", "//Nologo", vbscript, xlsx_pathname, csv_pathname, sheet_name]
    if os.name == 'posix':
        command_args = ["wine"] + command_args

    rslt = subprocess.run(command_args, check=True)  # nosec
    ret_code = rslt.returncode

    return ret_code


def xlsx_to_csv(path_to_xlsx, path_to_csv=None, engine=None, if_exists='replace', vbscript=None,
                sheet_name='1', ret_null=False, verbose=False, raise_error=False, **kwargs):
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
    :param engine: The engine used for converting *.xlsx*/*.xls* to .csv:

        - When ``engine=None`` (default), a `VBScript`_ (Visual Basic Script) is used.
        - When ``engine='xlsx2csv'``, the function relies on `xlsx2csv`_.

    :type engine: str | None
    :param if_exists: The action to take if the target CSV file exists; defaults to ``'replace'``.
    :type if_exists: str
    :param vbscript: The path of the VBScript used for converting *.xlsx*/*.xls* to *.csv*;
        defaults to ``None``.
    :type vbscript: str | None
    :param sheet_name: The name of the target worksheet in the given Excel file;
        defaults to ``'1'``.
    :type sheet_name: str
    :param ret_null: Whether to return a value depending on the specified ``engine``;
        defaults to ``False``.
    :type ret_null: bool
    :param verbose: Whether to print relevant information to the console; defaults to ``False``.
    :type verbose: bool | int
    :param raise_error: Whether to raise the provided exception;
        if ``raise_error=False`` (default), the error will be suppressed.
    :param kwargs: [Optional] Additional parameters for the function `xlsx2csv.Xlsx2csv()`_
        (if ``engine='xlsx2csv'``).
    :return: The path of the generated CSV file or ``None`` when ``engine=None``;
        an `io.StringIO()`_ buffer when ``engine='xlsx2csv'``.
    :rtype: str | _io.StringIO | None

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
    .. _`io.StringIO()`:
        https://docs.python.org/3/library/io.html#io.StringIO

    **Examples**::

        >>> from pyhelpers.store import xlsx_to_csv, load_csv
        >>> from pyhelpers.dirs import cd
        >>> import os

        >>> path_to_test_xlsx = cd("tests", "data", "dat.xlsx")
        >>> path_to_temp_csv = xlsx_to_csv(path_to_test_xlsx, verbose=True)
        Converting "tests/data/dat.xlsx" to a (temporary) CSV file ... Done.

        >>> os.path.isfile(path_to_temp_csv)
        True

        >>> data = load_csv(path_to_temp_csv, index_col=0)
        >>> data
                     Longitude    Latitude
        City
        London      -0.1276474  51.5073219
        Birmingham  -1.9026911  52.4796992
        Manchester  -2.2451148  53.4794892
        Leeds       -1.5437941  53.7974185

        >>> # Set `engine='xlsx2csv'`
        >>> temp_csv_buffer = xlsx_to_csv(path_to_test_xlsx, engine='xlsx2csv', verbose=True)
        Converting "tests/data/dat.xlsx" to a (temporary) CSV file ... Done.

        >>> # import pandas as pd; data_ = pandas.read_csv(io_buffer, index_col=0)
        >>> data_ = load_csv(temp_csv_buffer, index_col=0)
        >>> data_
                    Longitude   Latitude
        City
        London      -0.127647  51.507322
        Birmingham  -1.902691  52.479699
        Manchester  -2.245115  53.479489
        Leeds       -1.543794  53.797418

        >>> data.astype('float16').equals(data_.astype('float16'))
        True

        >>> # Remove the temporary CSV file
        >>> os.remove(path_to_temp_csv)
    """

    if verbose:
        rel_path = _get_relative_path(path_to_xlsx)
        print(f'Converting {_format_display_path(rel_path)} to a (temporary) CSV file', end=" ... ")

    try:
        if engine is None:
            vbscript_, csv_pathname = _xlsx_to_csv_prep(
                path_to_xlsx=path_to_xlsx, path_to_csv=path_to_csv, vbscript=vbscript)

            if os.path.exists(csv_pathname):
                if if_exists == 'replace':
                    os.remove(csv_pathname)
                elif if_exists == 'pass':
                    if verbose:
                        print("Canceled.")
                    return csv_pathname

            ret_code = _xlsx_to_csv(
                xlsx_pathname=path_to_xlsx, csv_pathname=csv_pathname, sheet_name=sheet_name,
                vbscript=vbscript_)

            if verbose:
                print("Done." if ret_code == 0 else "Failed.")

            if not ret_null and ret_code == 0:
                return csv_pathname

        elif engine == 'xlsx2csv':
            xlsx2csv = _check_dependencies('xlsx2csv')

            buffer = io.StringIO()

            kwargs.update({'xlsxfile': path_to_xlsx})
            xlsx2csv.Xlsx2csv(**kwargs).convert(buffer)
            buffer.seek(0)

            if verbose:
                print("Done.")

            return buffer

    except Exception as e:
        _print_failure_message(e=e, prefix="Failed.", verbose=verbose, raise_error=raise_error)
