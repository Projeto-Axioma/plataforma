from pydantic import BaseModel, ConfigDict


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StrictORMResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
