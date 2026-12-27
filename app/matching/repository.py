from sqlalchemy import select
from sqlalchemy.orm import Session

from app.matching.models import Factor, FactorWeight


def load_weights(session: Session) -> dict[Factor, int]:
    return {row.factor: row.weight for row in session.scalars(select(FactorWeight))}
