import cv2
import time
import math
import numpy as np

# Try importing pyautogui, but allow disabling quickly if it causes issues
TRY_MOUSE_CONTROL = True
try:
    import pyautogui
    pyautogui.FAILSAFE = True
except Exception as e:
    print("[warn] pyautogui import failed:", e)
    TRY_MOUSE_CONTROL = False

# ------------- CONFIG -------------
CAM_INDEX = 0
CAM_WIDTH, CAM_HEIGHT = 640, 480
SMOOTHING = 0.25
MOVE_REGION = (0.10, 0.10, 0.80, 0.80)
CURSOR_SPEED = 1.0
PINCH_THRESH = 0.06
DEBOUNCE_FRAMES = 4
SCROLL_SENS = 120
SHOW_OVERLAY = True
TARGET_FPS = 0         # 0 = don't set
USE_MJPG = False
SAFE_PREVIEW_ON_ERROR = True  # fallback to preview if mediapipe fails
# ----------------------------------

screen_w, screen_h = (1920, 1080)
if TRY_MOUSE_CONTROL:
    try:
        screen_w, screen_h = pyautogui.size()
    except Exception as e:
        print("[warn] pyautogui.size failed:", e)
        TRY_MOUSE_CONTROL = False

def open_camera_dshow(idx=0, w=640, h=480, fps=0, use_mjpg=False):
    """Force DirectShow (works per your scan)."""
    print(f"[camera] Trying DSHOW index={idx}")
    cap = cv2.VideoCapture(idx, getattr(cv2, "CAP_DSHOW", 0))
    if not cap or not cap.isOpened():
        if cap: cap.release()
        print("[camera] DSHOW open failed")
        return None
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  w)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
    if fps and fps > 0:
        cap.set(cv2.CAP_PROP_FPS, fps)
    if use_mjpg:
        try:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
        except Exception:
            pass
    ok, frame = cap.read()
    if not ok or frame is None:
        print("[camera] First read() failed on DSHOW")
        cap.release()
        return None
    print(f"[camera] OK {int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))} "
          f"@ {cap.get(cv2.CAP_PROP_FPS):.1f}fps")
    return cap

def cam_to_screen(nx, ny):
    rx, ry, rw, rh = MOVE_REGION
    nx = np.clip((nx - rx) / max(rw, 1e-6), 0.0, 1.0)
    ny = np.clip((ny - ry) / max(rh, 1e-6), 0.0, 1.0)
    return int(nx * screen_w), int(ny * screen_h)

class Ema2D:
    def __init__(self, alpha=0.25):
        self.alpha = alpha
        self.x = None; self.y = None
    def update(self, x, y):
        if self.x is None:
            self.x, self.y = x, y
        else:
            self.x = self.alpha * x + (1 - self.alpha) * self.x
            self.y = self.alpha * y + (1 - self.alpha) * self.y
        return self.x, self.y

class GestureState:
    def __init__(self):
        self.lpinch_cnt = 0; self.rpinch_cnt = 0; self.scrollpinch_cnt = 0
        self.dragging = False; self.in_scroll = False; self.scroll_anchor_y = None

    def update(self, lpinch, rpinch, spinch, cursor_y, mouse_enabled=True):
        # counts
        self.lpinch_cnt = self.lpinch_cnt + 1 if lpinch else 0
        self.rpinch_cnt = self.rpinch_cnt + 1 if rpinch else 0

        # scroll state
        if spinch:
            self.scrollpinch_cnt += 1
            if not self.in_scroll and self.scrollpinch_cnt >= DEBOUNCE_FRAMES:
                self.in_scroll = True
                self.scroll_anchor_y = cursor_y
        else:
            self.scrollpinch_cnt = 0
            self.in_scroll = False
            self.scroll_anchor_y = None

        if not mouse_enabled:
            return

        # Drag
        if self.lpinch_cnt >= DEBOUNCE_FRAMES and not self.dragging:
            pyautogui.mouseDown()
            self.dragging = True
        elif self.lpinch_cnt == 0 and self.dragging:
            pyautogui.mouseUp()
            self.dragging = False

        # Right-click (single fire on debounce threshold)
        if self.rpinch_cnt == DEBOUNCE_FRAMES and not self.dragging and not self.in_scroll:
            pyautogui.click(button='right')

        # Scroll
        if self.in_scroll and self.scroll_anchor_y is not None:
            dy = cursor_y - self.scroll_anchor_y
            if abs(dy) > 4:
                pyautogui.scroll(int(-dy / 10 * SCROLL_SENS))

def norm_dist(a, b): return math.hypot(a[0]-b[0], a[1]-b[1])

def draw_overlay(frame, landmarks_px, info):
    h, w = frame.shape[:2]
    rx, ry, rw, rh = MOVE_REGION
    cv2.rectangle(frame, (int(rx*w), int(ry*h)), (int((rx+rw)*w), int((ry+rh)*h)), (60,180,60), 2)
    for name, pt in landmarks_px.items():
        cv2.circle(frame, (int(pt[0]), int(pt[1])), 8, (255,200,0), -1)
        cv2.putText(frame, name, (int(pt[0])+6, int(pt[1])-6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,220,180), 1, cv2.LINE_AA)
    y0 = 28
    for line in info:
        cv2.putText(frame, line, (12, y0), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240,240,240), 2, cv2.LINE_AA)
        y0 += 28
    return frame

def run_preview_loop(cap, title="Preview (Safe Mode)"):
    while True:
        ok, frame = cap.read()
        if not ok or frame is None:
            blank = np.zeros((360, 640, 3), dtype=np.uint8)
            cv2.putText(blank, "No frame... retrying (q to quit)", (20, 180),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2, cv2.LINE_AA)
            cv2.imshow(title, blank)
        else:
            cv2.imshow(title, frame)
        if cv2.waitKey(1) & 0xFF == ord('q'): break

def main():
    # local flag so we don't reassign the global
    mouse_enabled = bool(TRY_MOUSE_CONTROL)

    # 1) Open camera (DirectShow)
    cap = open_camera_dshow(CAM_INDEX, CAM_WIDTH, CAM_HEIGHT, TARGET_FPS, USE_MJPG)
    if cap is None:
        msg = np.zeros((220, 760, 3), dtype=np.uint8)
        cv2.putText(msg, "Camera open failed. Close Zoom/Discord/OBS.", (10, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,255), 2, cv2.LINE_AA)
        cv2.putText(msg, "Windows: Privacy & security -> Camera -> Allow desktop apps.", (10, 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,255), 2, cv2.LINE_AA)
        cv2.putText(msg, "Try another USB port. Press any key to exit.", (10, 160),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,255), 2, cv2.LINE_AA)
        cv2.imshow("CV Mouse Controller", msg)
        cv2.waitKey(5000)
        return

    # 2) Try to import/init MediaPipe; show errors instead of closing
    hands = None
    try:
        import mediapipe as mp
        mp_hands = mp.solutions.hands
        hands = mp_hands.Hands(
            max_num_hands=1,
            model_complexity=1,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.5
        )
        mp_ok = True
    except Exception as e:
        print("[error] MediaPipe init failed:", repr(e))
        mp_ok = False
        if SAFE_PREVIEW_ON_ERROR:
            run_preview_loop(cap, "Preview (MediaPipe failed) - press q")
            cap.release(); cv2.destroyAllWindows()
            return
        else:
            raise

    smoother = Ema2D(alpha=SMOOTHING)
    state = GestureState()
    last_cursor = None
    fps_t0, fps_count = time.time(), 0
    fps_display = 0.0

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                time.sleep(0.01)
                continue

            frame = cv2.flip(frame, 1)
            try:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res = hands.process(rgb)
            except Exception as e:
                print("[error] hands.process crashed:", repr(e))
                if SAFE_PREVIEW_ON_ERROR:
                    run_preview_loop(cap, "Preview (process crash) - press q")
                    break
                else:
                    raise

            info_lines = []
            landmarks_px = {}

            if res.multi_hand_landmarks:
                lm = res.multi_hand_landmarks[0]
                h, w = frame.shape[:2]

                def get_norm(i): return (lm.landmark[i].x, lm.landmark[i].y)
                thumb  = get_norm(4); index  = get_norm(8)
                middle = get_norm(12); ring  = get_norm(16)

                sx, sy = smoother.update(thumb[0], thumb[1])
                mx, my = cam_to_screen(sx, sy)

                if mouse_enabled:
                    if last_cursor is None:
                        target_x, target_y = mx, my
                    else:
                        dx = (mx - last_cursor[0]) * CURSOR_SPEED
                        dy = (my - last_cursor[1]) * CURSOR_SPEED
                        target_x = int(np.clip(last_cursor[0] + dx, 0, screen_w-1))
                        target_y = int(np.clip(last_cursor[1] + dy, 0, screen_h-1))
                    try:
                        pyautogui.moveTo(target_x, target_y)
                    except Exception as e:
                        print("[warn] pyautogui.moveTo failed, disabling mouse:", e)
                        mouse_enabled = False
                    last_cursor = (target_x, target_y)
                else:
                    last_cursor = (mx, my)

                d_thumb_index  = norm_dist(thumb, index)
                d_thumb_middle = norm_dist(thumb, middle)
                d_thumb_ring   = norm_dist(thumb, ring)

                lpinch = d_thumb_index  < PINCH_THRESH
                rpinch = d_thumb_middle < PINCH_THRESH
                spinch = d_thumb_ring   < PINCH_THRESH
                state.update(lpinch, rpinch, spinch, last_cursor[1] if last_cursor else 0,
                             mouse_enabled=mouse_enabled)

                if SHOW_OVERLAY:
                    landmarks_px = {
                        'index':  (index[0]*w,  index[1]*h),
                        'thumb':  (thumb[0]*w,  thumb[1]*h),
                        'middle': (middle[0]*w, middle[1]*h),
                        'ring':   (ring[0]*w,   ring[1]*h),
                    }
                    info_lines = [
                        f"thumb-index: {d_thumb_index:.3f}  (left pinch {'YES' if lpinch else 'no'})",
                        f"thumb-middle: {d_thumb_middle:.3f} (right pinch {'YES' if rpinch else 'no'})",
                        f"thumb-ring: {d_thumb_ring:.3f}   (scroll {'ON' if state.in_scroll else 'off'})",
                        f"dragging: {'YES' if state.dragging else 'no'}   fps: {fps_display:.1f}",
                        f"mouse: {'ENABLED' if mouse_enabled else 'disabled'}",
                        "q: quit | Failsafe: move cursor to top-left"
                    ]
            else:
                # If hand lost while dragging, make sure to release
                if state.dragging and mouse_enabled:
                    try:
                        pyautogui.mouseUp()
                    except Exception:
                        pass
                    state.dragging = False

            if SHOW_OVERLAY:
                frame = draw_overlay(frame, landmarks_px, info_lines)

            fps_count += 1
            now = time.time()
            if now - fps_t0 >= 0.5:
                fps_display = fps_count / (now - fps_t0)
                fps_t0, fps_count = now, 0

            cv2.imshow("CV Mouse Controller (Safe Mode)", frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break

    except KeyboardInterrupt:
        print("\n[info] KeyboardInterrupt")
    except Exception as e:
        # Show the exception on screen so the window doesn't disappear
        print("[fatal]", repr(e))
        msg = np.zeros((280, 860, 3), dtype=np.uint8)
        cv2.putText(msg, "Fatal error occurred. See console.", (10, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(msg, str(e)[:70], (10, 130),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(msg, "Press any key to exit.", (10, 180),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.imshow("CV Mouse Controller (Error)", msg)
        cv2.waitKey(5000)
    finally:
        if 'hands' in locals() and hands is not None:
            try: hands.close()
            except Exception: pass
        cap.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
