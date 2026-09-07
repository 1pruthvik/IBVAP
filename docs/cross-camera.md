# Cross-Camera Association & Re-ID

## Purpose
Monitors entity transitions between adjacent cameras along the border perimeter to corroborate active incidents and correlate tracks across blind spots.

## Key Decision Factors
1. **Camera Topology Adjacency**: Checks whether source and target cameras are physically connected via `configs/zones.yaml` topology.
2. **Transition Time Window**: Validates whether elapsed transition time falls within physically plausible boundaries `[min_seconds, max_seconds]`.
3. **Appearance Similarity**: Computes cosine similarity between extracted feature embeddings (via `ReIDProvider`).

## Re-ID Abstraction
- `ReIDProvider` (Abstract Base Class): Interface for deep learning feature extraction.
- `ColorHistReIDProvider`: Lightweight edge-compatible HSV color histogram extractor.
- `MockReIDProvider`: Deterministic testing provider clearly labeled as mock/development.

## Output Contract
- Machine Reason: `topology_match`, `valid_transition_time`, `appearance_similarity`.
- Human Explanation: **"Possible same-person association"** (probabilistic, not an absolute claim).
