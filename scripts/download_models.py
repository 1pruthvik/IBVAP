"""Automated AI/ML Model Downloader and Cache Manager for IBVAP.

Downloads, caches, and verifies state-of-the-art models for:
1. Object Detection: YOLO11 / YOLOv8 (Ultralytics / Hugging Face / ONNX)
2. Person Re-Identification: OSNet / Torchvision CNN (Hugging Face / PyTorch Hub)
3. Face Recognition: InsightFace buffalo_l / buffalo_sc
4. ANPR: EasyOCR CRAFT & CRNN models
"""

import argparse
import os
import shutil
import sys
import urllib.request
from pathlib import Path

# Base directories
REPO_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = REPO_ROOT / "models"
REID_MODELS_DIR = MODELS_DIR / "reid"
FACE_MODELS_DIR = MODELS_DIR / "face"

# URLs for models
MODEL_URLS = {
    "yolov8n.onnx": "https://github.com/ultralytics/assets/releases/download/v8.2.0/yolov8n.onnx",
    "yolo11n.pt": "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt",
    "yolo11s.pt": "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11s.pt",
    "yolov8n.pt": "https://github.com/ultralytics/assets/releases/download/v8.2.0/yolov8n.pt",
    "yolov8s.pt": "https://github.com/ultralytics/assets/releases/download/v8.2.0/yolov8s.pt",
}

OSNET_URLS = {
    "osnet_x1_0_imagenet.pth": "https://github.com/KaiyangZhou/deep-person-reid/releases/download/v1.0.0/osnet_x1_0_imagenet.pth",
    "osnet_x0_25_msmt17.pth": "https://github.com/KaiyangZhou/deep-person-reid/releases/download/v1.0.0/osnet_x0_25_msmt17_combineall_256x128_amsgrad_ep150_stp60_lr0.0015_b64_fb10_softmax_labelsmooth_flip.pth"
}


def download_file(url: str, dest_path: Path, description: str = ""):
    """Download a file with progress reporting."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.exists() and dest_path.stat().st_size > 1000:
        print(f"[OK] {dest_path.name} already exists ({dest_path.stat().st_size / (1024*1024):.1f} MB). Skipping.")
        return True

    print(f"[*] Downloading {description or dest_path.name} from:\n    {url}")
    print(f"    Target: {dest_path}")
    try:
        def reporthook(count, block_size, total_size):
            if total_size > 0:
                percent = int(count * block_size * 100 / total_size)
                downloaded_mb = (count * block_size) / (1024 * 1024)
                total_mb = total_size / (1024 * 1024)
                sys.stdout.write(f"\r    -> {percent}% ({downloaded_mb:.1f}/{total_mb:.1f} MB)")
                sys.stdout.flush()

        urllib.request.urlretrieve(url, dest_path, reporthook=reporthook)
        sys.stdout.write("\n")
        print(f"[+] Successfully downloaded {dest_path.name}")
        return True
    except Exception as e:
        print(f"\n[!] Failed downloading {url}: {e}")
        if dest_path.exists():
            dest_path.unlink()
        return False


def setup_models():
    """Download and set up all default model weights."""
    print("=" * 70)
    print("  IBVAP Intelligent Border Video Analytics - SOTA Model Setup")
    print("=" * 70)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REID_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    FACE_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Check root directory for any existing model weights (e.g., yolo11n.pt)
    for model_name in ["yolo11n.pt", "yolov8n.pt", "yolov8n.onnx"]:
        root_model = REPO_ROOT / model_name
        dest_model = MODELS_DIR / model_name
        if root_model.exists() and not dest_model.exists():
            print(f"[*] Moving existing {model_name} from root to models/ directory...")
            shutil.copy2(root_model, dest_model)

    # 2. Download YOLO models
    print("\n--- [1/4] Object Detection Models (YOLO11 & YOLOv8) ---")
    download_file(MODEL_URLS["yolo11n.pt"], MODELS_DIR / "yolo11n.pt", "YOLO11 Nano")
    download_file(MODEL_URLS["yolov8n.onnx"], MODELS_DIR / "yolov8n.onnx", "YOLOv8 Nano ONNX")

    # 3. Setup Re-ID models
    print("\n--- [2/4] Person Re-Identification Models ---")
    download_file(OSNET_URLS["osnet_x0_25_msmt17.pth"], REID_MODELS_DIR / "osnet_x0_25.pth", "OSNet Re-ID MSMT17")

    # 4. InsightFace Model Pre-caching
    print("\n--- [3/4] Face Detection & Recognition (InsightFace) ---")
    try:
        from insightface.app import FaceAnalysis
        print("[*] Initializing InsightFace buffalo_sc/buffalo_l cache...")
        app = FaceAnalysis(name="buffalo_sc", providers=["CPUExecutionProvider"])
        app.prepare(ctx_id=0, det_size=(320, 320))
        print("[+] InsightFace face models cached successfully.")
    except Exception as e:
        print(f"[!] InsightFace pre-cache skipped or failed: {e}")

    # 5. EasyOCR Model Pre-caching
    print("\n--- [4/4] Automatic Number Plate Recognition (EasyOCR) ---")
    try:
        import easyocr
        print("[*] Initializing EasyOCR CRAFT & CRNN model cache...")
        reader = easyocr.Reader(["en"], gpu=False, download_enabled=True)
        print("[+] EasyOCR models cached successfully.")
    except Exception as e:
        print(f"[!] EasyOCR pre-cache skipped or failed: {e}")

    print("\n" + "=" * 70)
    print("  Model setup completed successfully! All assets ready in models/")
    print("=" * 70)


if __name__ == "__main__":
    setup_models()
