"""core package — Greenwood Fire Safety Simulator."""
from .simulator import DataSimulator, ZONES, ZONE_MAP, AlertRecord
from .detection import evaluate_zone, DetectionResult
from . import database
