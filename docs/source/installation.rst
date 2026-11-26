============
Installation
============

PyHelpers can be installed via `uv`_ (recommended for speed, reliability and modern dependency resolution), `pixi`_, traditional `pip`_ or `conda-forge`_.


Using ``uv`` (Recommended)
==========================

`uv`_ is a fast Python package installer and project manager written in Rust.

Adding to a ``uv`` project
--------------------------

To add the latest release of PyHelpers to your existing project managed by `uv`_:

.. code-block:: console

    > uv add pyhelpers

To include all optional dependencies (e.g. geospatial drivers and database connectors):

.. code-block:: console

    > uv add "pyhelpers[full]"

Installing in a virtual environment
-----------------------------------

If you are working inside an active virtual environment and wish to install PyHelpers directly using ``uv pip``:

.. code-block:: console

    > uv pip install --upgrade pyhelpers

To install all optional features inside an active virtual environment:

.. code-block:: console

    > uv pip install --upgrade "pyhelpers[full]"

To install the latest development version directly from `GitHub <https://github.com/mikeqfu/pyhelpers>`_:

.. code-block:: console

    > uv pip install --upgrade git+https://github.com/mikeqfu/pyhelpers.git


Using ``pixi``
==============

`pixi`_ is a modern package management tool built on top of `conda-forge`_.

Adding to a ``pixi`` Project
----------------------------

To add the core PyHelpers package to a workspace using `pixi`_:

.. code-block:: console

    > pixi add pyhelpers

To add PyHelpers along with optional dependencies (e.g. ``gdal``, ``pyarrow`` and ``fiona``) via `pixi`_:

.. code-block:: console

    > pixi add pyhelpers gdal pyarrow fiona

Alternatively, to install PyHelpers with PyPI extras inside a `pixi`_ project:

.. code-block:: console

    > pixi add --pypi "pyhelpers[full]"

Installing globally
-------------------

To install PyHelpers as a globally accessible tool via `pixi`_:

.. code-block:: console

    > pixi global install pyhelpers


Using ``pip``
=============

If you prefer standard Python packaging tools, ensure your `virtual environment`_ is activated and use `pip install`_:

.. code-block:: console

    > pip install --upgrade pyhelpers

To install with all optional dependencies:

.. code-block:: console

    > pip install --upgrade "pyhelpers[full]"

To install only what you need, pick one or more extras, e.g. ``pip install "pyhelpers[postgres,parquet]"``:

.. list-table::
    :header-rows: 1
    :widths: 18 42 40

    * - Extra
      - Adds
      - Used by
    * - ``postgres``
      - SQLAlchemy, psycopg2 (binary)
      - ``pyhelpers.dbms.PostgreSQL``
    * - ``mssql``
      - SQLAlchemy, pyodbc
      - ``pyhelpers.dbms.MSSQL``
    * - ``parquet``
      - pyarrow
      - Parquet files in ``pyhelpers.store``
    * - ``excel``
      - openpyxl, xlsxwriter, xlsx2csv, odfpy
      - spreadsheet files in ``pyhelpers.store``
    * - ``serialization``
      - orjson, python-rapidjson, ujson
      - JSON in ``pyhelpers.store``
    * - ``geo``, ``gdal``
      - geopandas, fiona, pyarrow; GDAL
      - geospatial data
    * - ``viz``
      - matplotlib, folium, networkx, pillow
      - ``pyhelpers.viz``, plotting
    * - ``text``
      - nltk, rapidfuzz
      - ``pyhelpers.text``
    * - ``science``
      - scikit-learn, scipy
      - numerical helpers
    * - ``utils``
      - joblib, tqdm, polars, pdfkit, pypandoc
      - miscellaneous helpers

.. note::

    ``pyhelpers.dbms`` needs one of the database extras (``postgres`` or ``mssql``); they are no longer installed by default.

To install the development version from GitHub:

.. code-block:: console

    > pip install --upgrade git+https://github.com/mikeqfu/pyhelpers.git

.. note::

    **Windows Users Installing Geospatial Dependencies via ``pip``:**

    Standard ``pip`` installation of C-extension packages such as ``gdal`` or ``fiona`` may fail on Windows due to missing C++ compilers and underlying C libraries. (When using ``uv``, this wheel index is configured automatically).

    If you use ``pip`` rather than ``uv``, install pre-compiled wheel files directly from the `geospatial-wheels`_ repository index:

    .. code-block:: console

        > pip install gdal --find-links https://nathanjmcdougall.github.io/geospatial-wheels-index/

    Alternatively, download the appropriate ``.whl`` file matching your Python version and architecture from `geospatial-wheels releases`_ and install it manually:

    .. code-block:: console

        > pip install path/to/gdal-3.x.x-cp3x-cp3x-win_amd64.whl


Using ``conda`` or ``mamba``
============================

PyHelpers is published on `conda-forge`_ and can be managed using `conda`_ or `mamba`_.

Installing core package
-----------------------

To install PyHelpers into an active environment using `conda`_ or `mamba`_:

.. code-block:: console

    > conda install -c conda-forge pyhelpers

.. code-block:: console

    > mamba install -c conda-forge pyhelpers

Installing full binary suite
----------------------------

To install PyHelpers alongside binary C-extension packages:

.. code-block:: console

    > conda install -c conda-forge pyhelpers gdal pyarrow fiona

.. code-block:: console

    > mamba install -c conda-forge pyhelpers gdal pyarrow fiona


Verification
============

To verify the installation, import the package in a Python interpreter shell:

.. code-block:: python
    :name: cmd current version

    >>> import pyhelpers
    >>> pyhelpers.__version__  # Check the latest version

.. parsed-literal::
    The latest version is: |version|


.. note::

    - Core dependencies are installed automatically. To keep the base installation lightweight, optional features (e.g. advanced geospatial tools or database connectors) require extra dependencies. Install these using the ``[full]`` extra (e.g. ``pyhelpers[full]``) or install individual missing packages as indicated by any `ModuleNotFoundError`_.
    - For general guidelines on Python virtual environments and dependency management, refer to the `Python Packaging User Guide`_.

.. _`uv`: https://docs.astral.sh/uv/
.. _`pixi`: https://pixi.sh/
.. _`conda-forge`: https://anaconda.org/conda-forge/pyhelpers
.. _`conda`: https://docs.conda.io/
.. _`mamba`: https://mamba.readthedocs.io/
.. _`virtual environment`: https://packaging.python.org/glossary/#term-Virtual-Environment
.. _`pip install`: https://pip.pypa.io/en/stable/cli/pip_install/
.. _`pip`: https://pip.pypa.io/en/stable/cli/pip/
.. _`geospatial-wheels`: https://nathanjmcdougall.github.io/geospatial-wheels-index/
.. _`geospatial-wheels releases`: https://github.com/nathanjmcdougall/geospatial-wheels/releases
.. _`ModuleNotFoundError`: https://docs.python.org/3/library/exceptions.html#ModuleNotFoundError
.. _`Python Packaging User Guide`: https://packaging.python.org/tutorials/installing-packages/
