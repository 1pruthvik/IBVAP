"""Zone and virtual fence manager for cameras using YAML configurations."""
import os
import yaml
from typing import Dict, List, Optional, Tuple
from .schemas import (
    CameraZonesConfig,
    RestrictedZoneConfig,
    VirtualFenceConfig,
)
from .geometry import (
    point_in_polygon,
    point_to_line_segment_distance,
)


class ZoneManager:
    """Manages restricted polygon zones and virtual fences for all cameras."""

    def __init__(self, config_path_or_dict: Optional[object] = None):
        self.camera_configs: Dict[str, CameraZonesConfig] = {}
        self.topology: Dict[str, List[str]] = {}
        self.transition_times: Dict[str, Tuple[float, float]] = {}
        
        if config_path_or_dict is not None:
            if isinstance(config_path_or_dict, str):
                self.load_from_file(config_path_or_dict)
            elif isinstance(config_path_or_dict, dict):
                self.load_from_dict(config_path_or_dict)

    def load_from_file(self, file_path: str):
        """Load zone and topology settings from a YAML file."""
        if not os.path.exists(file_path):
            return
        with open(file_path, "r") as f:
            data = yaml.safe_load(f) or {}
            self.load_from_dict(data)

    def load_from_dict(self, data: dict):
        """Parse dictionary structure conforming to configs/zones.yaml."""
        zones_data = data.get("zones", {})
        for cam_id, cam_spec in zones_data.items():
            restricted = []
            for poly_spec in cam_spec.get("restricted_polygons", []):
                restricted.append(
                    RestrictedZoneConfig(
                        name=poly_spec.get("name", "Restricted Area"),
                        points=[(float(p[0]), float(p[1])) for p in poly_spec.get("points", [])],
                        severity_multiplier=float(poly_spec.get("severity_multiplier", 1.0)),
                    )
                )

            virtual_fences = []
            for fence_spec in cam_spec.get("virtual_fences", []):
                line_pts = fence_spec.get("line", [[0, 0], [0, 0]])
                virtual_fences.append(
                    VirtualFenceConfig(
                        name=fence_spec.get("name", "Virtual Fence"),
                        line=(
                            (float(line_pts[0][0]), float(line_pts[0][1])),
                            (float(line_pts[1][0]), float(line_pts[1][1])),
                        ),
                        trigger_direction=fence_spec.get("trigger_direction", "down"),
                        proximity_threshold_pixels=float(fence_spec.get("proximity_threshold_pixels", 80.0)),
                    )
                )

            self.camera_configs[cam_id] = CameraZonesConfig(
                camera_id=cam_id,
                restricted_polygons=restricted,
                virtual_fences=virtual_fences,
            )

        # Topology information
        topo = data.get("topology", {})
        self.topology = topo.get("adjacent_cameras", {})
        raw_tt = topo.get("expected_transition_time_seconds", {})
        self.transition_times = {
            k: (float(v[0]), float(v[1])) for k, v in raw_tt.items() if len(v) == 2
        }

    def get_camera_config(self, camera_id: str) -> Optional[CameraZonesConfig]:
        """Retrieve zone configuration for a specific camera."""
        return self.camera_configs.get(camera_id)

    def check_restricted_zones(
        self, camera_id: str, foot_point: Tuple[float, float]
    ) -> Tuple[bool, Optional[str], float]:
        """Check if ground contact point is inside any restricted polygon for the camera.
        
        Returns:
            (in_restricted_zone, zone_name, severity_multiplier)
        """
        cam_conf = self.camera_configs.get(camera_id)
        if not cam_conf:
            return False, None, 1.0

        for zone in cam_conf.restricted_polygons:
            if point_in_polygon(foot_point, zone.points):
                return True, zone.name, zone.severity_multiplier

        return False, None, 1.0

    def check_fence_proximity(
        self, camera_id: str, foot_point: Tuple[float, float]
    ) -> Tuple[bool, Optional[float], Optional[VirtualFenceConfig]]:
        """Calculate distance to closest virtual fence line and check proximity.
        
        Returns:
            (is_near_fence, distance_to_fence, closest_fence_config)
        """
        cam_conf = self.camera_configs.get(camera_id)
        if not cam_conf or not cam_conf.virtual_fences:
            return False, None, None

        min_dist = float("inf")
        closest_fence: Optional[VirtualFenceConfig] = None

        for fence in cam_conf.virtual_fences:
            dist, _ = point_to_line_segment_distance(foot_point, fence.line)
            if dist < min_dist:
                min_dist = dist
                closest_fence = fence

        if closest_fence is not None:
            is_near = min_dist <= closest_fence.proximity_threshold_pixels
            return is_near, round(min_dist, 2), closest_fence

        return False, None, None
