from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.database import get_db
from app.db.models import Prediction
from app.db import repository as repo

router = APIRouter()


@router.get("")
async def get_accuracy(db: AsyncSession = Depends(get_db)):
    """Overall model accuracy statistics."""
    stats = await repo.get_prediction_accuracy(db)

    # Over/under accuracy
    ou_result = await db.execute(
        select(
            func.count(Prediction.id),
            func.sum(Prediction.over25_correct.cast(type_=None)),
        ).where(Prediction.over25_correct.isnot(None))
    )
    ou_row = ou_result.one()
    ou_total = ou_row[0] or 0
    ou_correct = int(ou_row[1] or 0)

    return {
        **stats,
        "over25_accuracy": round(ou_correct / ou_total * 100, 1) if ou_total else 0.0,
        "over25_evaluated": ou_total,
    }
