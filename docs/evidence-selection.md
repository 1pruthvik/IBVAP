# Best-Evidence Selection Engine

## Purpose
When a perimeter incident is visible across overlapping or adjacent cameras, the Best-Evidence Selection Engine automatically ranks candidate video feeds and presents the operator with the highest quality visual evidence.

## Quality Factors & Scoring Model
Normalized aggregate score in range `[0.0, 1.0]`:

1. **Object Resolution / Area (30% weight)**: Larger bounding box pixel area captures greater facial/clothing detail.
2. **Image Sharpness (25% weight)**: Laplacian variance on the object crop to detect blur from fast movement or poor focus.
3. **Detection Confidence (25% weight)**: Confidence score provided by the YOLO detector.
4. **Edge Margin / Clipping (10% weight)**: Penalizes objects truncated at image borders.
5. **Aspect Ratio Plausibility (10% weight)**: Validates standard humanoid proportion.

## Explainable Selection Reasons
The system provides clear justification for why a specific camera feed was chosen:
- `higher_object_visibility`
- `better_image_sharpness`
- `higher_detection_confidence`
- `unobstructed_frame_view`
