"""Load domain."""

# Expose the load pipeline as the package-level entry point.
from source.load.load_pipeline import run_load_pipeline

__all__ = ["run_load_pipeline"]
