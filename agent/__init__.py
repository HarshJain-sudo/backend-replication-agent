"""
Backend Replication Agent

An intelligent system that analyzes web applications through HAR files
and generates complete, production-ready backends.
"""

__version__ = "1.0.0"
__author__ = "Backend Replication Agent Team"

from agent.har_parser import HARParser
from agent.api_inference import APIInferenceEngine
from agent.schema_inference import SchemaInferenceEngine
from agent.business_logic_detector import BusinessLogicDetector

__all__ = [
    "HARParser",
    "APIInferenceEngine",
    "SchemaInferenceEngine",
    "BusinessLogicDetector",
]

