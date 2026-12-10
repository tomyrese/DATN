"""
Script nhỏ test riêng Camera + TFLite EfficientDet-Lite0 INT8:
  - Hiển thị khung nhận diện trực tiếp lên cửa sổ Camera (kèm class_id + độ tin cậy).
  - Khung XANH LÁ: nhận đúng chai nước (ID 43 / 44 / 39).
  - Khung VÀNG   : vật thể khác (giúp kiểm tra model có đang nhận nhầm ID hoặc độ tin cậy thấp không).
  - Phím tắt trên cửa sổ Camera:
      'q' : thoát
      'f' : xoay ngược ảnh 180° (nếu lắp ngược camera)
      'c' : đảo kênh màu RGB <-> BGR (nếu thấy màu trên màn hình bị ngược xanh/đỏ)
"""

import os
import time
import urllib.request

import cv2
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "models")
MODEL_PATH = os.path.join(MODEL_DIR, "efficientdet_lite0.tflite")
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/object_detector/"
    "efficientdet_lite0/int8/1/efficientdet_lite0.tflite"
)

CONF_THRESH = 0.25          # Hạ thấp xuống 0.25 để dễ quan sát model đang thấy gì
BOTTLE_IDS = {39, 43, 44}   # Hỗ trợ cả COCO 80-class (39) và 90-class (43/44)
CAM_W, CAM_H = 640, 480


def ensure_model():
    os.makedirs(MODEL_DIR, exist_ok=True)
    if not os.path.exists(MODEL_PATH):
        print(f"[AI] Đang tải {MODEL_PATH}...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("[AI] Tải xong!")


def load_interpreter():
    try:
        from tflite_runtime.interpreter import Interpreter
    except ImportError:
        try:
            from ai_edge_litert.interpreter import Interpreter
        except ImportError:
            from tensorflow.lite.python.interpreter import Interpreter

    itp = Interpreter(model_path=MODEL_PATH, num_threads=3)
    itp.allocate_tensors()
    return itp


def parse_outputs(itp, out_details):
    boxes = classes = scores = None
    cands = []
    for d in out_details:
        arr = np.squeeze(itp.get_tensor(d["index"]))
        name = d.get("name", "").lower()
        if arr.ndim == 2 and arr.shape[-1] == 4:
            boxes = arr
        elif arr.ndim == 0 or arr.size == 1:
            continue
        elif arr.ndim == 1:
            if "score" in name:
                scores = arr
            elif "class" in name or "categor" in name:
                classes = arr
            else:
                cands.append(arr)
    if (scores is None or classes is None) and len(cands) >= 2:
        if np.max(cands[0]) <= 1.01 and np.max(cands[1]) > 1.01:
            scores, classes = cands[0], cands[1]
        else:
            classes, scores = cands[0], cands[1]
    return boxes, classes, scores


def open_cam():
    try:
        from picamera2 import Picamera2

        cam = Picamera2()
        cfg = cam.create_preview_configuration(main={"size": (CAM_W, CAM_H), "format": "RGB888"})
        cam.configure(cfg)
        cam.start()
        time.sleep(0.5)
        print("[CAM] Dùng Camera CSI (picamera2). Lưu ý: 'RGB888' của picamera2 là thứ tự BGR của OpenCV.")
        return "picam2", cam
    except Exception as e:
        print(f"[CAM] Chuyển sang OpenCV USB cam ({e})")
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_W)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)
        if not cap.isOpened():
            raise RuntimeError("Không mở được camera!")
        return "opencv", cap


def main():
    ensure_model()
    itp = load_interpreter()
    in_det = itp.get_input_details()
    out_det = itp.get_output_details()
    in_h, in_w = int(in_det[0]["shape"][1]), int(in_det[0]["shape"][2])
    in_dtype = in_det[0]["dtype"]
    print(f"[AI] Model input: {in_w}x{in_h}, dtype={in_dtype}")

    cam_type, cam = open_cam()
    has_gui = bool(os.environ.get("DISPLAY"))
    flip_180 = False
    swap_rb = True  # Cả OpenCV lẫn picamera2(RGB888) đều xuất BGR -> cần đổi sang RGB trước khi đưa vào TFLite

    prev_t = time.monotonic()
    last_log = 0.0

    try:
        while True:
            if cam_type == "picam2":
                bgr = cam.capture_array()
            else:
                ret, bgr = cam.read()
                if not ret or bgr is None:
                    continue

            if flip_180:
                bgr = cv2.rotate(bgr, cv2.ROTATE_180)

            img_for_ai = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB) if swap_rb else bgr
            resized = cv2.resize(img_for_ai, (in_w, in_h))
            if in_dtype == np.float32:
                inp = (np.expand_dims(resized, 0).astype(np.float32) - 127.5) / 127.5
            else:
                inp = np.expand_dims(resized, 0).astype(np.uint8)

            itp.set_tensor(in_det[0]["index"], inp)
            itp.invoke()
            boxes, classes, scores = parse_outputs(itp, out_det)

            h, w = bgr.shape[:2]
            found_log = []

            if boxes is not None and classes is not None and scores is not None:
                for i in range(len(scores)):
                    sc = float(scores[i])
                    if sc < CONF_THRESH:
                        continue
                    cid = int(round(float(classes[i])))
                    ymin, xmin, ymax, xmax = boxes[i]
                    x1, y1 = max(0, int(xmin * w)), max(0, int(ymin * h))
                    x2, y2 = min(w - 1, int(xmax * w)), min(h - 1, int(ymax * h))

                    is_bottle = cid in BOTTLE_IDS
                    color = (0, 255, 0) if is_bottle else (0, 220, 255)
                    tag = f"BOTTLE ID:{cid} {sc:.2f}" if is_bottle else f"ID:{cid} {sc:.2f}"
                    found_log.append(tag)

                    cv2.rectangle(bgr, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(bgr, tag, (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)

            now = time.monotonic()
            fps = 1.0 / max(0.001, now - prev_t)
            prev_t = now

            cv2.putText(
                bgr,
                f"FPS:{fps:.1f} | swapRB:{swap_rb} | flip:{flip_180} | q:thoat f:xoay c:mau",
                (8, 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                2,
            )

            if (now - last_log) >= 0.5:
                print(f"FPS:{fps:4.1f} | Phat hien: {', '.join(found_log[:5]) if found_log else 'KHONG THAY'}        ", end="\r")
                last_log = now

            if has_gui:
                cv2.imshow("Test Detect Chai Nuoc (TFLite)", bgr)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord("f"):
                    flip_180 = not flip_180
                elif key == ord("c"):
                    swap_rb = not swap_rb

    except KeyboardInterrupt:
        print("\nĐã dừng test.")
    finally:
        if cam_type == "picam2":
            cam.stop()
        else:
            cam.release()
        if has_gui:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
