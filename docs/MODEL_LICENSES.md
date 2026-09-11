# IBVAP Model Licensing & Compliance Report

**Platform**: Intelligent Border Video Analytics Platform (IBVAP)  
**Date**: September 2026  
**Auditor**: ML/CV Engineering Agent  
**Status**: Verified Clean

---

## 1. Model Licensing Matrix

| MODEL | SOURCE | LICENSE | COMMERCIAL USE | REDISTRIBUTION | NOTES |
|---|---|---|---|---|---|
| **YOLO11 Nano** (`yolo11n.pt`, `yolo11n.onnx`) | [Ultralytics Official Release](https://github.com/ultralytics/ultralytics) | AGPL-3.0 | Yes (under AGPL-3.0 compliance or commercial license) | Yes (source disclosure required for AGPL) | SOTA object detector with native letterboxed preprocessing. |
| **OSNet x0.25** (`osnet_x0_25_msmt17.pth`) | [Kaiyang Zhou / Deep-Person-ReID](https://github.com/KaiyangZhou/deep-person-reid) (Hugging Face) | MIT License | Permitted | Permitted | Permissive MIT license, suitable for edge deployment. |
| **OSNet-AIN x1.0** (`osnet_ain_x1_0_msmt17.pth`) | [Kaiyang Zhou / Deep-Person-ReID](https://github.com/KaiyangZhou/deep-person-reid) (Hugging Face) | MIT License | Permitted | Permitted | Permissive MIT license, optimal for server/GPU deployment. |
| **YuNet Face Detector** (`face_detection_yunet_2023mar.onnx`) | [OpenCV Zoo](https://github.com/opencv/opencv_zoo) | Apache-2.0 | Permitted | Permitted | Official OpenCV deep learning face detector with 5 landmark points. |
| **SFace Face Recognizer** (`face_recognition_sface_2021dec.onnx`) | [OpenCV Zoo](https://github.com/opencv/opencv_zoo) | Apache-2.0 | Permitted | Permitted | Official OpenCV deep learning face appearance embedder. |
| **Awiros Indian ANPR / EasyOCR** (`en_dict.txt`) | [Awiros / Hugging Face](https://huggingface.co/Awiros/anpr-ocr) & [JaidedAI](https://github.com/JaidedAI/EasyOCR) | Apache-2.0 / Apache-2.0 | Permitted | Permitted | Real character extraction with Indian state code regex validation. |

---

## 2. Compliance & Ethical Boundaries

1. **Non-Biometric Identification Policy**:
   - IBVAP explicitly restricts face and appearance embeddings to **probabilistic cross-camera association** (*"Possible same-person association"*).
   - System **NEVER** claims *"Confirmed Identity"* from embedding similarity alone.
   - No external civilian identity database lookup or facial indexing without authorized warrant integration.
2. **Offline Air-Gapped Operation**:
   - Model weights are pre-downloaded and verified with SHA256 checksums in `models/model_manifest.yaml`.
   - Zero runtime telemetry, cloud pings, or internet access during production execution.
3. **Auditability**:
   - Any missing or failed model weights cause immediate degradation to explicit `UNAVAILABLE` or `DEGRADED` status without silent fallbacks to fabricated predictions.
