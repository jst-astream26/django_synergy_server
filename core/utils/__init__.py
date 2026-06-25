###__init__.py was created so that Python treats the folder as a package.Without __init__.py Python would treat core/utils/ as a normal folder, not a Python package.
##Then imports like this would fail: from core.utils import something

from .utils import get_shift_for_dt
