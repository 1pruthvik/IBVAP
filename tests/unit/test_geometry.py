"""Unit tests for geometry algorithms and reference point calculations."""
import pytest
from apps.inference.context.geometry import (
    get_bottom_center,
    point_in_polygon,
    point_to_line_segment_distance,
    signed_distance_to_line,
    line_segments_intersect,
)


def test_get_bottom_center():
    # bbox: (x1, y1, x2, y2)
    bbox = (100, 200, 300, 600)
    bc = get_bottom_center(bbox)
    assert bc == (200.0, 600.0)


def test_point_in_polygon():
    # Square polygon from (100, 100) to (300, 300)
    polygon = [(100.0, 100.0), (300.0, 100.0), (300.0, 300.0), (100.0, 300.0)]

    # Point clearly inside
    assert point_in_polygon((200.0, 200.0), polygon) is True
    # Point outside
    assert point_in_polygon((50.0, 50.0), polygon) is False
    assert point_in_polygon((350.0, 200.0), polygon) is False
    assert point_in_polygon((200.0, 350.0), polygon) is False


def test_point_to_line_segment_distance():
    # Horizontal segment along y=400 from x=100 to x=500
    segment = ((100.0, 400.0), (500.0, 400.0))

    # Point directly above midpoint at (300, 300) -> distance should be 100
    dist, closest = point_to_line_segment_distance((300.0, 300.0), segment)
    assert pytest.approx(dist, 0.01) == 100.0
    assert pytest.approx(closest[0], 0.01) == 300.0
    assert pytest.approx(closest[1], 0.01) == 400.0

    # Point to the left of segment at (50, 400) -> closest is (100, 400), dist is 50
    dist_left, closest_left = point_to_line_segment_distance((50.0, 400.0), segment)
    assert pytest.approx(dist_left, 0.01) == 50.0
    assert closest_left == (100.0, 400.0)


def test_line_segments_intersect():
    seg1 = ((100.0, 100.0), (300.0, 300.0))
    seg2 = ((100.0, 300.0), (300.0, 100.0))
    seg3 = ((400.0, 400.0), (500.0, 500.0))

    assert line_segments_intersect(seg1, seg2) is True
    assert line_segments_intersect(seg1, seg3) is False
