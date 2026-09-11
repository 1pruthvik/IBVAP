"""Production AI/ML Model Downloader, SHA256 Verifier & Manifest Manager for IBVAP.

Strict IBVAP Rules:
1. Downloads ONLY official approved model weights into specialized folders under models/
2. Verifies SHA256 hashes to prevent corruption or incomplete downloads.
3. Provides an '--offline-check' mode to verify that all models are locally cached.
4. Never downloads models automatically at application startup.
"""

import argparse
import hashlib
import os
import shutil
import sys
import urllib.request
import yaml
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = REPO_ROOT / "models"
MANIFEST_PATH = MODELS_DIR / "model_manifest.yaml"


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def download_file(url: str, dest_path: Path, expected_sha256: str = "", description: str = "") -> bool:
    """Download a file with progress reporting and optional SHA256 verification."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    if dest_path.exists() and dest_path.stat().st_size > 1000:
        if expected_sha256:
            current_sha = compute_sha256(dest_path)
            if current_sha.lower() == expected_sha256.lower():
                print(f"[OK] {dest_path.name} verified with SHA256 ({dest_path.stat().st_size / (1024*1024):.1f} MB).")
                return True
            else:
                print(f"[!] Hash mismatch for existing {dest_path.name}. Re-downloading...")
                dest_path.unlink()
        else:
            print(f"[OK] {dest_path.name} already exists ({dest_path.stat().st_size / (1024*1024):.1f} MB). Skipping.")
            return True

    print(f"[*] Downloading {description or dest_path.name}...")
    print(f"    Source: {url}")
    print(f"    Target: {dest_path}")
    try:
        def reporthook(count, block_size, total_size):
            if total_size > 0:
                percent = min(100, int(count * block_size * 100 / total_size))
                downloaded_mb = (count * block_size) / (1024 * 1024)
                total_mb = total_size / (1024 * 1024)
                sys.stdout.write(f"\r    -> {percent}% ({downloaded_mb:.1f}/{total_mb:.1f} MB)")
                sys.stdout.flush()

        req = urllib.request.Request(url, headers={"User-Agent": "IBVAP-Model-Downloader/1.0"})
        with urllib.request.urlopen(req) as response, open(dest_path, "wb") as out_file:
            total_size = int(response.info().get("Content-Length", -1))
            block_size = 65536
            count = 0
            while True:
                buffer = response.read(block_size)
                if not buffer:
                    break
                out_file.write(buffer)
                count += 1
                reporthook(count, block_size, total_size)
        sys.stdout.write("\n")

        # Verify hash after download
        if expected_sha256:
            actual_sha = compute_sha256(dest_path)
            if actual_sha.lower() != expected_sha256.lower():
                print(f"[!] ERROR: SHA-256 mismatch for {dest_path.name}!")
                print(f"    Expected: {expected_sha256}")
                print(f"    Actual:   {actual_sha}")
                dest_path.unlink()
                return False
            print(f"[+] SHA-256 verified successfully for {dest_path.name}")

        return True
    except Exception as e:
        print(f"\n[!] Failed downloading {url}: {e}")
        if dest_path.exists():
            dest_path.unlink()
        return False


def load_manifest() -> dict:
    """Load the models manifest."""
    if not MANIFEST_PATH.exists():
        print(f"[!] Manifest not found at {MANIFEST_PATH}")
        return {}
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def verify_offline():
    """Verify that all required models are locally cached and valid."""
    print("=" * 75)
    print("  IBVAP Offline Model Deployment & Integrity Verification")
    print("=" * 75)
    manifest = load_manifest()
    models = manifest.get("models", {})
    if not models:
        print("[!] No models found in manifest.")
        return False

    all_valid = True
    print(f"{'SUBSYSTEM':<18} | {'MODEL NAME':<22} | {'SIZE (MB)':<10} | {'STATUS'}")
    print("-" * 75)

    for subsystem, info in models.items():
        rel_path = info.get("local_path", "")
        file_path = REPO_ROOT / rel_path
        name = info.get("name", subsystem)
        expected_sha = info.get("sha256", "")

        if not file_path.exists():
            print(f"{subsystem:<18} | {name:<22} | {'MISSING':<10} | [!] NOT FOUND")
            all_valid = False
            continue

        size_mb = file_path.stat().st_size / (1024 * 1024)
        if expected_sha:
            actual_sha = compute_sha256(file_path)
            if actual_sha.lower() == expected_sha.lower():
                print(f"{subsystem:<18} | {name:<22} | {size_mb:<10.1f} | [+] VERIFIED (SHA256 OK)")
            else:
                print(f"{subsystem:<18} | {name:<22} | {size_mb:<10.1f} | [!] CORRUPTED (HASH MISMATCH)")
                all_valid = False
        else:
            print(f"{subsystem:<18} | {name:<22} | {size_mb:<10.1f} | [+] PRESENT (NO HASH)")

    print("-" * 75)
    if all_valid:
        print("[+] ALL IBVAP PRODUCTION MODELS VERIFIED FOR OFFLINE AIR-GAPPED OPERATION!")
    else:
        print("[!] Some models are missing or corrupt. Run 'python scripts/download_models.py' to download.")
    print("=" * 75)
    return all_valid


def download_all_models():
    """Download and verify all models listed in the manifest."""
    print("=" * 75)
    print("  IBVAP Production Model Downloader & Cache Manager")
    print("=" * 75)

    manifest = load_manifest()
    models = manifest.get("models", {})
    if not models:
        print("[!] Manifest is empty or missing.")
        return

    # Check for existing root/models files and move to target dirs
    for model_name, target_dir in [
        ("yolo11n.pt", MODELS_DIR / "detection"),
        ("yolo11n.onnx", MODELS_DIR / "detection"),
    ]:
        root_file = REPO_ROOT / model_name
        dest_file = target_dir / model_name
        if root_file.exists() and not dest_file.exists():
            print(f"[*] Moving {model_name} to {target_dir.name}/...")
            shutil.copy2(root_file, dest_file)

    for subsystem, info in models.items():
        print(f"\n--- [{subsystem.upper()}] {info.get('name')} ---")
        print(f"License: {info.get('license')} | Source: {info.get('huggingface_repo') or info.get('source_url')}")
        rel_path = info.get("local_path", "")
        dest_path = REPO_ROOT / rel_path
        url = info.get("source_url", "")
        sha = info.get("sha256", "")
        desc = info.get("name", subsystem)

        if url:
            download_file(url, dest_path, expected_sha256=sha, description=desc)

    print("\n" + "=" * 75)
    print("  Model Download Complete. Running Offline Verification...")
    print("=" * 75)
    verify_offline()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="IBVAP Production Model Manager")
    parser.add_argument("--offline-check", action="store_true", help="Verify local model availability without downloading")
    args = parser.parse_args()

    if args.offline_check:
        success = verify_offline()
        sys.exit(0 if success else 1)
    else:
        download_all_models()
