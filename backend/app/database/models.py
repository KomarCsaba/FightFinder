"""Import every model module so Base.metadata is complete (Alembic, tests)."""

from app.modules.auth import models as auth  # noqa: F401
from app.modules.geography import models as geography  # noqa: F401
from app.modules.gyms import models as gyms  # noqa: F401
from app.modules.notifications import models as notifications  # noqa: F401
from app.modules.planner import models as planner  # noqa: F401
from app.modules.pricing import models as pricing  # noqa: F401
from app.modules.quality import models as quality  # noqa: F401
from app.modules.schedules import models as schedules  # noqa: F401
from app.modules.sports import models as sports  # noqa: F401
