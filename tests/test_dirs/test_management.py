"""
Tests the :mod:`~pyhelpers.dirs.management` submodule.
"""

from pathlib import Path

import pytest

from pyhelpers.dirs import cd, delete_dir, format_display_path, get_file_paths


def test_delete_dir(tmp_path, capfd):
    """
    Test :func:`~pyhelpers.dirs.delete_dir`.
    """

    # import tempfile, pathlib; tmp_path = pathlib.Path(tempfile.mkdtemp())
    test_dirs = []
    for x in range(3):
        tmp_dir_pathname = tmp_path.with_name(f"{tmp_path.name}{x}")
        test_dirs.append(cd(tmp_dir_pathname, mkdir=True))
        if x == 0:
            cd(tmp_dir_pathname, "a_folder", mkdir=True)
        elif x == 1:
            (tmp_dir_pathname / "file").touch()

    delete_dir(tmp_path, confirmation_required=False, verbose=True)
    out, _ = capfd.readouterr()  # Capture the output
    expected_out = f'Deleting {format_display_path(tmp_path, normalized=True)} ... Done.\n'
    assert expected_out == out

    # Test deleting multiple directories
    delete_dir(dir_path=test_dirs, confirmation_required=False, verbose=True)
    out, _ = capfd.readouterr()
    expected_output = "Deleting:\n  " + "\n  ".join(
        [
            f'{format_display_path(tmp_path.with_name(f"{tmp_path.name}{x}"))} ... Done.'
            for x in range(3)
        ]
    ) + '\n'
    assert expected_output == out


def test_get_file_paths(tmp_path, monkeypatch):
    dat_dir = tmp_path / "data"
    dat_dir.mkdir()
    (dat_dir / "dat.csv").touch()
    (dat_dir / "dat.pickle.xz").touch()
    (dat_dir / "dat.processed.pkl.xz").touch()
    nested_dir = dat_dir / "nested"
    nested_dir.mkdir()
    (nested_dir / "nested.txt").touch()

    dat_filenames = {"dat.csv", "dat.pickle.xz", "dat.processed.pkl.xz", "nested.txt"}

    expected_top_level_paths = {
        dat_dir / "dat.csv",
        dat_dir / "dat.pickle.xz",
        dat_dir / "dat.processed.pkl.xz",
    }

    result_1 = get_file_paths(dat_dir)
    assert isinstance(result_1, list)
    assert all(isinstance(p, Path) for p in result_1)
    assert set(result_1) == expected_top_level_paths

    result_1_str = get_file_paths(dat_dir, as_str=True)
    assert all(isinstance(path, str) for path in result_1_str)
    assert set(result_1_str) == {path.as_posix() for path in expected_top_level_paths}

    result_2 = get_file_paths(dat_dir, incl_subdir=True)
    # noinspection unresolved-references
    assert {p.name for p in result_2} == dat_filenames

    result_3 = get_file_paths(dat_dir, file_ext=".xz")
    # noinspection unresolved-references
    assert {p.name for p in result_3} == {"dat.pickle.xz", "dat.processed.pkl.xz"}

    image_dir = tmp_path / "images"
    image_dir.mkdir()
    (image_dir / "image.png").touch()
    nested_image_dir = image_dir / "nested"
    nested_image_dir.mkdir()
    (nested_image_dir / "nested.png").touch()
    (nested_image_dir / "nested.txt").touch()

    result_4 = get_file_paths(image_dir, file_ext=".png", incl_subdir=True)
    assert set(result_4) == {image_dir / "image.png", nested_image_dir / "nested.png"}

    result_5 = get_file_paths(dat_dir, incl_subdir=True, as_str=False)
    assert all(isinstance(p, Path) for p in result_5)
    # noinspection unresolved-references
    assert {p.name for p in result_5} == dat_filenames

    result_6 = get_file_paths(dat_dir, normalized=False, as_str=False)
    assert all(isinstance(p, Path) for p in result_6)
    assert set(result_6) == {
        dat_dir / "dat.csv",
        dat_dir / "dat.pickle.xz",
        dat_dir / "dat.processed.pkl.xz",
    }

    result_7 = get_file_paths(dat_dir, file_ext="csv")
    assert set(result_7) == {dat_dir / "dat.csv"}

    result_8 = get_file_paths(dat_dir, abs_path=True, as_str=True)
    assert set(result_8) == {path.as_posix() for path in expected_top_level_paths}

    result_9 = get_file_paths(dat_dir, normalized=False, as_str=True)
    assert set(result_9) == {str(path) for path in expected_top_level_paths}

    monkeypatch.chdir(tmp_path)
    result_10 = get_file_paths("data", as_str=True, prepend_dot=True)
    assert set(result_10) == {
        "./data/dat.csv",
        "./data/dat.pickle.xz",
        "./data/dat.processed.pkl.xz",
    }


if __name__ == '__main__':
    pytest.main()
