from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
    tg_id: int = 0


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tg_id: int
    created_at: datetime
    banned_at: datetime | None
