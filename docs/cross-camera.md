# Cross-Camera Association & Re-Identification Subsystem

## 1. System Purpose & Architecture
Monitors entity movements and correlations across adjacent cameras along the border perimeter. IBVAP corroborates active incidents across camera networks without claiming absolute personal identification.

```text
PERSON DETECTION
      ↓
TRACK (TrackObject)
      ↓
PERSON CROP (x1, y1, x2, y2)
      ↓
RE-ID QUALITY GATE (Size, Blur, Aspect Ratio, Confidence)
      ↓
RE-ID FEATURE EXTRACTION (ColorSpatialHist / OSNet)
      ↓
L2-NORMALIZED EMBEDDING VECTOR
      ↓
CANDIDATE SEARCH (Adjacent Active Cameras)
      ↓
CAMERA TOPOLOGY FILTER (configs/zones.yaml)
      ↓
TRANSITION TIME WINDOW FILTER ([min_s, max_s])
      ↓
MOVEMENT DIRECTION CONSISTENCY FILTER
      ↓
COSINE SIMILARITY CALCULATION
      ↓
CROSS-CAMERA ASSOCIATION RESULT (CrossCameraAssociationResult)
      ↓
THREAT FUSION CONTEXT SIGNAL (has_cross_camera = True)
```

---

## 2. Technical Honesty & Identity Reporting Rule
> [!IMPORTANT]
> The system **NEVER** outputs *"Confirmed same person"*.  
> It strictly outputs: **`"Possible same-person association"`** accompanied by:
> - Source and Destination Camera IDs
> - Elapsed transition delta (`time_delta_seconds`)
> - Visual appearance similarity score (`appearance_similarity`)
> - Association confidence metric (`association_confidence`)

---

## 3. Re-ID Quality Gate (`apps/inference/reid/quality.py`)
Before extracting appearance vectors, crops are evaluated to prevent false positives caused by distant or blurred subjects:
- **Minimum Dimensions:** `min_width >= 32px`, `min_height >= 64px`
- **Plausible Person Aspect Ratio:** `0.15 <= (width / height) <= 1.2`
- **Minimum Detection Confidence:** `>= 0.45`
- **Motion Blur Check:** Laplacian variance `>= 15.0`

If the quality gate fails, the system safely falls back to spatial and topological reasoning without generating ungrounded embeddings.

---

## 4. Appearance Embedding Providers (`apps/inference/reid/similarity.py`)
- **`ColorSpatialHistReIDProvider`**: Fast, CPU-friendly edge feature extractor splitting the body vertically into 3 zones (Head, Torso, Legs) in HSV color space to produce a 48-dimensional L2-normalized vector.
- **`TorchOSNetReIDProvider`**: Deep feature extractor using OSNet/ResNet architectures when PyTorch is available, with automatic device resolution (`cuda:0` / `cpu`).
- **`MockReIDProvider`**: Deterministic synthetic vector generator for unit test validation.

---

## 5. Camera Topology & Spatio-Temporal Filtering (`apps/inference/reid/camera_graph.py`)
Loaded directly from `configs/zones.yaml`:
1. **Adjacency Check:** Only cameras sharing a physical corridor (e.g. `CAM-01 -> CAM-02`) are evaluated.
2. **Transition Window Validation:**
   - $\Delta t < t_{min}$: Flagged as `Transition too fast` (physically impossible speed).
   - $\Delta t > t_{max}$: Flagged as `Transition too slow` (outside corridor association window).
   - $t_{min} \le \Delta t \le t_{max}$: Validated transition window.
3. **Direction Consistency:** Validates that the entity's approach direction matches the physical corridor vector.
4. **Offline Node Handling:** If a camera node goes offline, the graph degrades gracefully without halting pipeline processing.

---

## 6. Association Data Model
```python
class CrossCameraAssociationResult(BaseModel):
    association_id: str
    source_camera: str
    source_track: str
    source_timestamp: Optional[float]
    target_camera: str
    target_track: str
    target_timestamp: Optional[float]
    time_delta_seconds: float
    appearance_similarity: float
    topology_score: float
    direction_score: float
    spatial_score: float
    association_confidence: float
    status: str  # associated | rejected_topology | rejected_time | rejected_appearance | camera_offline
    reasons: List[str]
    human_explanation: str
    is_associated: bool
    metadata: Dict[str, Any]
```
