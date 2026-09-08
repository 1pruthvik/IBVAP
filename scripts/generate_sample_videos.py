"""Sample Video Generator for IBVAP Border Surveillance Testing.

Generates realistic simulated MP4 test clips for each configured camera:
- test_perimeter_01.mp4 (Daytime perimeter gate with moving pedestrian target)
- test_fence_02.mp4 (Night-time virtual fence line with approach behavior)
- test_checkpoint_03.mp4 (Vehicle approach and loitering checkpoint)
"""
import os
import cv2
import numpy as np


def generate_video(
    output_path: str,
    scenario: str,
    duration_sec: int = 10,
    fps: int = 25,
    width: int = 640,
    height: int = 480
):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    total_frames = duration_sec * fps

    for idx in range(total_frames):
        img = np.zeros((height, width, 3), dtype=np.uint8)

        if scenario == "perimeter_day":
            # Daylight background
            img[:] = (120, 150, 110)
            # Roadway / path
            cv2.rectangle(img, (200, 0), (440, height), (90, 90, 90), -1)
            # Perimeter Gate Line
            cv2.line(img, (50, 240), (590, 240), (0, 0, 255), 2)
            cv2.putText(img, "RESTRICTED GATE 01", (60, 230), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)

            # Moving person
            t = idx / total_frames
            x = int(280 + np.sin(idx * 0.05) * 40)
            y = int(50 + t * 320)
            # Draw person figure
            cv2.circle(img, (x + 15, y + 15), 12, (20, 20, 20), -1) # Head
            cv2.rectangle(img, (x, y + 27), (x + 30, y + 80), (180, 50, 50), -1) # Body

        elif scenario == "fence_night":
            # Low-light / Night background
            img[:] = (25, 30, 25)
            # Virtual fence line
            cv2.line(img, (0, 350), (width, 350), (0, 165, 255), 2)
            cv2.putText(img, "VIRTUAL FENCE LINE", (20, 340), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 1)

            # Moving intruder approaching fence
            t = idx / total_frames
            x = int(100 + t * 400)
            y = int(180 + t * 150)
            cv2.circle(img, (x + 15, y + 15), 12, (15, 15, 15), -1)
            cv2.rectangle(img, (x, y + 27), (x + 30, y + 80), (60, 60, 60), -1)

        elif scenario == "checkpoint_vehicle":
            # Dusk / Checkpoint
            img[:] = (50, 60, 55)
            cv2.rectangle(img, (150, 0), (490, height), (70, 70, 70), -1)
            # Stop line
            cv2.line(img, (150, 300), (490, 300), (255, 255, 255), 3)
            cv2.putText(img, "CHECKPOINT STOP LINE", (160, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

            # Moving vehicle
            t = min(1.0, idx / (total_frames * 0.7))
            y = int(50 + t * 200)
            cv2.rectangle(img, (260, y), (380, y + 90), (0, 120, 200), -1)
            cv2.putText(img, "VEHICLE", (280, y + 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        # Frame HUD
        cv2.putText(img, f"SCENARIO: {scenario} | FRAME: {idx}/{total_frames}", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        out.write(img)

    out.release()
    print(f"[+] Generated sample video: {output_path} ({duration_sec}s, {fps} FPS)")


def main():
    print("Generating IBVAP test video assets in data/videos/...")
    generate_video("data/videos/test_perimeter_01.mp4", scenario="perimeter_day", duration_sec=6)
    generate_video("data/videos/test_fence_02.mp4", scenario="fence_night", duration_sec=6)
    generate_video("data/videos/test_checkpoint_03.mp4", scenario="checkpoint_vehicle", duration_sec=6)
    print("All test videos generated successfully.")


if __name__ == "__main__":
    main()
