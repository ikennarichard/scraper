from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl


class JobPosting(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    id: int
    title: str = Field(min_length=1)
    url: HttpUrl
    posted_at: AwareDatetime
    company: str | None = None
    yc_batch: str | None = None # YC batch is optional because some companies may not be YC-backed
    role: str | None = None
    source_domain: str | None = None
