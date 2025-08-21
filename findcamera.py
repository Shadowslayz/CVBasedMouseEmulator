# save as cam_preview.py
import cv2, time

def open_cam(idx=0, backend="dshow", w=640, h=480, fps=30, use_mjpg=True):
    b = {"dshow": getattr(cv2, "CAP_DSHOW", 0),
         "msmf": getattr(cv2, "CAP_MSMF", 0),
         "any":  cv2.CAP_ANY}[backend]
    print(f"[open_cam] Trying index={idx} backend={backend}")
    cap = cv2.VideoCapture(idx, b)
    if not cap.isOpened():
        print("[open_cam] cap.isOpened() == False")
        return None
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  w)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
    if fps: cap.set(cv2.CAP_PROP_FPS, fps)
    if use_mjpg:
        try:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        except Exception as e:
            print("[open_cam] MJPG set failed:", e)
    ok, frame = cap.read()
    if not ok or frame is None:
        print("[open_cam] First read() failed")
        cap.release()
        return None
    print("[open_cam] OK ->",
          int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
          "x", int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
          "@", cap.get(cv2.CAP_PROP_FPS))
    return cap

# Try your known-good combos (from your scan): (0,dshow)->(0,msmf)->(0,any)
order = [("dshow", True), ("msmf", True), ("any", False)]
cap = None
for backend, mjpg in order:
    cap = open_cam(0, backend=backend, use_mjpg=mjpg)
    if cap: break

if cap is None:
    print("\nNo camera opened. Close Zoom/Discord/OBS, enable Windows Camera privacy for desktop apps, "
          "try another USB port, then rerun.")
    time.sleep(3)
    raise SystemExit

cv2.namedWindow("Preview", cv2.WINDOW_NORMAL)
while True:
    ok, frame = cap.read()
    if not ok or frame is None:
        # Don’t exit—retry a bit
        cv2.imshow("Preview", 255 * (0 * frame if frame is not None else cv2.umat.get(cv2.UMat(480,640,0))))
        if cv2.waitKey(10) & 0xFF == ord('q'):
            break
        time.sleep(0.02)
        continue
    cv2.imshow("Preview", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break
cap.release()
cv2.destroyAllWindows()
