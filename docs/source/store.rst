store
=====

.. py:module:: pyhelpers.store

.. automodule:: pyhelpers.store
    :noindex:
    :no-members:
    :no-inherited-members:

.. rubric:: Utilities
.. autosummary::
    :toctree: api/
    :template: function.rst

    _check_saving_path
    _autofit_column_width
    _check_loading_path
    _set_index

Saving data
-----------

.. autosummary::
    :toctree: api/
    :template: function.rst

    save_pickle
    save_spreadsheet
    save_spreadsheets
    save_json
    save_joblib
    save_feather
    save_parquet
    save_geopackage
    save_svg_as_emf
    save_fig
    save_figure
    save_html_as_pdf
    save_data

Loading data
------------

.. autosummary::
    :toctree: api/
    :template: function.rst

    load_pickle
    load_csv
    load_spreadsheets
    load_json
    load_joblib
    load_feather
    load_parquet
    load_geopackage
    load_csr_matrix
    load_data

Transforming data files
-----------------------

.. autosummary::
    :toctree: api/
    :template: function.rst

    unzip
    seven_zip
    markdown_to_rst
    xlsx_to_csv
