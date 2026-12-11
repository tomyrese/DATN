"""
Script tách riêng chỉ để test Camera + AI TFLite EfficientDet-Lite0 INT8 nhận diện CHAI NƯỚC.
Không dùng GPIO, không động cơ, không siêu âm, không OLED.

Tính năng:
  - Hỗ trợ tự động Camera CSI (picamera2) và Webcam USB (OpenCV).
  - Chỉ nhận diện và vẽ khung XANH LÁ cho chai nước (ID 43), bỏ qua toàn bộ vật thể khác.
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

CONF_THRESH = 0.40          # Ngưỡng tin cậy nhận diện chai nước (bấm +/- trên cửa sổ để chỉnh nóng)
OTHER_CONFLICT_THRESH = 0.40
BOTTLE_IDS = {43}           # Đúng ID 'bottle' của model EfficientDet-Lite0 RPi (COCO 90-class, 0-indexed)
BOTTLE_LIKE_IDS = {43, 45, 46, 85}  # bottle, wine glass, cup, vase -> không loại chai khi trùng các class này
MIN_ASPECT_HW = 1.05        # Cho phép h/w >= 1.05 (phòng khi chai sát mũi xe bị cắt bớt đáy)
MAX_ASPECT_HW = 5.00
NMS_IOU_THRESH = 0.45       # Gộp các khung trùng trên cùng 1 chai
CONFLICT_IOU_THRESH = 0.55  # Chỉ loại nếu vật thể khác hẳn (xe máy, ghế, người...) có độ tin cậy >= chai nước
CONFIRM_FRAMES = 2          # Xuất hiện liên tục >= 2 khung hình mới xác nhận (chống nhiễu chớp)
CENTER_MIN_X = 0.22         # Vùng hành lang trước mũi xe
CENTER_MAX_X = 0.78
TRIGGER_H_RATIO = 0.24      # Ngưỡng chiều cao chai để báo "DU GAN"

# Tối ưu tiết kiệm điện & tránh sụt áp trên Pi 4
CAM_W, CAM_H = 320, 240     # Giảm từ 640x480 -> 320x240 (khớp input 320x320 của model, giảm tải ISP)
CAM_FPS = 10                # Khóa cảm biến camera ở 10 FPS thay vì 30 FPS
AI_THREADS = 2              # Giảm từ 3 -> 2 luồng CPU tránh dòng đỉnh gây Low Voltage
TARGET_AI_FPS = 7.0         # Giới hạn vòng lặp AI ~7 FPS để CPU có khoảng nghỉ giữa các khung hình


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

    itp = Interpreter(model_path=MODEL_PATH, num_threads=AI_THREADS)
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


def compute_iou(box_a, box_b):
    """Tính IoU giữa 2 box dạng [ymin, xmin, ymax, xmax]."""
    y1 = max(box_a[0], box_b[0])
    x1 = max(box_a[1], box_b[1])
    y2 = min(box_a[2], box_b[2])
    x2 = min(box_a[3], box_b[3])
    inter = max(0.0, y2 - y1) * max(0.0, x2 - x1)
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, box_a[2] - box_a[0]) * max(0.0, box_a[3] - box_a[1])
    area_b = max(0.0, box_b[2] - box_b[0]) * max(0.0, box_b[3] - box_b[1])
    return inter / max(1e-6, area_a + area_b - inter)


def letterbox_image(img, target_w, target_h):
    """Resize giữ nguyên tỉ lệ gốc (không bóp méo hình 4:3 thành 1:1) bằng cách đệm viền xám."""
    h, w = img.shape[:2]
    scale = min(target_w / float(w), target_h / float(h))
    new_w = int(round(w * scale))
    new_h = int(round(h * scale))
    pad_x = (target_w - new_w) // 2
    pad_y = (target_h - new_h) // 2

    canvas = np.full((target_h, target_w, 3), 114, dtype=np.uint8)
    canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = cv2.resize(img, (new_w, new_h))
    return canvas, (pad_x, pad_y, new_w, new_h)


def unletterbox_box(box, in_w, in_h, pad_info):
    """Quy đổi bbox [ymin, xmin, ymax, xmax] từ ảnh letterbox về tọa độ [0..1] của ảnh gốc."""
    pad_x, pad_y, new_w, new_h = pad_info
    ymin, xmin, ymax, xmax = box
    ymin = (ymin * in_h - pad_y) / float(new_h)
    ymax = (ymax * in_h - pad_y) / float(new_h)
    xmin = (xmin * in_w - pad_x) / float(new_w)
    xmax = (xmax * in_w - pad_x) / float(new_w)
    return np.clip([ymin, xmin, ymax, xmax], 0.0, 1.0)


def open_cam():
    try:
        from picamera2 import Picamera2

        cam = Picamera2()
        cfg = cam.create_preview_configuration(
            main={"size": (CAM_W, CAM_H), "format": "RGB888"},
            controls={"FrameRate": CAM_FPS},
            buffer_count=2,
        )
        cam.configure(cfg)
        cam.start()
        time.sleep(0.5)
        print(f"[CAM] Dùng Camera CSI (picamera2) {CAM_W}x{CAM_H} @ {CAM_FPS}fps (tiết kiệm điện).")
        return "picam2", cam
    except Exception as e:
        print(f"[CAM] Chuyển sang OpenCV USB cam ({e})")
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_W)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)
        cap.set(cv2.CAP_PROP_FPS, CAM_FPS)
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
    conf_thresh = CONF_THRESH
    confirm_hits = 0

    min_frame_dt = 1.0 / TARGET_AI_FPS if TARGET_AI_FPS > 0 else 0.0
    prev_t = time.monotonic()
    last_log = 0.0

    try:
        while True:
            loop_t0 = time.monotonic()
            if cam_type == "picam2":
                bgr = cam.capture_array()
            else:
                ret, bgr = cam.read()
                if not ret or bgr is None:
                    continue

            if flip_180:
                bgr = cv2.rotate(bgr, cv2.ROTATE_180)

            img_for_ai = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB) if swap_rb else bgr
            # Letterbox giữ nguyên tỉ lệ 4:3 -> tránh bóp dẹt vật thể nền thành hình chai
            resized, pad_info = letterbox_image(img_for_ai, in_w, in_h)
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

            raw_bottles = []
            other_objs = []

            if boxes is not None and classes is not None and scores is not None:
                boxes = boxes.copy()
                if boxes.size > 0 and np.max(boxes) > 2.0:
                    boxes[:, [0, 2]] /= float(in_h)
                    boxes[:, [1, 3]] /= float(in_w)

                for i in range(len(scores)):
                    sc = float(scores[i])
                    if sc < min(conf_thresh, OTHER_CONFLICT_THRESH):
                        continue
                    cid = int(round(float(classes[i])))
                    box = unletterbox_box(boxes[i], in_w, in_h, pad_info)

                    if cid in BOTTLE_IDS:
                        if sc >= conf_thresh:
                            raw_bottles.append((sc, box))
                    elif cid not in BOTTLE_LIKE_IDS and sc >= OTHER_CONFLICT_THRESH:
                        other_objs.append((sc, cid, box))

            # Lọc 1: Hình học chai đứng + Loại trùng với vật thể khác hẳn (xe máy, ghế, người...)
            filtered_bottles = []
            for sc, box in sorted(raw_bottles, key=lambda x: x[0], reverse=True):
                ymin, xmin, ymax, xmax = box
                bw = xmax - xmin
                bh = ymax - ymin
                if bw < 0.025 or bh < 0.05:
                    continue
                w_px = bw * w
                h_px = bh * h
                aspect_hw = h_px / max(1.0, w_px)
                if not (MIN_ASPECT_HW <= aspect_hw <= MAX_ASPECT_HW):
                    continue

                # Chỉ loại nếu cùng vị trí có vật thể khác hẳn với độ tin cậy >= chai nước
                conflict = any(
                    compute_iou(box, obox) >= CONFLICT_IOU_THRESH and osc >= sc
                    for osc, _, obox in other_objs
                )
                if conflict:
                    continue

                # Lọc 2: NMS loại khung trùng lặp trên cùng 1 chai nước
                if any(compute_iou(box, kept_box) >= NMS_IOU_THRESH for _, kept_box in filtered_bottles):
                    continue

                filtered_bottles.append((sc, box))

            if filtered_bottles:
                confirm_hits = min(confirm_hits + 1, 5)
            else:
                confirm_hits = max(0, confirm_hits - 1)

            if confirm_hits >= CONFIRM_FRAMES:
                for sc, box in filtered_bottles:
                    ymin, xmin, ymax, xmax = box
                    cx = float((xmin + xmax) * 0.5)
                    bh = float(ymax - ymin)
                    x1, y1 = int(xmin * w), int(ymin * h)
                    x2, y2 = int(xmax * w), int(ymax * h)

                    in_zone = CENTER_MIN_X <= cx <= CENTER_MAX_X
                    near_enough = bh >= TRIGGER_H_RATIO

                    color = (0, 255, 0) if (in_zone and near_enough) else (0, 200, 100)
                    state = "NE!" if (in_zone and near_enough) else ("ZONE" if in_zone else "OUT")
                    tag = f"BOTTLE {sc:.2f} h={bh:.2f} {state}"

                    found_log.append(tag)
                    cv2.rectangle(bgr, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(bgr, tag, (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

            now = time.monotonic()
            fps = 1.0 / max(0.001, now - prev_t)
            prev_t = now

            cv2.putText(
                bgr,
                f"FPS:{fps:.1f} c>={conf_thresh:.2f} (+/-) q/f/c",
                (6, 16),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (255, 255, 255),
                1,
            )

            if (now - last_log) >= 0.4:
                print(
                    f"FPS:{fps:4.1f} | Chai nuoc: {', '.join(found_log[:3]) if found_log else 'KHONG THAY'}          ",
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
                elif key in (ord("+"), ord("=")):
                    conf_thresh = min(0.90, round(conf_thresh + 0.05, 2))
                elif key in (ord("-"), ord("_")):
                    conf_thresh = max(0.20, round(conf_thresh - 0.05, 2))

            # Nghỉ ngắn giữa các khung hình để giới hạn FPS & giảm dòng đỉnh CPU
            sleep_s = min_frame_dt - (time.monotonic() - loop_t0)
            if sleep_s > 0:
                time.sleep(sleep_s)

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
