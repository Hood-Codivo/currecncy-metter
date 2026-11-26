from pydantic import BaseModel, Field, model_validator, ConfigDict

class PairOHLC(BaseModel):
    model_config = ConfigDict(extra='forbid')
    base: str
    quote: str
    reference: float = Field(gt=0, allow_inf_nan=False, description='Previous completed candle close')
    open: float = Field(gt=0, allow_inf_nan=False)
    high: float = Field(gt=0, allow_inf_nan=False)
    low: float = Field(gt=0, allow_inf_nan=False)
    close: float = Field(gt=0, allow_inf_nan=False)

    @model_validator(mode='after')
    def valid_range(self):
        if not self.low <= min(self.open,self.close) <= max(self.open,self.close) <= self.high:
            raise ValueError('OHLC must satisfy low <= open/close <= high')
        return self

class Calculation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    pairs: list[PairOHLC] = Field(min_length=28,max_length=28)
    baseline: str = 'basket'
