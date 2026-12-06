"""`tests` must resolve to this folder on any host.

Colab ships an unrelated top-level `tests` package in dist-packages. Without
`tests/__init__.py` ours is a namespace package, which loses to any regular
package on sys.path, and `from tests.css_helpers import ...` fails.
"""

from __future__ import annotations

from pathlib import Path

import tests


def test_tests_is_this_regular_package() -> None:
    assert tests.__file__ is not None
    assert Path(tests.__file__).resolve().parent == Path(__file__).parent
