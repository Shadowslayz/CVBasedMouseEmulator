# Camera-Gesture Mouse Controller

Control your mouse with hand gestures via your webcam.  
Tracks the **thumb tip** for cursor movement, supports **pinch-to-drag**, **right-click**, and **scroll** gestures.

https://github.com/<your-username>/<your-repo>  <!-- optional -->

---

## Features
- 🎯 **Thumb-driven cursor** (smoothed with EMA).
- 🫳 **Left-drag**: thumb + index pinch (debounced).
- 🖱️ **Right-click**: thumb + middle pinch.
- 🧭 **Scrolling**: thumb + ring pinch; move hand up/down to scroll.
- 🧰 **Safe preview mode** when MediaPipe init/processing fails.
- 🪟 **DirectShow** camera open path for Windows reliability.
- 🖼️ On-screen overlay with live distances, drag/scroll state, and FPS.

---

## Requirements (Python 3.9 recommended)
- Windows, macOS, or Linux with a webcam
- Python **3.9**
- Packages listed in `requirements.txt`

---

## Installation

```bash
# (Optional) Create a clean environment with Python 3.9
# conda create -n cvmouse python=3.9 -y
# conda activate cvmouse

pip install -r requirements.txt
