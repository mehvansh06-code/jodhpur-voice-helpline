import sys
from pathlib import Path
import pytest

# Add project root to sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from app.config import settings
from app.db import init_db
from app.seed import seed_database

@pytest.fixture(scope="session", autouse=True)
def setup_test_db(tmp_path_factory):
    temp_dir = tmp_path_factory.mktemp("test_db")
    test_db_path = str(temp_dir / "test_helpline.db")
    old_db_path = settings.db_path
    settings.db_path = test_db_path
    init_db()
    seed_database()
    yield
    settings.db_path = old_db_path
