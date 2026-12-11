"""
Script tách riêng chỉ để test Camera + AI TFLite EfficientDet-Lite0 INT8 nhận diện chai nước.
Không dùng GPIO, không động cơ, không siêu âm, không OLED.

Tính năng:
  - Hỗ trợ tự động Camera CSI (picamera2) và Webcam USB (OpenCV).
  - Khung XANH LÁ: nhận đúng chai nước (kèm ID, độ tin cậy, tỉ lệ chiều cao h, vị trí cx).
  - Khung VÀNG   : vật thể khác (để kiểm tra model có nhận nhầm ID không).
  - 2 vạch dọc xanh dương: vùng hành lang trước mũi xe (22% -> 78%).
  - Hoạt động được cả khi có màn hình (GUI) lẫn chạy qua SSH (in log trực tiếp trên terminal).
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
MODEL_PATH = os.path.join(MODEL_DIR, "efficientdet_lite0_rpi.tflite")
MODEL_URL = (
    "https://storage.googleapis.com/download.tensorflow.org/models/tflite/"
    "task_library/object_detection/rpi/lite-model_efficientdet_lite0_detection_metadata_1.tflite"
)

CONF_THRESH = 0.25          # Hạ thấp để dễ quan sát model đang bắt được gì
BOTTLE_IDS = {39, 43, 44}   # Hỗ trợ COCO 80-class (39) và COCO 90-class (43/44)
CENTER_MIN_X = 0.22         # Vùng hành lang trước mũi xe
CENTER_MAX_X = 0.78
TRIGGER_H_RATIO = 0.24      # Ngưỡng chiều cao chai để báo "DU GAN"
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


def get_dequant_tensor(itp, det):
    arr = np.squeeze(itp.get_tensor(det["index"]))
    scale, zp = det.get("quantization", (0.0, 0))
    if arr.dtype != np.float32 and scale and scale > 0:
        arr = (arr.astype(np.float32) - float(zp)) * float(scale)
    else:
        arr = arr.astype(np.float32)
    return arr


def parse_outputs(itp, out_details):
    """Phân tách an toàn boxes / classes / scores mà không phụ thuộc cứng vào hậu tố :1 / :2."""
    boxes = classes = scores = None
    cands = []

    for d in out_details:
        arr = get_dequant_tensor(itp, d)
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
        c0, c1 = cands[0], cands[1]
        c0_is_int = bool(np.allclose(c0, np.round(c0), atol=1e-4))
        c1_is_int = bool(np.allclose(c1, np.round(c1), atol=1e-4))
        c0_in_01 = bool(np.min(c0) >= -0.05 and np.max(c0) <= 1.05)
        c1_in_01 = bool(np.min(c1) >= -0.05 and np.max(c1) <= 1.05)

        if c0_is_int and not c1_is_int:
            classes, scores = c0, c1
        elif c1_is_int and not c0_is_int:
            scores, classes = c0, c1
        elif c0_in_01 and not c1_in_01:
            scores, classes = c0, c1
        elif c1_in_01 and not c0_in_01:
            classes, scores = c0, c1
        else:
            classes, scores = c0, c1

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
    for idx, od in enumerate(out_det):
        print(f"     out[{idx}]: name={od.get('name')} shape={od['shape']} dtype={od['dtype']} quant={od.get('quantization')}")

    cam_type, cam = open_cam()
    has_gui = bool(os.environ.get("DISPLAY"))
    flip_180 = False
    swap_rb = True  # Cả OpenCV lẫn picamera2(RGB888) đều xuất BGR -> đổi sang RGB cho TFLite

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

            # Vẽ 2 đường hành lang trung tâm để dễ căn góc camera
            cv2.line(bgr, (int(w * CENTER_MIN_X), 0), (int(w * CENTER_MIN_X), h), (255, 180, 0), 1)
            cv2.line(bgr, (int(w * CENTER_MAX_X), 0), (int(w * CENTER_MAX_X), h), (255, 180, 0), 1)

            if boxes is not None and classes is not None and scores is not None:
                boxes = boxes.copy()
                if boxes.size > 0 and np.max(boxes) > 2.0:
                    boxes[:, [0, 2]] /= float(in_h)
                    boxes[:, [1, 3]] /= float(in_w)

                for i in range(len(scores)):
                    sc = float(scores[i])
                    if sc < CONF_THRESH:
                        continue
                    cid = int(round(float(classes[i])))
                    ymin, xmin, ymax, xmax = np.clip(boxes[i], 0.0, 1.0)
                    cx = float((xmin + xmax) * 0.5)
                    bh = float(ymax - ymin)

                    x1, y1 = int(xmin * w), int(ymin * h)
                    x2, y2 = int(xmax * w), int(ymax * h)

                    is_bottle = cid in BOTTLE_IDS
                    in_zone = CENTER_MIN_X <= cx <= CENTER_MAX_X
                    near_enough = bh >= TRIGGER_H_RATIO

                    if is_bottle:
                        color = (0, 255, 0) if (in_zone and near_enough) else (0, 200, 100)
                        state = "NE!" if (in_zone and near_enough) else ("ZONE" if in_zone else "OUT")
                        tag = f"BOTTLE({cid}) {sc:.2f} h={bh:.2f} {state}"
                    else:
                        color = (0, 220, 255)
                        tag = f"ID:{cid} {sc:.2f}"

                    found_log.append(tag)
                    cv2.rectangle(bgr, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(bgr, tag, (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

                if not found_log and len(scores) > 0:
                    top_i = int(np.argmax(scores))
                    found_log.append(f"top(ID:{int(round(float(classes[top_i])))}={float(scores[top_i]):.2f})")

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

            if (now - last_log) >= 0.4:
                print(
                    f"FPS:{fps:4.1f} | Phat hien: {', '.join(found_log[:4]) if found_log else 'KHONG THAY'}          ",
                    end="\r",
                )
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
