from typing import Optional

from pydantic import BaseModel, Field


class TestingModules(BaseModel):
    security: bool = True
    functional: bool = True


class WebScanCreate(BaseModel):
    website_url: str
    page_limit: int = Field(default=25, ge=1, le=100)
    crawl_depth: int = Field(default=2, ge=0, le=5)
    testing_modules: TestingModules = Field(default_factory=TestingModules)
    authorized: bool = True
