from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class ConfigSource(BaseModel):
    name: str
    url: str
    rss: Optional[str] = None

class ConfigModels(BaseModel):
    relevance_check: str
    full_analysis: str

class ConfigSettings(BaseModel):
    output_path: str
    schedule: str
    skill_file: str
    seen_urls_file: str
    mock_mode: bool = False
    models: ConfigModels
    sources: List[ConfigSource]

class ArticleData(BaseModel):
    title: str
    source_name: str
    url: str
    pub_date: str = ""
    body_text: str = ""

class STEEPLESScore(BaseModel):
    score: int
    reasoning: str

class STEEPLESAnalysis(BaseModel):
    Social: STEEPLESScore
    Technological: STEEPLESScore
    Economic: STEEPLESScore
    Environment: STEEPLESScore
    Political: STEEPLESScore
    Legal: STEEPLESScore
    Ethical: STEEPLESScore
    Security: STEEPLESScore

class Implications(BaseModel):
    first_order: List[str]
    second_order: List[str]
    third_order: List[str]

class SignalAnalysis(BaseModel):
    title: str
    summary_points: List[str]
    steeples: STEEPLESAnalysis
    why_it_matters: List[str]
    implications: Implications
    uncertainties: List[str]
    commentary: str
    keywords: List[str]
