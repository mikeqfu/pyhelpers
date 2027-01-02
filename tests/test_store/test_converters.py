"""
Tests the :mod:`~pyhelpers.store.converters` submodule.
"""

import os
import shutil
import subprocess
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from pyhelpers._cache import _format_display_path, _get_relative_path, _normalize_path, \
    example_dataframe
from pyhelpers.store.converters import _xlsx_to_csv, markdown_to_rst, seven_zip, unzip, xlsx_to_csv
from pyhelpers.store.loaders import load_csv
from tests.conftest import requires_pandoc


def test_unzip(tmp_path, capfd):
    path_to_zip_file = tmp_path / "dat.zip"
    with zipfile.ZipFile(path_to_zip_file, mode='w') as archive:
        archive.writestr("zipped.txt", "test")

    output_dir = tmp_path / "extracted"
    unzip(zip_file_path=path_to_zip_file, output_dir=output_dir, verbose=True)
    out, _ = capfd.readouterr()
    assert f'Extracting {_format_display_path(_get_relative_path(path_to_zip_file))}' in out
    assert f' to "{_normalize_path(output_dir)}' in out and "Done." in out
    assert (output_dir / "zipped.txt").read_text(encoding='utf-8') == "test"

    invalid_zip = tmp_path / "invalid.zip"
    invalid_zip.write_text("not a zip archive", encoding='utf-8')
    with pytest.raises(zipfile.BadZipFile):
        unzip(invalid_zip, raise_error=True)


@pytest.mark.parametrize(('as_str', 'expected_type'), [(None, Path), (False, Path), (True, str)])
def test_unzip_return_output_dir_type(tmp_path, as_str, expected_type):
    path_to_zip_file = tmp_path / "dat.zip"
    with zipfile.ZipFile(path_to_zip_file, mode='w') as archive:
        archive.writestr("zipped.txt", "test")

    kwargs = {} if as_str is None else {'as_str': as_str}
    output_dir = unzip(path_to_zip_file, return_output_dir=True, **kwargs)

    assert isinstance(output_dir, expected_type)
    assert Path(output_dir, "zipped.txt").read_text(encoding='utf-8') == "test"


@pytest.mark.parametrize('file_ext', [".zip", ".7z"])
@pytest.mark.parametrize('verbose', [True, False])
@pytest.mark.parametrize(('as_str', 'expected_type'), [(None, Path), (False, Path), (True, str)])
def test_seven_zip(file_ext, tmp_path, verbose, as_str, expected_type, capfd):
    seven_zip_exe = shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"
    if not os.path.isfile(seven_zip_exe):
        pytest.skip("7-Zip executable is not installed")

    source_dir = tmp_path / "source"
    source_dir.mkdir()
    (source_dir / "zipped.txt").write_text("test", encoding='utf-8')
    path_to_archive = tmp_path / f"dat{file_ext}"

    if file_ext == ".zip":
        with zipfile.ZipFile(path_to_archive, mode='w') as archive:
            archive.write(source_dir / "zipped.txt", arcname="zipped.txt")
    else:
        subprocess.run(
            [seven_zip_exe, "a", str(path_to_archive), "zipped.txt"],
            cwd=source_dir,
            check=True,
            capture_output=True,
            text=True,
        )

    output_dir = tmp_path / "extracted"
    kwargs = {} if as_str is None else {'as_str': as_str}
    returned_output_dir = seven_zip(
        zip_file_path=path_to_archive,
        output_dir=output_dir,
        return_output_dir=True,
        verbose=verbose,
        seven_zip_exe=seven_zip_exe,
        **kwargs,
    )
    assert isinstance(returned_output_dir, expected_type)
    assert returned_output_dir == (str(output_dir) if as_str else output_dir)
    out, _ = capfd.readouterr()
    if verbose:
        assert "Everything is Ok" in out and "Done." in out
    assert (output_dir / "zipped.txt").read_text(encoding='utf-8') == "test"

    with pytest.raises(FileNotFoundError) as exc_info:
        seven_zip(path_to_archive, output_dir, raise_error=True, seven_zip_exe='one_zip.exe')
    assert '"7-Zip" (https://www.7-zip.org/) is required' in str(exc_info.value)


def test_seven_zip_mocked(tmp_path, mocker):
    path_to_archive = tmp_path / "archive.zip"
    output_dir = tmp_path / "archive"
    mock_find = mocker.patch(
        'pyhelpers.store.converters._find_file_path', return_value=(True, "7z")
    )
    mock_run = mocker.patch(
        'pyhelpers.store.converters.subprocess.run',
        return_value=subprocess.CompletedProcess(args=[], returncode=0),
    )

    returned_path = seven_zip(path_to_archive, return_output_dir=True)

    assert returned_path == output_dir
    assert mock_run.call_args.args[0] == [
        "7z", "x", str(path_to_archive), f"-o{output_dir}", "-aoa", "-bso0", "-bsp0"
    ]
    assert seven_zip(path_to_archive) is None

    mock_run.side_effect = RuntimeError("7-Zip failed")
    with pytest.raises(RuntimeError, match="7-Zip failed"):
        seven_zip(path_to_archive, raise_error=True)
    mock_run.side_effect = None

    mock_find.return_value = (False, None)
    assert seven_zip(path_to_archive) is None
    with pytest.raises(FileNotFoundError, match="7-Zip"):
        seven_zip(path_to_archive, raise_error=True)


@requires_pandoc
@pytest.mark.parametrize('engine', [None, 'pypandoc'])
def test_markdown_to_rst(engine, tmp_path, capfd):
    """
    Test :func:`~pyhelpers.store.markdown_to_rst`.

    :param engine: Conversion engine to test (``None`` for CLI Pandoc, ``'pypandoc'`` for module).
    :type engine: str | None
    :param tmp_path: Temporary directory fixture provided by pytest.
    :type tmp_path: pathlib.Path
    :param capfd: Capture fixture for stdout and stderr streams.
    :type capfd: pytest.CaptureFixture[str]
    """

    md_filename, rst_filename = "readme.md", "readme.rst"

    path_to_md_file = tmp_path / md_filename
    path_to_rst_file = tmp_path / rst_filename

    # Create dummy document files directly in the temporary test directory
    path_to_md_file.write_text(
        "# Sample Title\n\nSample paragraph text.\n",
        encoding="utf-8"
    )
    path_to_rst_file.write_text(
        "Sample Title\n============\n\nSample paragraph text.\n",
        encoding="utf-8"
    )

    out_path = _get_relative_path(str(tmp_path))
    display_path = _format_display_path(out_path)

    # Forward conversion: Markdown to rst
    markdown_to_rst(path_to_md_file, path_to_rst_file, engine=engine, verbose=True)
    out, _ = capfd.readouterr()
    assert f'Updating "{rst_filename}" in {display_path} ... Done.' in out

    # Reverse conversion: rst to Markdown
    markdown_to_rst(
        path_to_md_file,
        path_to_rst_file,
        engine=engine,
        verbose=True,
        reverse=True,
    )
    out, _ = capfd.readouterr()
    assert f'Updating "{md_filename}" in {display_path} ... Done.' in out

    # Verify invalid executable handling when engine=None
    invalid_exe = "test_pandoc.exe"
    markdown_to_rst(
        path_to_md_file,
        path_to_rst_file,
        verbose=True,
        pandoc_exe=invalid_exe,
    )
    out, _ = capfd.readouterr()
    assert "Failed." in out
    assert '"Pandoc" (https://pandoc.org/) is required to proceed' in out


def test_markdown_to_rst_failure(tmp_path, capfd, mocker):
    path_to_md_file = tmp_path / "readme.md"
    path_to_md_file.write_text("# Example", encoding="utf-8")
    path_to_rst_file = tmp_path / "readme.rst"
    mocker.patch('pyhelpers.store.converters._find_file_path', return_value=(False, None))
    mock_convert = mocker.patch(
        'pyhelpers.store.converters._markdown_to_rst_by_pypandoc', return_value=-2
    )

    markdown_to_rst(path_to_md_file, path_to_rst_file, engine='pypandoc', verbose=True)
    out, _ = capfd.readouterr()
    assert "Converting" in out and "Failed." in out
    mock_convert.assert_called_once()

    mock_convert.side_effect = RuntimeError("conversion failed")
    with pytest.raises(RuntimeError, match="conversion failed"):
        markdown_to_rst(
            path_to_md_file, path_to_rst_file, engine='pypandoc', raise_error=True
        )

    mock_convert.side_effect = None
    mock_convert.return_value = 0
    markdown_to_rst(path_to_md_file, path_to_rst_file, engine='pypandoc')


def test_markdown_to_rst_pypandoc_extra_args(tmp_path, mocker):
    path_to_md_file = tmp_path / "readme.md"
    path_to_md_file.write_text("# Example", encoding="utf-8")
    path_to_rst_file = tmp_path / "readme.rst"
    mocker.patch('pyhelpers.store.converters._find_file_path', return_value=(False, None))
    mock_pandoc = mocker.Mock()
    mock_pandoc.convert_file.return_value = ""
    mocker.patch('pyhelpers.store.converters._check_dependencies', return_value=mock_pandoc)
    extra_args = ["--standalone"]

    markdown_to_rst(
        path_to_md_file, path_to_rst_file, engine='pypandoc', extra_args=extra_args
    )

    extra_args = mock_pandoc.convert_file.call_args.kwargs['extra_args']
    assert extra_args[0] == "--standalone"
    assert "--wrap=preserve" in extra_args[-1]


@pytest.mark.parametrize('engine', [
    pytest.param(
        None,
        marks=pytest.mark.skipif(
            os.name != 'nt' and shutil.which('wine') is None,
            reason="VBScript engine requires Windows or wine"
        )
    ),
    'xlsx2csv'
])
@pytest.mark.parametrize('header', [0, None])
def test_xlsx_to_csv(store_data_dir, engine, header, capfd, tmp_path):
    """
    Integration test verifying end-to-end conversion and DataFrame equality.

    :param store_data_dir: Pytest fixture providing access to generated test files.
    :type store_data_dir: pathlib.Path
    :param engine: Conversion engine to test, either ``'xlsx2csv'`` or ``None``.
    :type engine: str | None
    :param header: Row number to use as column names, or ``None``.
    :type header: int | None
    :param capfd: Pytest fixture capturing standard stdout and stderr streams.
    :type capfd: _pytest.capture.CaptureFixture
    :param tmp_path: Pytest fixture providing a temporary directory path.
    :type tmp_path: pathlib.Path
    :return: ``None``
    :rtype: None
    """

    test_xlsx_path_ = store_data_dir / "dat.xlsx"

    with pytest.raises(Exception):
        _ = xlsx_to_csv(
            test_xlsx_path_ / "123",
            engine=engine,
            sheet_name=None,
            raise_error=True
        )

    temp_csv = xlsx_to_csv(test_xlsx_path_, engine=engine, verbose=True)
    out, _ = capfd.readouterr()
    assert out.startswith("Converting") and "Done." in out

    if engine is None:
        temp_csv_ = xlsx_to_csv(
            test_xlsx_path_, temp_csv, if_exists='replace', engine=engine, verbose=True
        )
        out, _ = capfd.readouterr()
        assert out.startswith("Converting") and "Done." in out
        assert temp_csv_ == temp_csv

        _ = xlsx_to_csv(test_xlsx_path_, "", if_exists='pass', engine=engine, verbose=True)
        out, _ = capfd.readouterr()
        assert out.startswith("Converting") and "Canceled." in out

    data: pd.DataFrame = load_csv(temp_csv, index_col=0, header=header)

    if header is None:
        data.columns = data.iloc[0]
        data = data[1:]
        data.index.name = data.columns.name
        data.columns.name = None

    assert data.astype(float).round(4).equals(example_dataframe().astype(float).round(4))

    if engine == 'xlsx2csv' and header == 0:
        xlsx_path = tmp_path / "workbook.xlsx"
        first_sheet = pd.DataFrame({"value": [1]})
        second_sheet = pd.DataFrame({"value": [2]})
        with pd.ExcelWriter(xlsx_path) as writer:
            first_sheet.to_excel(writer, sheet_name="First", index=False)
            second_sheet.to_excel(writer, sheet_name="Second", index=False)

        csv_path = tmp_path / "selected.csv"
        returned_path = xlsx_to_csv(
            xlsx_path, csv_path, engine='xlsx2csv', sheet_name="Second"
        )
        assert returned_path == csv_path
        assert isinstance(returned_path, Path)
        pd.testing.assert_frame_equal(load_csv(csv_path), second_sheet)

        assert xlsx_to_csv(
            xlsx_path, csv_path, engine='xlsx2csv', sheet_name="Second", if_exists='replace'
        ) == csv_path
        pd.testing.assert_frame_equal(load_csv(csv_path), second_sheet)
        assert xlsx_to_csv(
            xlsx_path, csv_path, engine='xlsx2csv', sheet_name="First", if_exists='pass',
            verbose=True
        ) == csv_path
        out, _ = capfd.readouterr()
        assert "Canceled." in out
        pd.testing.assert_frame_equal(load_csv(csv_path), second_sheet)

        assert xlsx_to_csv(
            xlsx_path, csv_path, engine='xlsx2csv', sheet_name="First", if_exists='pass'
        ) == csv_path
        out, _ = capfd.readouterr()
        assert not out
        pd.testing.assert_frame_equal(load_csv(csv_path), second_sheet)

        string_path = tmp_path / "first.csv"
        returned_string_path = xlsx_to_csv(
            xlsx_path, string_path, engine='xlsx2csv', sheet_name=1, as_str=True
        )
        assert returned_string_path == str(string_path)
        assert isinstance(returned_string_path, str)
        pd.testing.assert_frame_equal(load_csv(string_path), first_sheet)

        assert xlsx_to_csv(
            xlsx_path, string_path, engine='xlsx2csv', ret_null=True
        ) is None
        with pytest.raises(ValueError, match="positive 1-based"):
            xlsx_to_csv(xlsx_path, engine='xlsx2csv', sheet_name=0, raise_error=True)
        with pytest.raises(ValueError, match="positive index or non-empty name"):
            xlsx_to_csv(xlsx_path, engine='xlsx2csv', sheet_name=None, raise_error=True)
        with pytest.raises(ValueError, match="positive index or non-empty name"):
            xlsx_to_csv(xlsx_path, engine='xlsx2csv', sheet_name="", raise_error=True)

    if engine is None:
        os.remove(temp_csv)


def test_xlsx_to_csv_uses_xlsx2csv_by_default_on_posix(tmp_path, mocker):
    xlsx_path = tmp_path / "source.xlsx"
    csv_path = tmp_path / "output.csv"
    xlsx2csv_module = mocker.Mock()
    xlsx2csv_module.Xlsx2csv.return_value.convert.side_effect = (
        lambda output, **kwargs: csv_path.write_text("value\n1\n", encoding='utf-8')
    )
    mocker.patch('pyhelpers.store.converters.os.name', 'posix')
    mocker.patch(
        'pyhelpers.store.converters._xlsx_to_csv_prep',
        return_value=(None, csv_path),
    )
    mocker.patch(
        'pyhelpers.store.converters._check_dependencies', return_value=xlsx2csv_module
    )

    returned_path = xlsx_to_csv(str(xlsx_path), str(csv_path))

    assert returned_path == csv_path
    xlsx2csv_module.Xlsx2csv.assert_called_once_with(xlsxfile=str(xlsx_path))
    xlsx2csv_module.Xlsx2csv.return_value.convert.assert_called_once_with(
        str(csv_path), sheetid=1, sheetname=None
    )
    assert csv_path.read_text(encoding='utf-8') == "value\n1\n"

    vbscript_path = tmp_path / "convert.vbs"
    mock_run = mocker.patch(
        'pyhelpers.store.converters.subprocess.run',
        return_value=subprocess.CompletedProcess(args=[], returncode=0),
    )
    assert _xlsx_to_csv(xlsx_path, csv_path, vbscript=vbscript_path) == 0
    assert mock_run.call_args.args[0][:4] == [
        "wine", "cscript.exe", "//Nologo", str(vbscript_path)
    ]

    mocker.patch('pyhelpers.store.converters.os.name', 'nt')
    assert _xlsx_to_csv(xlsx_path, csv_path, vbscript=vbscript_path) == 0
    assert mock_run.call_args.args[0][:3] == ["cscript.exe", "//Nologo", str(vbscript_path)]


def test_xlsx_to_csv_mocked(store_data_dir, tmp_path, capfd, mocker):
    """
    Test edge cases, failure states and exception handling in xlsx_to_csv.

    This unit test mocks subprocess.run to safely exercise path resolution,
    return code evaluation and exception catching across all operating systems.

    :param store_data_dir: Pytest fixture providing access to generated test files.
    :type store_data_dir: pathlib.Path
    :param tmp_path: Pytest fixture providing a temporary directory path.
    :type tmp_path: pathlib.Path
    :param capfd: Pytest fixture capturing standard stdout and stderr streams.
    :type capfd: _pytest.capture.CaptureFixture
    :param mocker: Pytest-mock fixture for stubbing target callables.
    :type mocker: pytest_mock.MockerFixture
    :return: ``None``
    :rtype: None
    """

    test_xlsx_path = tmp_path / "dat.xlsx"
    shutil.copy2(store_data_dir / "dat.xlsx", test_xlsx_path)

    # Mock subprocess.run so _xlsx_to_csv executes its internal lines safely
    completed_process = subprocess.CompletedProcess(args=[], returncode=0)
    mock_run = mocker.patch('subprocess.run', return_value=completed_process)

    # Mock NamedTemporaryFile to avoid leaking unclosed tempfile wrappers
    mock_temp = mocker.patch('tempfile.NamedTemporaryFile')
    mock_temp.return_value.name = str(tmp_path / "temp.csv")

    # 1. Test path_to_csv=None (temporary file creation) and ret_null=True
    res_null = xlsx_to_csv(
        test_xlsx_path,
        path_to_csv=None,
        engine='vbscript',
        ret_null=True,
        verbose=True
    )
    out, _ = capfd.readouterr()
    assert res_null is None
    assert "Done." in out
    assert mock_run.called

    requested_csv_path = tmp_path / "output.csv"
    for as_str in (False, True):
        for path_to_csv in (None, '', requested_csv_path, str(requested_csv_path)):
            if path_to_csv is None:
                expected_path = tmp_path / "temp.csv"
            elif path_to_csv == '':
                expected_path = test_xlsx_path.with_suffix(".csv")
            else:
                expected_path = Path(path_to_csv)

            returned_path = xlsx_to_csv(
                test_xlsx_path, path_to_csv=path_to_csv, engine='vbscript', as_str=as_str,
                verbose=True
            )
            expected_result = str(expected_path) if as_str else expected_path

            assert isinstance(returned_path, str if as_str else Path)
            assert returned_path == expected_result
            assert mock_run.call_args.args[0][-3:-1] == [
                str(test_xlsx_path), str(expected_path)
            ]
            capfd.readouterr()

    custom_vbscript = tmp_path / "custom.vbs"
    custom_csv_path = tmp_path / "custom.csv"
    custom_csv_path.write_text("existing output", encoding='utf-8')
    assert xlsx_to_csv(
        test_xlsx_path, custom_csv_path, engine='vbscript', vbscript=custom_vbscript
    ) == custom_csv_path
    assert mock_run.call_args.args[0][-4] == str(custom_vbscript)

    int_sheet_csv_path = tmp_path / "int-sheet.csv"
    assert xlsx_to_csv(
        test_xlsx_path, int_sheet_csv_path, engine='vbscript', sheet_name=2
    ) == int_sheet_csv_path
    assert mock_run.call_args.args[0][-1] == "2"

    existing_csv_path = test_xlsx_path.with_suffix(".csv")
    existing_csv_path.write_text("existing output", encoding='utf-8')
    assert xlsx_to_csv(
        test_xlsx_path, "", engine='vbscript', if_exists='pass', verbose=True
    ) == existing_csv_path
    out, _ = capfd.readouterr()
    assert "Canceled." in out
    assert xlsx_to_csv(
        test_xlsx_path, "", engine='vbscript', if_exists='pass', verbose=False
    ) == existing_csv_path
    out, _ = capfd.readouterr()
    assert not out
    assert xlsx_to_csv(test_xlsx_path, engine='unsupported') is None

    xlsx2csv_module = mocker.Mock()
    xlsx2csv_module.Xlsx2csv.return_value.convert.side_effect = (
        lambda output, **kwargs: Path(output).write_text("column\nvalue\n", encoding='utf-8')
    )
    mocker.patch(
        'pyhelpers.store.converters._check_dependencies', return_value=xlsx2csv_module
    )
    csv_output_path = tmp_path / "xlsx2csv.csv"
    csv_path = xlsx_to_csv(
        test_xlsx_path, csv_output_path, engine='xlsx2csv', verbose=False
    )
    assert csv_path == csv_output_path
    assert csv_output_path.read_text(encoding='utf-8') == "column\nvalue\n"

    # 2. Test VBScript failure branch (ret_code != 0)
    mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=1)
    res_fail = xlsx_to_csv(
        test_xlsx_path,
        path_to_csv=tmp_path / "fail.csv",
        engine='vbscript',
        verbose=True
    )
    out_fail, _ = capfd.readouterr()
    assert res_fail is None
    assert "Failed." in out_fail

    # 3. Test exception handling block with raise_error=False via side_effect
    mock_run.side_effect = ValueError("Test error")
    res_err = xlsx_to_csv(
        test_xlsx_path,
        engine='vbscript',
        verbose=True,
        raise_error=False
    )
    out_err, _ = capfd.readouterr()
    assert res_err is None
    assert "Failed." in out_err


if __name__ == '__main__':
    pytest.main()
