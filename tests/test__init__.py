"""
Test the module ``pyhelpers/__init__.py``: lazy subpackages, metadata and optional dependencies.
"""

import importlib
import importlib.metadata
import importlib.util
import subprocess
import sys
import textwrap

import pytest

import pyhelpers

# Run in a fresh interpreter so that nothing imported by other tests can mask a problem.
# A finder that refuses to import the database connectors simulates a core-only install.
_BLOCK_DB_CONNECTORS = textwrap.dedent("""
    import importlib.abc, sys

    class _Block(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name.split('.')[0] in {'sqlalchemy', 'psycopg2', 'pyodbc'}:
                raise ModuleNotFoundError(f"No module named {name!r}", name=name)

    sys.meta_path.insert(0, _Block())
""")


def _run(code):
    return subprocess.run(
        [sys.executable, '-c', _BLOCK_DB_CONNECTORS + textwrap.dedent(code)],
        capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize('module', [
    'pyhelpers', 'pyhelpers.dirs', 'pyhelpers.geom', 'pyhelpers.ops', 'pyhelpers.settings',
    'pyhelpers.store', 'pyhelpers.text', 'pyhelpers.viz'])
def test_core_modules_import_without_database_connectors(module):
    result = _run(f"""
        import importlib
        importlib.import_module({module!r})
        assert 'sqlalchemy' not in sys.modules, 'sqlalchemy was imported eagerly'
        assert 'pyhelpers.dbms' not in sys.modules, 'dbms was imported eagerly'
    """)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('name', ['dbms', 'dirs', 'geom', 'ops', 'settings', 'store', 'text', 'viz'])
def test_every_subpackage_can_be_imported_first(name):
    # Regression test for the ``ops`` <-> ``store`` import cycle, which an eager
    # ``from . import ...`` in ``__init__`` used to hide by always importing ``ops`` first
    if name == 'dbms' and importlib.util.find_spec('sqlalchemy') is None:
        pytest.skip('SQLAlchemy is not installed')

    result = subprocess.run(
        [sys.executable, '-c', f'import pyhelpers.{name}'],
        capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr


def test_dbms_reports_the_missing_extra():
    result = _run("""
        try:
            import pyhelpers.dbms
        except ModuleNotFoundError as e:
            assert e.name == 'sqlalchemy', e.name
            assert 'pyhelpers[postgres]' in str(e) and 'pyhelpers[mssql]' in str(e), str(e)
        else:
            raise SystemExit('importing pyhelpers.dbms should have failed')
    """)
    assert result.returncode == 0, result.stderr


def test_subpackages_load_lazily_on_attribute_access():
    result = _run("""
        import pyhelpers
        assert 'pyhelpers.dirs' not in sys.modules
        assert pyhelpers.dirs.__name__ == 'pyhelpers.dirs'
        assert 'pyhelpers.dirs' in sys.modules
        assert 'dirs' in dir(pyhelpers) and 'dbms' in dir(pyhelpers)
        try:
            pyhelpers.not_a_subpackage
        except AttributeError:
            pass
        else:
            raise SystemExit('unknown attributes must raise AttributeError')
    """)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('name', ['dirs', 'geom', 'ops', 'settings', 'store', 'text', 'viz'])
def test_subpackage_attribute_matches_import(name):
    assert getattr(pyhelpers, name) is importlib.import_module(f'pyhelpers.{name}')


def test_metadata_survives_missing_distribution(monkeypatch):
    def _raise(_):
        raise importlib.metadata.PackageNotFoundError('pyhelpers')

    monkeypatch.setattr(importlib.metadata, 'metadata', _raise)

    metadata = pyhelpers._load_metadata()

    assert metadata['name'] == 'pyhelpers'
    assert metadata['license'] == 'MIT'  # taken from pyproject.toml


def test_metadata_ignores_another_projects_pyproject(tmp_path, monkeypatch):
    # Neither the package directory nor its parent holds a pyproject.toml, and the
    # distribution is "not installed", so only the working-directory fallback remains
    package_dir = tmp_path / 'site' / 'pyhelpers'
    package_dir.mkdir(parents=True)
    workdir = tmp_path / 'other-project'
    workdir.mkdir()
    (workdir / 'pyproject.toml').write_text(
        '[project]\nname = "something-else"\nversion = "9.9.9"\nlicense = "GPL-3.0-only"\n')

    def _raise(_):
        raise importlib.metadata.PackageNotFoundError('pyhelpers')

    monkeypatch.setattr(importlib.metadata, 'metadata', _raise)
    monkeypatch.setattr(pyhelpers, '__file__', str(package_dir / '__init__.py'))
    monkeypatch.chdir(workdir)

    metadata = pyhelpers._load_metadata()

    assert metadata['name'] == 'pyhelpers'
    assert metadata['license'] is None
    assert metadata['version'] is None


def test_license_is_populated():
    assert pyhelpers.__license__ == 'MIT'
