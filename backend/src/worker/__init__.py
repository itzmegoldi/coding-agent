"""
This is the worker package

This package provides code to listen to a queue and process the messages present in that.
This package should typically not be imported and reused
"""

from src.worker.tasks.health_check import health_check

__all__ = ["health_check"]
