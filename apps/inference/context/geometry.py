"""Geometric utilities for bounding boxes, polygon zones, and virtual fence lines."""
import math
from typing import List, Tuple, Optional


def get_bottom_center(bbox: Tuple[int, int, int, int]) -> Tuple[float, float]:
    """Calculate the bottom-center reference point of a bounding box.
    
    Rationale:
    In surveillance and border security video analytics, the bottom-center of the
    bounding box represents the object's ground-contact point (feet for person, tires
    for vehicle). This ground contact point is far more accurate for planar zone
    intersection and fence distance than the bbox centroid or top-left corner.
    
    bbox format: (x1, y1, x2, y2)
    """
    x1, y1, x2, y2 = bbox
    cx = float(x1 + x2) / 2.0
    cy = float(y2)
    return (cx, cy)


def point_in_polygon(point: Tuple[float, float], polygon: List[Tuple[float, float]]) -> bool:
    """Determine if a 2D point lies inside a polygon using ray-casting algorithm.
    
    Works with arbitrary convex and non-convex polygons without external dependencies.
    """
    if len(polygon) < 3:
        return False

    x, y = point
    n = len(polygon)
    inside = False

    p1x, p1y = polygon[0]
    for i in range(1, n + 1):
        p2x, p2y = polygon[i % n]
        if y > min(p1y, p2y):
            if y <= max(p1y, p2y):
                if x <= max(p1x, p2x):
                    if p1y != p2y:
                        x_inters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    if p1x == p2x or x <= x_inters:
                        inside = not inside
        p1x, p1y = p2x, p2y

    return inside


def point_to_line_segment_distance(
    point: Tuple[float, float],
    segment: Tuple[Tuple[float, float], Tuple[float, float]]
) -> Tuple[float, Tuple[float, float]]:
    """Compute shortest Euclidean distance from a point to a finite 2D line segment.
    
    Returns:
        (distance, closest_point_on_segment)
    """
    px, py = point
    (x1, y1), (x2, y2) = segment

    dx = x2 - x1
    dy = y2 - y1

    if dx == 0 and dy == 0:
        # Segment is a single point
        dist = math.hypot(px - x1, py - y1)
        return dist, (x1, y1)

    # Project point onto segment using parameter t: point = p1 + t * (p2 - p1)
    t = ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    
    # Clamp t to segment bounds [0, 1]
    t = max(0.0, min(1.0, t))
    
    closest_x = x1 + t * dx
    closest_y = y1 + t * dy
    
    distance = math.hypot(px - closest_x, py - closest_y)
    return distance, (closest_x, closest_y)


def signed_distance_to_line(
    point: Tuple[float, float],
    line_p1: Tuple[float, float],
    line_p2: Tuple[float, float]
) -> float:
    """Calculate signed perpendicular distance from point to infinite line passing through p1 and p2.
    
    Sign indicates which side of the line the point is on (useful for crossing detection).
    """
    x0, y0 = point
    x1, y1 = line_p1
    x2, y2 = line_p2
    
    num = (y2 - y1) * x0 - (x2 - x1) * y0 + x2 * y1 - y2 * x1
    den = math.hypot(y2 - y1, x2 - x1)
    if den == 0:
        return 0.0
    return num / den


def line_segments_intersect(
    seg1: Tuple[Tuple[float, float], Tuple[float, float]],
    seg2: Tuple[Tuple[float, float], Tuple[float, float]]
) -> bool:
    """Check if two line segments seg1 and seg2 intersect."""
    (x1, y1), (x2, y2) = seg1
    (x3, y3), (x4, y4) = seg2

    def ccw(ax, ay, bx, by, cx, cy):
        return (cy - ay) * (bx - ax) > (by - ay) * (cx - ax)

    return (
        ccw(x1, y1, x3, y3, x4, y4) != ccw(x2, y2, x3, y3, x4, y4) and
        ccw(x1, y1, x2, y2, x3, y3) != ccw(x1, y1, x2, y2, x4, y4)
    )
