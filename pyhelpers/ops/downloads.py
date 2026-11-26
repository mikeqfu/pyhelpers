"""
Utilities for file downloads from the web.
"""

import json
import os
import pathlib
import re
import secrets
import shutil
import ssl
import urllib.error
import urllib.parse
import urllib.request

import requests.adapters

from .._cache import _check_url_scheme, _format_display_path, _get_ansi_color_code, \
    _get_relative_path, _init_requests_session, _lazy_check_dependencies, _load_package_data, \
    _print_failure_message
from ..store.utils import _check_saving_path


def is_downloadable(url, request_field='content-type', **kwargs):
    # noinspection PyShadowingNames
    """
    Checks if a URL leads to a webpage where downloadable content is available.

    :param url: A valid URL.
    :type url: str
    :param request_field: Name of the field/header indicating the original media type of the
        resource; defaults to ``'content-type'``.
    :type request_field: str
    :param kwargs: [Optional] Additional parameters for the function `requests.head()`_.
    :return: ``True`` if the given URL leads to downloadable content, ``False`` otherwise.
    :rtype: bool

    .. _`requests.head()`: https://2.python-requests.org/en/master/api/#requests.head

    **Examples**::

        >>> from pyhelpers.ops import is_downloadable
        >>> url = 'https://www.python.org/static/community_logos/python-logo-master-v3-TM.png'
        >>> is_downloadable(url)
        True
        >>> url = 'https://www.google.co.uk/'
        >>> is_downloadable(url)
        False
    """

    # Use setdefault to allow user to override redirects if they really want to
    kwargs.setdefault('allow_redirects', True)
    kwargs.setdefault('timeout', 10)

    try:
        response = requests.head(url=url, **kwargs)  # Try a HEAD request first

        # If HEAD is not allowed, some servers return 405 or 403
        if response.status_code in {403, 405}:
            response = requests.get(url=url, stream=True, **kwargs)

        response.raise_for_status()

        # Safely get the header
        header = response.headers.get(request_field, '')
        content_type = header.lower()

        # A resource is generally downloadable if it is not a webpage (HTML)
        # or if it is explicitly a binary/attachment
        if not content_type or content_type.startswith('text/html'):
            return False

        return True

    except requests.RequestException:
        return False


def _prep_pbar_args(response, path_to_file, total_records=None, chunk_multiplier=1, pbar_desc=None,
                    pbar_format=None, pbar_color=None, indent=None, is_compressed=False):
    """
    Prepare arguments for the ``tqdm`` progress bar based on the response headers.

    :param response: HTTP response object.
    :type response: requests.Response
    :param path_to_file: Destination path of the file.
    :type path_to_file: str | os.PathLike
    :param total_records: Expected number of records (fallback for missing Content-Length).
    :type total_records: int | None
    :param chunk_multiplier: Factor to scale the default 1MB chunk size.
    :type chunk_multiplier: int | float
    :param pbar_desc: Custom description for the progress bar.
    :type pbar_desc: str | None
    :param pbar_format: Custom ``tqdm`` format string.
    :type pbar_format: str | None
    :param pbar_color: ANSI color name for the bar.
    :type pbar_color: str | None
    :param indent: Base indentation level.
    :type indent: int | str | None
    :return: A tuple of (file_size, chunk_size, total_rec, pbar_args, pbar_indent).
    :rtype: tuple
    """

    # Extract Content-Length safely
    cl = response.headers.get('Content-Length')

    file_size = int(cl) if cl and cl.isdigit() else 0  # Total size in bytes
    total_rec = int(total_records) if total_records else 0

    block_size = 1024 ** 2  # 1 MB
    chunk_size = int(block_size * chunk_multiplier) if file_size >= block_size else block_size

    if pbar_color:
        color_code, reset_color = _get_ansi_color_code([pbar_color, 'reset'], concatenated=False)
    else:
        color_code, reset_color = ('', '')

    # Resolve the base indentation string
    pbar_indent = " " * indent if isinstance(indent, int) else (indent or "")
    desc_str = pbar_desc or f'{pbar_indent}Downloading "{os.path.basename(path_to_file)}"'

    pbar_args = {
        'desc': desc_str,
        'unit': 'B',
        'unit_scale': True,
        'leave': True,  # Ensures bar stays visible after completion
        'miniters': 1,  # Forces update even for small changes
    }

    # Determine tracking mode
    #   If compressed, the decompressed stream size will deviate from Content-Length,
    #   making total byte size unknown.
    if file_size > 0 and not is_compressed:
        pbar_args.update({
            'total': file_size,  # total_iter = file_size // chunk_size
            'bar_format':
                pbar_format or (
                    f'{color_code}'
                    f'{{desc}} {{percentage:3.0f}}%|{{bar:10}}| '
                    f'{{n_fmt}}/{{total_fmt}} | {{rate_fmt}} | Elapsed: {{elapsed:<8}} | '
                    f'ETA: {{remaining:<8}}'
                    f'{reset_color}'
                )
        })
    elif total_rec > 0:  # 'Content-Length' is missing, but record count is known (Fallback)
        pbar_args.update({  # Use a line-counting mechanism to simulate record progress
            'total': total_rec + 1,  # +1 for header
            'unit': ' rec',
            'unit_scale': False,
            'bar_format':
                pbar_format or (
                    f'{color_code}'
                    f'{{desc}} {{percentage:3.0f}}%|{{bar:10}}| '
                    f'{{n_fmt}}/{{total_fmt}} rec | {{rate_fmt}} | Elapsed: {{elapsed:<8}} | '
                    f'ETA: {{remaining:<8}}'
                    f'{reset_color}'
                )
        })
    else:  # Unbounded stream / Chunked transfer encoding / Compressed stream
        pbar_args.update({
            'total': None,
            'bar_format':
                pbar_format or (
                    f'{color_code}'
                    f'{{desc}} | {{n_fmt}} downloaded | {{rate_fmt}} | Elapsed: {{elapsed:<8}}'
                    f'{reset_color}'
                )
        })

    # Sanity check: If a custom bar_format was passed but total is unknown, clean it up dynamically
    if pbar_args['total'] is None and pbar_args.get('bar_format'):
        bf = pbar_args['bar_format']
        bf = re.sub(r'\{percentage[:\d.]*f}%\|\{bar:\d*}\|', '', bf)
        bf = re.sub(r'\{percentage[:\d.]*f}%\|\{bar}\|', '', bf)
        bf = bf.replace('|{bar:10}|', '|').replace('|{bar}|', '|')
        bf = re.sub(r'\|\s*ETA:\s*\{remaining[:\d.<]*}', '', bf)
        bf = re.sub(r'\s*ETA:\s*\{remaining[:\d.<]*}', '', bf)
        pbar_args['bar_format'] = re.sub(r'\|\s*\|', '|', bf).strip().rstrip('|').strip()

    return file_size, chunk_size, total_rec, pbar_args, pbar_indent


def _validate_downloaded_file(validate, file_size, written, total_rec, actual_records, indent,
                              is_compressed=False, end="\n"):
    """
    Validate the integrity of the downloaded file against expected metrics.

    :param validate: Whether to perform validation.
    :type validate: bool
    :param file_size: Expected file size in bytes (from Content-Length).
    :type file_size: int
    :param written: Actual bytes written to disk.
    :type written: int
    :param total_rec: Expected record count.
    :type total_rec: int
    :param actual_records: Actual line/record count detected during stream.
    :type actual_records: int
    :param indent: Formatted indentation string for messages.
    :type indent: str
    :raises ValueError: If byte counts do not match when ``file_size > 0``.
    """

    if not validate:
        print("Done.")
        return

    # If transparent decompression was used, written bytes match decompressed size,
    #   which will mismatch file_size (wire size). Skip strict byte check.
    if file_size > 0 and not is_compressed:
        if written != file_size:
            print("Failed.")
            raise ValueError(
                f"Byte count mismatch. Expected {file_size} bytes, but received {written} bytes.")
        else:
            print("Done.", end=end)

    elif (file_size <= 0 or is_compressed) and (total_rec > 0):
        expected = total_rec + 1
        if actual_records != expected:
            print(f"Done.\n"
                  f"{indent}(Warning: Expected {expected} lines, "
                  f"but received {actual_records}, likely due to embedded newlines in the data.)")
        else:
            print("Done.", end=end)

    else:  # Cases where both `file_size` and `total_records` are missing.
        # Assume success if no exception was raised above.
        print(f"Done.\n"
              f"{indent}(Stream completed, strict size validation skipped "
              f"due to compression or chunked encoding.)")


def _check_if_compressed(response):
    """
    Check if the response header indicates a compressed content encoding.
    """

    content_encoding = response.headers.get('Content-Encoding', '').lower()

    return any(enc in content_encoding for enc in ['gzip', 'deflate', 'br'])


@_lazy_check_dependencies('tqdm')
def _download(response, path_to_file, chunk_size, file_size, total_rec, is_compressed, **kwargs):
    """
    Core download loop that writes chunks to disk and updates the progress bar.

    :param response: The streaming HTTP response object.
    :type response: requests.Response
    :param path_to_file: Resolved path to save the file.
    :type path_to_file: pathlib.Path | str
    :param chunk_size: Size of chunks to read from the stream.
    :type chunk_size: int
    :param file_size: Total bytes to be downloaded (if known).
    :type file_size: int
    :param total_rec: Expected record count (if known).
    :type total_rec: int
    :param kwargs: Additional parameters passed to ``tqdm.tqdm``.
    :return: A tuple containing (total_bytes_written, actual_record_count).
    :rtype: tuple[int, int]
    """

    # Variables for validation tracking
    written = 0  # Total bytes written
    buffer = b''
    actual_records = 0

    with open(file=path_to_file, mode='wb') as f, tqdm.tqdm(**kwargs) as progress:  # noqa
        for chunk in response.iter_content(chunk_size=chunk_size):
            if not chunk:
                continue

            try:  # Write chunk to file
                f.write(chunk)
            except TypeError:
                # noinspection PyUnresolvedReferences
                f.write(chunk.encode())

            chunk_len = len(chunk)
            written += chunk_len

            # Update progress bar cleanly based on tracking target
            if file_size > 0 and not is_compressed:
                progress.update(chunk_len)  # Bytes tracking

            elif total_rec > 0:
                buffer += chunk
                lines = buffer.count(b'\n')
                if lines > 0:
                    actual_records += lines  # Track the real count for validation later

                    # Calculate pending update
                    current_n = progress.n
                    max_visual_progress = progress.total - 1

                    if current_n + lines >= max_visual_progress:
                        increment = max(0, max_visual_progress - current_n)
                        progress.update(increment)
                    else:
                        progress.update(lines)  # Update records

                    # Keep the tail after the last newline
                    buffer = buffer.rsplit(b'\n', 1)[-1]  # buffer.split(b'\n', lines - 1)[-1]

            else:
                progress.update(chunk_len)  # Clean unbounded tracking increment

        # Handle stream completion cleanups
        if not is_compressed and file_size > 0:
            remaining = file_size - progress.n
            if remaining > 0:
                progress.update(remaining)

        if total_rec > 0:
            if buffer.strip():
                actual_records += 1  # Count the final record

            # Smoothly finish the bar
            remaining = progress.total - progress.n
            if remaining > 0:
                progress.update(remaining)

        progress.refresh()  # Force the final 100% state to be drawn

    return written, actual_records


def _download_file_from_url(response, path_to_file, total_records=None, chunk_multiplier=1,
                            pbar_desc=None, pbar_format=None, pbar_color=None, validate=True,
                            print_wrap_limit=None, indent=None, end="\n", **kwargs):
    # noinspection PyShadowingNames
    """
    Internal wrapper for downloading with an adaptive hierarchical progress bar.

    This function reads content in chunks from the ``response`` and writes it to a file,
    while displaying a progress bar using `tqdm`_.
    It supports a fallback progress bar based on record counts for streams where
    ``Content-Length`` is missing.

    .. _`tqdm`: https://tqdm.github.io/

    :param response: The HTTP response object with streaming enabled
        (e.g. `requests.get(url, stream=True)`).
    :type response: requests.Response
    :param path_to_file: Path where the downloaded file will be saved;
        if it is a filename only, data will be saved in the current working directory.
    :type path_to_file: str | os.PathLike
    :param total_records: The expected number of records (rows) in the dataset,
        used for progress tracking when ``Content-Length`` is unavailable; defaults to ``None``.
    :type total_records: int | None
    :param chunk_multiplier: A factor by which the default chunk size (1MB) is multiplied;
        this can be adjusted to optimize download performance based on file size;
        defaults to ``1``.
    :type chunk_multiplier: int | float
    :param pbar_desc: Custom description for the progress bar;
        when ``desc=None``, it defaults to the filename.
    :type pbar_desc: str | None
    :param pbar_format: Custom format for the progress bar.
    :type pbar_format: str | None
    :param pbar_color: Custom color of the progress bar (e.g. 'green', 'yellow');
        defaults to ``None``.
    :type pbar_color: str | None
    :param validate: Whether to validate the download integrity
        (check whether the downloaded file size matches the expected content length);
        defaults to ``True``.
    :type validate: bool
    :param print_wrap_limit: Maximum length of the string before splitting into two lines;
        defaults to ``None``, which disables splitting. If the string exceeds this value,
        e.g. ``100``, it will be split at (before) ``state_prep`` to improve readability
        when printed.
    :type print_wrap_limit: int | None
    :param indent: Indentation level; if an integer, represents the number of spaces;
        If a string, used as the indentation character (e.g. ``'\\t'``);
        defaults to ``None`` (no indent).
    :type indent: int | str | None
    :param kwargs: [Optional] Additional parameters passed to `tqdm.tqdm()`_,
        allowing customization of the progress bar
        (e.g. ``disable=True`` to hide the progress bar).

    :raises TypeError: If writing the downloaded data to a file fails due to encoding issues.
    :raises ValueError: If the downloaded file size does not match the expected content length.

    .. _`tqdm.tqdm()`: https://tqdm.github.io/docs/tqdm/

    **Examples**::

        >>> from pyhelpers.ops.downloads import _download_file_from_url
        >>> from pyhelpers.dirs import cd
        >>> import requests
        >>> url = 'https://www.python.org/static/community_logos/python-logo-master-v3-TM.png'
        >>> path_to_img = cd("tests", "images", "ops-download_file_from_url-demo.png")
        >>> with requests.get(url, stream=True) as response:
        ...     _download_file_from_url(response, path_to_img, pbar_color='green')
        Downloading "ops-download_file_from_url-demo.png" 100%|██████████| 83.6k/83.6k | ...
          Updating "ops-download_file_from_url-demo.png" in "./tests/images/" ... Done.
    """

    belated = False if os.path.isfile(path_to_file) else True

    try:
        is_compressed = _check_if_compressed(response)

        # Prepare progress bar configurations matching stream state
        file_size, chunk_size, total_rec, pbar_args, pbar_indent = _prep_pbar_args(
            response=response, path_to_file=path_to_file, total_records=total_records,
            chunk_multiplier=chunk_multiplier, pbar_desc=pbar_desc, pbar_format=pbar_format,
            pbar_color=pbar_color, indent=indent, is_compressed=is_compressed)

        kwargs.update(pbar_args)

        # Perform download
        written, actual_records = _download(
            response=response,
            path_to_file=path_to_file,
            chunk_size=chunk_size,
            file_size=file_size,
            total_rec=total_rec,
            is_compressed=is_compressed,
            **kwargs
        )

        # Level 1 (Saving): Two spaces more than the progress bar
        saving_indent = f"  {pbar_indent}"
        _check_saving_path(  # Print "Saving/Updating..." message using sub-indent
            path=path_to_file, verbose=True, msg_prefix=saving_indent,
            msg_wrap_limit=print_wrap_limit, skip_updating_state=belated
        )

        # Level 2 (Validation): Two spaces more than Level 1 (Four more than pbar)
        validate_indent = f"  {saving_indent}"
        _validate_downloaded_file(
            validate=validate, file_size=file_size, written=written,
            total_rec=total_rec, actual_records=actual_records, indent=validate_indent,
            is_compressed=is_compressed, end=end,
        )

    except Exception as e:
        _print_failure_message(e, prefix="Download failed:", verbose=True, raise_error=True)


def download_file_from_url(url, path_to_file, if_exists='replace', max_retries=5,
                           requests_session_args=None, requests_headers=None, verbose=False,
                           print_wrap_limit=None, total_records=None, chunk_multiplier=1,
                           pbar_desc=None, pbar_format=None, pbar_color='green',
                           validate=True, stream_download=False, indent=None, **kwargs):
    # noinspection PyShadowingNames
    """
    Downloads a file from a valid URL with optional progress tracking and validation.

    The function uses the ``requests`` library for the download and ``tqdm`` for progress.
    It supports memory-efficient streaming and handles HTTP retries internally.

    See also [`OPS-DFFU-1 <https://stackoverflow.com/questions/37573483/>`_] and
    [`OPS-DFFU-2 <https://stackoverflow.com/questions/15431044/>`_].

    :param url: Valid URL pointing to a web resource.
    :type url: str
    :param path_to_file: Path where the downloaded file will be saved;
        if it is a filename only, data will be saved in the current working directory.
    :type path_to_file: str | os.PathLike
    :param if_exists: Action if the file already exists;
        options include ``'replace'`` (default - downloads and replaces the existing file) and
        ``'pass'`` (cancels the download and returns ``None``).
    :type if_exists: str
    :param max_retries: Maximum number of retries in case of download failures. Defaults to ``5``.
    :type max_retries: int
    :param requests_session_args: [Optional] Additional parameters for initializing
        the requests session (e.g. `proxies`, `verify`). Defaults to ``None``.
    :type requests_session_args: dict | None
    :param requests_headers: [Optional] Custom headers to be included in the HTTP request.
        A default 'User-Agent' is automatically generated unless overridden.
    :type requests_headers: dict | None
    :param verbose: Whether to print progress and relevant information to the console;
        defaults to ``False``. If ``True``, a `tqdm` progress bar is displayed.
    :type verbose: bool | int
    :param print_wrap_limit: Maximum length of the string before splitting into two lines;
        defaults to ``None``, which disables splitting. If the string exceeds this value,
        e.g. ``100``, it will be split at (before) ``state_prep`` to improve readability
        when printed.
    :type print_wrap_limit: int | None
    :param total_records: The expected number of records (rows) in the dataset,
        used for progress tracking when the response's ``Content-Length`` header is unavailable;
        defaults to ``None``.
    :type total_records: int | None
    :param chunk_multiplier: A factor by which the default chunk size (1MB) is multiplied;
        this can be adjusted to optimize download performance based on file size. Defaults to ``1``.
    :type chunk_multiplier: int | float
    :param pbar_desc: Custom description for the progress bar;
        when ``desc=None``, it defaults to the filename.
    :type pbar_desc: str | None
    :param pbar_format: Custom format for the progress bar.
    :type pbar_format: str | None
    :param pbar_color: Custom color of the progress bar (e.g. 'green', 'yellow').
        Defaults to ``'green'``.
    :type pbar_color: str | None
    :param validate: Whether to validate the download integrity
        (check whether the downloaded file size matches the expected content length);
        defaults to ``True``.
    :type validate: bool
    :param stream_download: When `stream_download=True`, use streaming download
        (memory-efficient, preferred for large files or when `verbose=False`);
        When `stream_download=False`, the entire file content is loaded into memory first
        (simpler/faster for small files). Defaults to ``False``.
    :type stream_download: bool
    :param indent: Indentation level for the progress bar.
        Status messages (``"Saving..."``, ``"Done"``) will be automatically indented further
        (2 spaces) to indicate hierarchy. Defaults to ``None``.
    :param kwargs: [Optional] Additional parameters passed to the method `tqdm.tqdm()`_.
    :return: ``None`` upon successful completion or
        if the download is skipped (i.e. when ``if_exists='pass'`` and the file already exists).
    :raises ValueError: If ``validate=True`` and the downloaded file size is zero.

    .. _`tqdm.tqdm()`: https://tqdm.github.io/docs/tqdm/

    **Examples**::

        >>> from pyhelpers.ops import download_file_from_url
        >>> from pyhelpers.dirs import cd
        >>> from PIL import Image
        >>> import os
        >>> url = 'https://www.python.org/static/community_logos/python-logo-master-v3-TM.png'
        >>> path_to_img = cd("tests", "images", "ops-download_file_from_url-demo.png")
        >>> # Check if "python-logo.png" exists at the specified path
        >>> os.path.exists(path_to_img)
        False
        >>> # Download the .png file
        >>> download_file_from_url(url, path_to_img, verbose=True, pbar_color='green')
        Downloading "ops-download_file_from_url-demo.png" 100%|██████████| 83.6k/83.6k | ...
          Saving "ops-download_file_from_url-demo.png" to "./tests/images/" ... Done.
        >>> # If download is successful, check again:
        >>> os.path.exists(path_to_img)
        True
        >>> img = Image.open(path_to_img)
        >>> img.show()  # as illustrated below

    .. figure:: ../_images/ops-download_file_from_url-demo.*
        :name: ops-download_file_from_url-demo
        :align: center
        :width: 65%

        The Python Logo.

    .. only:: html

        |

    .. note::

        - When ``verbose=True``, the function requires `tqdm <https://pypi.org/project/tqdm/>`_.
        - The function handles HTTP retries internally using a `requests` session adapter.
    """

    file_path = pathlib.Path(path_to_file).resolve()

    if file_path.is_file() and if_exists != 'replace':
        if verbose:
            print(f'File "{file_path.name}" already exists. Download skipped\n'
                  f'(use `if_exists=\'replace\'` to overwrite)')
        return None

    else:
        # Initialize session
        requests_session_args = requests_session_args or {}
        session = _init_requests_session(url=url, max_retries=max_retries, **requests_session_args)

        user_agent_strings = _load_package_data("user-agent-strings.json")
        headers = {
            'user-agent': secrets.choice(
                user_agent_strings.get(secrets.choice(list(user_agent_strings))))}
        if requests_headers:
            headers.update(requests_headers)

        os.makedirs(os.path.dirname(file_path), exist_ok=True)  # Ensure the directory exists

        # If streaming, we can iterate over the response
        stream_download_ = verbose or stream_download

        with session.get(url=url, stream=stream_download_, headers=headers) as response:
            if response.status_code != 200:
                print(f"Failed to retrieve file. HTTP Status Code: {response.status_code}.")
                return None

            is_compressed = _check_if_compressed(response)

            if verbose:  # Handle verbose output with progress bar
                _download_file_from_url(
                    response=response,
                    path_to_file=file_path,
                    total_records=total_records,
                    chunk_multiplier=chunk_multiplier,
                    pbar_desc=pbar_desc,
                    pbar_format=pbar_format,
                    pbar_color=pbar_color,
                    validate=validate,
                    print_wrap_limit=print_wrap_limit,
                    indent=indent,
                    **kwargs
                )

                # Inform user that validation was safely bypassed due to compression encoding
                if is_compressed and validate:
                    indent_str = " " * indent if isinstance(indent, int) else (indent or "")
                    print(f"    {indent_str}(Note: Strict wire-size matching skipped "
                          f"due to automatic stream decompression.)")

            else:
                if stream_download_:
                    if is_compressed:
                        response.raw.decode_content = True

                    with open(file_path, mode='wb') as f:  # Open the file in binary write mode
                        shutil.copyfileobj(fsrc=response.raw, fdst=f)  # type: ignore

                else:
                    with open(file_path, mode='wb') as f:
                        f.write(response.content)

            # Validate download if necessary
            if validate and file_path.stat().st_size == 0:
                rel_file_path = _format_display_path(_get_relative_path(file_path))
                raise ValueError(
                    f"Error: The downloaded file at {rel_file_path} is empty. "
                    f"Check the `url` or the network connection.")

            return None


class GitHubFileDownloader:
    """
    Downloads files from GitHub repositories.

    This class facilitates downloading files from a specified GitHub repository URL.
    """

    def __init__(self, repo_url, flatten_files=False, output_dir=None):
        # noinspection PyShadowingNames
        """
        :param repo_url: URL of the GitHub repository to download from;
            it can be a path to a specific *blob* or *tree* location.
        :type repo_url: str
        :param flatten_files: Whether to flatten the directory structure by pulling
            all files into the root folder; defaults to ``False``.
        :type flatten_files: bool
        :param output_dir: Output directory where downloaded files will be saved;
            defaults to ``None``, meaning files will be saved in the current directory.
        :type output_dir: str | os.PathLike | None

        :ivar str repo_url: URL of the GitHub repository.
        :ivar bool flatten_files: Whether to flatten the directory structure
            (i.e. pull the contents of all subdirectories into the root folder);
            defaults to ``False``.
        :ivar str | None output_dir: Output directory path; defaults to ``None``.
        :ivar str api_url: URL of the GitHub repository compatible with GitHub's REST API.
        :ivar str download_path: Pathname for downloading files.
        :ivar int total_files: Total number of files under the given directory.

        **Examples**::

            >>> from pyhelpers.ops import GitHubFileDownloader
            >>> from pyhelpers.dirs import delete_dir

            >>> output_dir = "tests/temp"

            >>> # Download a single file
            >>> repo_url = 'https://github.com/mikeqfu/pyhelpers/blob/master/tests/data/dat.csv'
            >>> downloader = GitHubFileDownloader(repo_url, output_dir=output_dir)

            >>> downloader.download()
            Downloaded to: "tests/temp/tests/data/dat.csv"
            1

            >>> # Download a directory
            >>> repo_url = 'https://github.com/mikeqfu/pyhelpers/blob/master/tests/data'
            >>> downloader = GitHubFileDownloader(repo_url, output_dir=output_dir)

            >>> downloader.download()
            Downloaded to: "tests/temp/tests/data/dat.7z"
            Downloaded to: "tests/temp/tests/data/dat.csv"
            Downloaded to: "tests/temp/tests/data/dat.feather"
            Downloaded to: "tests/temp/tests/data/dat.gold.parquet"
            Downloaded to: "tests/temp/tests/data/dat.gpkg"
            Downloaded to: "tests/temp/tests/data/dat.joblib"
            Downloaded to: "tests/temp/tests/data/dat.json"
            Downloaded to: "tests/temp/tests/data/dat.npz"
            Downloaded to: "tests/temp/tests/data/dat.ods"
            Downloaded to: "tests/temp/tests/data/dat.parquet"
            Downloaded to: "tests/temp/tests/data/dat.pickle"
            Downloaded to: "tests/temp/tests/data/dat.pickle.bz2"
            Downloaded to: "tests/temp/tests/data/dat.pickle.gz"
            Downloaded to: "tests/temp/tests/data/dat.pickle.xz"
            Downloaded to: "tests/temp/tests/data/dat.processed.pkl.xz"
            Downloaded to: "tests/temp/tests/data/dat.txt"
            Downloaded to: "tests/temp/tests/data/dat.xlsx"
            Downloaded to: "tests/temp/tests/data/dat.zip"
            18

            >>> downloader = GitHubFileDownloader(
            ...     repo_url, flatten_files=True, output_dir=output_dir)
            >>> downloader.download()
            Downloaded to: "tests/temp/dat.7z"
            Downloaded to: "tests/temp/dat.csv"
            Downloaded to: "tests/temp/dat.feather"
            Downloaded to: "tests/temp/dat.gold.parquet"
            Downloaded to: "tests/temp/dat.gpkg"
            Downloaded to: "tests/temp/dat.joblib"
            Downloaded to: "tests/temp/dat.json"
            Downloaded to: "tests/temp/dat.npz"
            Downloaded to: "tests/temp/dat.ods"
            Downloaded to: "tests/temp/dat.parquet"
            Downloaded to: "tests/temp/dat.pickle"
            Downloaded to: "tests/temp/dat.pickle.bz2"
            Downloaded to: "tests/temp/dat.pickle.gz"
            Downloaded to: "tests/temp/dat.pickle.xz"
            Downloaded to: "tests/temp/dat.processed.pkl.xz"
            Downloaded to: "tests/temp/dat.txt"
            Downloaded to: "tests/temp/dat.xlsx"
            Downloaded to: "tests/temp/dat.zip"
            18

            >>> delete_dir(output_dir, verbose=True)
            Confirm deletion of the directory "tests/temp/" (Not empty)?
             [No]|Yes: yes
            Deleting "tests/temp/" ... Done.
        """

        self.dir_out = ''
        self.repo_url = repo_url
        self.flatten = flatten_files

        # Use Path for robust directory handling
        self.output_dir = pathlib.Path(output_dir) if output_dir else pathlib.Path.cwd()

        # Create a URL that is compatible with GitHub's REST API
        self.api_url, self.download_path = self.create_url(self.repo_url)

        # Initialize the total number of files under the given directory
        self.total_files = 0

        # Create a private opener to avoid global side effects; its SSL context trusts the
        # system's certificate store plus the `certifi` bundle (if installed), which avoids
        # "unable to get issuer certificate" errors when a root CA is missing locally
        try:
            import certifi
        except ImportError:  # `certifi` is optional here
            certifi = None

        ssl_context = ssl.create_default_context()
        if certifi is not None:
            ssl_context.load_verify_locations(cafile=certifi.where())

        # Create a private opener to avoid global side effects
        user_agent_strings = _load_package_data("user-agent-strings.json")
        random_ua = secrets.choice(list(user_agent_strings.values()))[0]  # Example selection
        self.opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl_context))
        self.opener.addheaders = [('User-Agent', random_ua)]

    @classmethod
    def create_url(cls, url):
        # noinspection PyShadowingNames
        """
        Creates a URL compatible with GitHub's REST API from the given URL.

        Handles *blob* or *tree* paths.

        :param url: URL.
        :type url: str
        :return: Tuple containing the URL of the GitHub repository and the pathname
            for downloading a file.
        :rtype: tuple

        **Examples**::

            >>> from pyhelpers.ops import GitHubFileDownloader
            >>> main_page = 'https://github.com/mikeqfu'
            >>> output_dir = "tests/temp"
            >>> url = f'{main_page}/pyhelpers/blob/master/tests/data/dat.csv'
            >>> downloader = GitHubFileDownloader(url, output_dir=output_dir)
            >>> api_url, download_path = downloader.create_url(url)
            >>> api_url
            'https://api.github.com/repos/mikeqfu/pyhelpers/contents/tests/data/dat.csv?ref=mas...
            >>> download_path
            'tests/data/dat.csv'
            >>> url = f'{main_page}/smart-home-product-reviews-analysis/tree/master/demos'
            >>> downloader = GitHubFileDownloader(url, output_dir=output_dir)
            >>> api_url, download_path = downloader.create_url(url)
            >>> api_url
            'https://api.github.com/repos/mikeqfu/smart-home-product-reviews-analysis/contents/...
            >>> download_path
            'demos'
        """

        # Simplified but robust patterns
        repo_only_pattern = re.compile(r'https://github\.com/[^/]+/[^/]+/?$')
        # Match /blob/ or /tree/, then capture the branch name until the next slash
        re_branch = re.compile(r"/(?P<type>tree|blob)/(?P<ref>[^/]+)")

        # Check if the given URL is a complete url to a GitHub repo.
        if re.match(repo_only_pattern, url.strip()):
            raise ValueError("URL points to a root repository. Use 'git clone' instead.")

        # Extract the branch name from the given url (e.g. master)
        match = re_branch.search(url)
        if not match:
            raise ValueError(f"Could not parse GitHub branch structure from: '{url}'")

        # The internal path starts after the branch name (plus the following slash)
        path_start_index = match.end()
        # Clean up the path (remove leading slashes if they exist)
        download_path = url[path_start_index:].strip('/')

        # Build API URL
        base_api = url[:match.start()].replace('github.com', 'api.github.com/repos', 1)
        ref = match.group('ref')

        api_url = f'{base_api}/contents/{download_path}?ref={ref}'

        return api_url, download_path

    @classmethod
    def check_url(cls, url):
        """
        Checks if the scheme of the provided ``url`` is valid.

        :param url: The target URL.
        :type url: str

        .. seealso::

            - Examples for :meth:`GitHubFileDownloader.download()
              <pyhelpers.ops.GitHubFileDownloader.download>`.
        """

        parsed_url = _check_url_scheme(url, allowed_schemes=['https'])

        if 'github' not in parsed_url.netloc.lower():
            raise ValueError(
                f"Incorrect network location for GitHub repositories: '{parsed_url.netloc}'.")

    def download_single_file(self, file_url, dir_out):
        """
        Downloads a single file from the specified ``file_url`` to the ``dir_out`` directory.

        :param file_url: URL of the file to be downloaded.
        :type file_url: str
        :param dir_out: Directory path where the downloaded file will be saved.
        :type dir_out: str

        .. seealso::

            - Examples for :meth:`GitHubFileDownloader.download()
              <pyhelpers.ops.GitHubFileDownloader.download>`.
        """

        self.check_url(file_url)

        # Download the file
        with self.opener.open(file_url, timeout=30) as response, open(dir_out, 'wb') as f:  # nosec
            shutil.copyfileobj(response, f)

        if self.flatten:
            dir_out_ = os.path.basename(dir_out)
            if self.output_dir == os.path.relpath(os.getcwd()):
                print(f"Downloaded to: {_format_display_path(dir_out_)}")
            else:
                print(
                    f"Downloaded to: "
                    f"{_format_display_path(os.path.join(self.output_dir, dir_out_))}")

        else:
            print(f"Downloaded to: {_format_display_path(dir_out)}")

    def _get_response(self, api_url_local):
        with self.opener.open(api_url_local, timeout=30) as response:  # nosec
            data = json.load(response)  # Download files according to the response

        # If the data is a file, download it as one.
        if isinstance(data, dict) and data["type"] == "file":
            try:  # Download the file
                self.download_single_file(
                    data["download_url"], os.path.join(self.dir_out, data['name']))
                self.total_files += 1

                return self.total_files

            except KeyboardInterrupt as e:
                _print_failure_message(e, prefix="Error: Got interrupted for")

        # If the data is a directory, download all files in it
        for file in data:
            file_url, file_path = file["download_url"], file["path"]
            path = os.path.basename(file_path) if self.flatten else file_path
            path = os.path.join(self.output_dir, path)

            # Create a directory if it does not exist
            if os.path.dirname(path) != '':
                os.makedirs(os.path.dirname(path), exist_ok=True)

            if file_url is not None:  # Download the file if it is not a directory
                # file_name = file["name"]
                try:
                    self.download_single_file(file_url, path)
                    self.total_files += 1
                except KeyboardInterrupt:
                    print("Got interrupted.")

            else:  # If a directory, recursively download it
                try:
                    self.api_url, self.download_path = self.create_url(file["html_url"])
                    self.download(self.api_url)

                except Exception as e:
                    _print_failure_message(e, prefix="Error:")
                    print(f"{file['html_url']} may not be a file or a directory.")

        return None

    def download(self, api_url=None):
        """
        Downloads files from the specified GitHub ``api_url``.

        :param api_url: GitHub API URL for downloading files; defaults to ``None``.
        :type api_url: str | None
        :return: Total number of files downloaded under the given directory.
        :rtype: int

        **Examples**::

            >>> from pyhelpers.ops import GitHubFileDownloader
            >>> from pyhelpers.dirs import delete_dir
            >>> import tempfile
            >>> test_output_dir = tempfile.mkdtemp()
            >>> test_url = "https://github.com/mikeqfu/pyhelpers/blob/master/tests/data"
            >>> downloader = GitHubFileDownloader(test_url, output_dir=test_output_dir)
            >>> downloader.download()
            Downloaded to: "<TEMP_DIR>/tests/data/csr_mat.npz"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.csv"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.feather"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.joblib"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.json"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.ods"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.pickle"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.pickle.bz2"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.pickle.gz"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.pickle.xz"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.txt"
            Downloaded to: "<TEMP_DIR>/tests/data/dat.xlsx"
            Downloaded to: "<TEMP_DIR>/tests/data/zipped.7z"
            Downloaded to: "<TEMP_DIR>/tests/data/zipped.txt"
            Downloaded to: "<TEMP_DIR>/tests/data/zipped.zip"
            >>> delete_dir(test_output_dir, confirmation_required=False, verbose=True)
            Deleting "<TEMP_DIR>/" ... Done.
        """

        # Update `api_url` if it is not specified
        api_url_local = self.api_url if api_url is None else api_url

        self.check_url(api_url_local)

        # Update output directory if flatten is not specified
        if self.flatten:
            self.dir_out = self.output_dir
        elif len(self.download_path.split(".")) == 0:
            self.dir_out = os.path.join(self.output_dir, self.download_path)
        else:
            self.dir_out = os.path.join(
                self.output_dir, os.path.sep.join(self.download_path.split("/")[:-1]))

        # Make a directory with the name which is taken from the actual repo
        os.makedirs(self.dir_out, exist_ok=True)

        # Get response from GitHub response
        try:
            self._get_response(api_url_local=api_url_local)

        except urllib.error.URLError as e:
            print(f"URL error occurred: {e.reason}")
            print("Cannot get response from GitHub API. Please check the `url` or try again later.")

        except Exception as e:
            _print_failure_message(e, prefix="Error:", raise_error=True)

        return self.total_files
