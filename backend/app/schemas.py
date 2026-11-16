from pydantic import BaseModel, Field

class PairReturn(BaseModel):
    base: str
    quote: str
    reference: float = Field(gt=0, allow_inf_nan=False)
    close: float = Field(gt=0, allow_inf_nan=False)

class Calculation(BaseModel):
    pairs: list[PairReturn] = Field(min_length=28, max_length=28)
    baseline: str = 'basket'

