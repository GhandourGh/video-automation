import pytest

from vam.budget import BudgetGuard
from vam.config import BudgetCfg, Config
from vam.db import DB


@pytest.fixture
def cfg(tmp_path):
    c = Config()
    c.data_dir = tmp_path
    c.render.width, c.render.height, c.render.fps = 320, 180, 10  # fast renders in tests
    return c


@pytest.fixture
def db(cfg):
    return DB(cfg.db_path)


@pytest.fixture
def guard(db):
    return BudgetGuard(db, BudgetCfg(monthly_cap=1.0, daily_cap=0.5, per_video_cap=0.2, max_videos_per_day=3))
