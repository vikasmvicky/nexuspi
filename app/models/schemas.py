from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Any, Optional
from enum import Enum

class SourceType(str, Enum):
    CATALOG="catalog"; WEBSITE="website"; SPECIFICATION="specification"; CSV="csv"

class FieldSource(str, Enum):
    EXTRACTED="extracted"; INFERRED="inferred"; DEFAULT="default"; MANUAL="manual"

class Severity(str, Enum):
    CRITICAL="critical"; WARNING="warning"; INFO="info"

class EnrichmentRequest(BaseModel):
    name: str = Field(..., min_length=1)
    description: str = ""
    mfg_part_num: str = ""
    brand_hint: str = ""
    manufacturer_hint: str = ""
    source_type: SourceType = SourceType.CATALOG

class ExtractedField(BaseModel):
    key: str; label: str; value: Any; unit: str = ""
    raw_match: str = ""; confidence: float = 0.0
    source: FieldSource = FieldSource.EXTRACTED
    explanation: str = ""; group: str = "General"

class Classification(BaseModel):
    name: str = "Unclassified"; unspsc_code: Optional[str] = None
    path: str = "Uncategorized"; confidence: float = 0.0
    source: FieldSource = FieldSource.DEFAULT; explanation: str = ""

class ValidationIssue(BaseModel):
    field: str; severity: Severity; rule: str; message: str; suggestion: str = ""

class ValidationResult(BaseModel):
    issues: list[ValidationIssue] = Field(default_factory=list)
    score: float = 100.0

class EnrichmentResult(BaseModel):
    id: str; name: str; mfg_part_num: str = ""
    original_text: str = ""; classification: Classification
    brand: str = ""; manufacturer: str = ""
    fields: list[ExtractedField] = Field(default_factory=list)
    validation: ValidationResult = Field(default_factory=ValidationResult)
    overall_confidence: float = 0.0; quality_score: float = 0.0
    enriched_at: str = ""; pipeline_latency_ms: float = 0.0

class BatchResponse(BaseModel):
    results: list[EnrichmentResult]; total: int; failed: int
    avg_confidence: float; avg_validation_score: float; processing_time_ms: float