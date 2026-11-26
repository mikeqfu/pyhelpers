#  Copyright (c) 2019-2026 Qian Fu
#
#  Permission is hereby granted, free of charge, to any person obtaining a copy
#  of this software and associated documentation files (the "Software"), to deal
#  in the Software without restriction, including without limitation the rights
#  to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
#  copies of the Software, and to permit persons to whom the Software is
#  furnished to do so, subject to the following conditions:
#
#  The above copyright notice and this permission notice shall be included in all
#  copies or substantial portions of the Software.
#
#  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#  IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#  FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
#  AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
#  LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
#  OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
#  SOFTWARE.

"""
Communication with databases.

*The current release includes classes for* `PostgreSQL <https://www.postgresql.org/>`_
*and* `Microsoft SQL Server <https://www.microsoft.com/en-gb/sql-server/>`_.
"""

try:
    import sqlalchemy  # noqa: F401
except ModuleNotFoundError as _e:
    if _e.name != 'sqlalchemy':
        raise
    raise ModuleNotFoundError(
        "The `pyhelpers.dbms` subpackage requires SQLAlchemy, which is not installed.\n"
        "  Install it with the extra for your database:\n"
        "    pip install \"pyhelpers[postgres]\"   # PostgreSQL (psycopg2)\n"
        "    pip install \"pyhelpers[mssql]\"      # Microsoft SQL Server (pyodbc)",
        name='sqlalchemy'
    ) from None

from .mssql import MSSQL
from .postgresql import PostgreSQL

__all__ = ['MSSQL', 'PostgreSQL']
