
from pydantic import BaseModel, Field


class ComplaintCreateRequest(BaseModel):
    parlour_id: int = Field(gt=0)
    text: str = Field(
        min_length=10,
        max_length=500
    )
