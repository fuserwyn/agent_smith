"""Entry point of the worker process: ``python -I -S <this file>``.

``-I`` keeps the script's directory off ``sys.path``, so the package's parent directory is *appended* (after the
standard library: nothing can shadow a stdlib module) before the package is imported.
"""

import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sandbox_worker.worker import Worker  # noqa: E402

if __name__ == "__main__":
    Worker.main()
