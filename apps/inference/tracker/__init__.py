"""Multi-object tracking module for IBVAP."""
from .schemas import TrackObject
from .tracker import SimpleTrackState

__all__ = ["TrackObject", "SimpleTrackState"]
