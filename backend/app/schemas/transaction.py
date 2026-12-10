from datetime import date, datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# R1 000 000 000 in cents: far beyond any real use, but it stops typos like an
# extra pair of zeros from turning into a nonsense balance.
MAX_AMOUNT_CENTS = 100_000_000_000

Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]


class TransactionCreate(BaseModel):
    amount_cents: int = Field(ge=-MAX_AMOUNT_CENTS, le=MAX_AMOUNT_CENTS)
    occurred_on: date
    description: Description
    category_id: int | None = None

    @model_validator(mode="after")
    def amount_is_not_zero(self) -> Self:
        if self.amount_cents == 0:
            raise ValueError("amount_cents can't be zero")
        return self


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount_cents: int
    occurred_on: date
    description: str
    category_id: int | None
    created_at: datetime
    updated_at: datetime
