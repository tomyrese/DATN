"""
Module nhận diện chai nước bằng TFLite EfficientDet-Lite0 INT8 dùng chung cho:
  1. Luồng Camera trực tiếp trên trang Điều hành (/api/camera/stream) — vẽ khung xanh/đỏ trực tiếp lên video.
  2. Bộ điều hướng tự hành (autonomous_navigator.py) — kích hoạt chu trình né chai nước 7 pha hình thang.
"""

import os
import threading
import time
import urllib.request
from collections import deque

import numpy as np

MODEL_FILENAME = "efficientdet_lite0_rpi.tflite"
MODEL_URL = (
    "https://storage.googleapis.com/download.tensorflow.org/models/tflite/"
    "task_library/object_detection/rpi/lite-model_efficientdet_lite0_detection_metadata_1.tflite"
)

# Các hằng số đã tinh chỉnh thực tế từ test/avoid_bottle.py & test/test_bottle_cam.py
BOTTLE_IDS = {43}                    # COCO 90-class (0-indexed): 43 = bottle
BOTTLE_LIKE_IDS = {43, 45, 46, 85}   # bottle, wine glass, cup, vase
BOTTLE_CONF_THRESH = 0.36
BOTTLE_FAST_CONF = 0.50
OTHER_CONFLICT_THRESH = 0.40
MIN_ASPECT_HW = 1.05
MAX_ASPECT_HW = 5.00
NMS_IOU_THRESH = 0.45
CONFLICT_IOU_THRESH = 0.55

# Ngưỡng cân bằng cho xe đang di chuyển (có chống mờ chuyển động):
# Kích hoạt né khi đáy chai chạm >= 85% ảnh VÀ chiều cao >= 36% (hoặc chai rất gần >= 50%)
BOTTLE_CENTER_MIN_X = 0.22
BOTTLE_CENTER_MAX_X = 0.78
BOTTLE_TRIGGER_H_RATIO = 0.36        # Chiều cao tối thiểu kết hợp cùng ymax >= 0.85
BOTTLE_TRIGGER_YMAX = 0.85           # Đáy chai chạm sàn xuống >= 85% ảnh (~30-40cm)
BOTTLE_VERY_CLOSE_H_RATIO = 0.50     # Dự phòng nếu chai sát ống kính bị cắt mất đáy (>= 50% chiều cao ảnh)
BOTTLE_CONFIRM_WINDOW = 3            # Cửa sổ 3 khung gần nhất
BOTTLE_CONFIRM_HITS = 2              # Cần >= 2/3 khung (~0.2s ở 10fps)
BOTTLE_STALE_SEC = 0.45              # Quá 0.45s không thấy chai mới -> tự hủy trạng thái cũ


def _resolve_model_path():
    """Ưu tiên dùng model đã tải sẵn trong test/models hoặc code/python/models."""
    py_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.abspath(os.path.join(py_dir, "..", ".."))
    candidates = [
        os.path.join(repo_root, "test", "models", MODEL_FILENAME),
        os.path.join(py_dir, "models", MODEL_FILENAME),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[1]


def _compute_iou(box_a, box_b):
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


def _letterbox_image(cv2_mod, img, target_w, target_h):
    h, w = img.shape[:2]
    scale = min(target_w / float(w), target_h / float(h))
    new_w = int(round(w * scale))
    new_h = int(round(h * scale))
    pad_x = (target_w - new_w) // 2
    pad_y = (target_h - new_h) // 2

    canvas = np.full((target_h, target_w, 3), 114, dtype=np.uint8)
    canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = cv2_mod.resize(img, (new_w, new_h))
    return canvas, (pad_x, pad_y, new_w, new_h)


def _unletterbox_box(box, in_w, in_h, pad_info):
    pad_x, pad_y, new_w, new_h = pad_info
    ymin, xmin, ymax, xmax = box
    ymin = (ymin * in_h - pad_y) / float(new_h)
    ymax = (ymax * in_h - pad_y) / float(new_h)
    xmin = (xmin * in_w - pad_x) / float(new_w)
    xmax = (xmax * in_w - pad_x) / float(new_w)
    return np.clip([ymin, xmin, ymax, xmax], 0.0, 1.0)


def _get_dequant_tensor(itp, det):
    arr = np.squeeze(itp.get_tensor(det["index"]))
    scale, zp = det.get("quantization", (0.0, 0))
    if arr.dtype != np.float32 and scale and scale > 0:
        arr = (arr.astype(np.float32) - float(zp)) * float(scale)
    else:
        arr = arr.astype(np.float32)
    return arr


def _parse_outputs(itp, out_details):
    boxes = classes = scores = None
    cands = []
    for d in out_details:
        arr = _get_dequant_tensor(itp, d)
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


class BottleDetector:
    """Bộ nhận diện chai nước TFLite an toàn đa luồng + lọc ổn định khoảng cách né + vẽ khung lên ảnh MJPEG."""

    def __init__(self, num_threads=2, target_fps=10.0):
        self.num_threads = num_threads
        self.min_infer_dt = 1.0 / max(1.0, float(target_fps))
        self._lock = threading.Lock()
        self._itp = None
        self._in_det = None
        self._out_det = None
        self._in_w = 320
        self._in_h = 320
        self._in_dtype = np.uint8
        self._init_attempted = False
        self._model_loaded = False
        self._error = ""
        self._last_infer_t = 0.0
        self._last_debug_log_t = 0.0
        self._confirm_hits = 0
        self._recent_window = deque(maxlen=BOTTLE_CONFIRM_WINDOW)  # (ts, is_close_frame, cx, bh, ymax, sc)
        self._last_detect_ts = 0.0
        self._last_boxes = []  # list of (conf, box, in_corridor, is_close)
        self._state = {
            "ready": False,
            "model_loaded": False,
            "bottle_found": False,
            "bottle_any": False,
            "bottle_cx": 0.5,
            "bottle_h": 0.0,
            "bottle_ymax": 0.0,
            "bottle_conf": 0.0,
            "confirm_count": 0,
            "too_close": False,
            "error": "",
        }

    def ensure_loaded(self):
        if self._init_attempted:
            return self._model_loaded
        self._init_attempted = True

        Interpreter = None
        for mod_path in (
            "tflite_runtime.interpreter",
            "ai_edge_litert.interpreter",
            "tensorflow.lite.python.interpreter",
        ):
            try:
                mod = __import__(mod_path, fromlist=["Interpreter"])
                Interpreter = getattr(mod, "Interpreter", None)
                if Interpreter is not None:
                    break
            except Exception:
                continue

        if Interpreter is None:
            self._error = "Chưa cài tflite_runtime / ai_edge_litert"
            with self._lock:
                self._state["error"] = self._error
            print(f"[BottleDetector] {self._error} -> Chỉ phát hình camera.")
            return False

        model_path = _resolve_model_path()
        try:
            if not os.path.exists(model_path):
                os.makedirs(os.path.dirname(model_path), exist_ok=True)
                print(f"[BottleDetector] Đang tải model nhận diện chai nước về {model_path}...")
                urllib.request.urlretrieve(MODEL_URL, model_path)
            itp = Interpreter(model_path=model_path, num_threads=self.num_threads)
            itp.allocate_tensors()
            self._itp = itp
            self._in_det = itp.get_input_details()
            self._out_det = itp.get_output_details()
            self._in_h = int(self._in_det[0]["shape"][1])
            self._in_w = int(self._in_det[0]["shape"][2])
            self._in_dtype = self._in_det[0]["dtype"]
            self._model_loaded = True
            with self._lock:
                self._state["ready"] = True
                self._state["model_loaded"] = True
                self._state["error"] = ""
            print(f"[BottleDetector] Đã nạp model EfficientDet-Lite0 ({self._in_w}x{self._in_h}).")
            return True
        except Exception as e:
            self._error = str(e)
            with self._lock:
                self._state["error"] = self._error
            print(f"[BottleDetector] Lỗi nạp model: {e}")
            return False

    def reset_confirmation(self):
        with self._lock:
            self._confirm_hits = 0
            self._recent_window.clear()
            self._last_detect_ts = 0.0
            self._last_boxes = []
            self._state["bottle_found"] = False
            self._state["bottle_any"] = False
            self._state["bottle_h"] = 0.0
            self._state["bottle_ymax"] = 0.0
            self._state["bottle_conf"] = 0.0
            self._state["confirm_count"] = 0
            self._state["too_close"] = False

    def get_state(self):
        with self._lock:
            st = dict(self._state)
            # Tự hủy trạng thái cũ nếu quá 0.45s không có khung hình mới
            if st["too_close"] and self._last_detect_ts > 0.0 and (time.monotonic() - self._last_detect_ts) > BOTTLE_STALE_SEC:
                st["too_close"] = False
                st["bottle_found"] = False
            return st

    def process_frame(self, cv2_mod, bgr_frame):
        """Chạy nhận diện (theo nhịp TARGET_FPS) và vẽ khung nhận diện chai nước trực tiếp lên frame BGR."""
        if bgr_frame is None:
            return bgr_frame

        if not self._init_attempted:
            self.ensure_loaded()

        now = time.monotonic()
        if self._model_loaded and (now - self._last_infer_t) >= self.min_infer_dt:
            self._last_infer_t = now
            self._run_inference(cv2_mod, bgr_frame)

        return self._draw_overlay(cv2_mod, bgr_frame)

    def _run_inference(self, cv2_mod, bgr_frame):
        try:
            h, w = bgr_frame.shape[:2]
            rgb = cv2_mod.cvtColor(bgr_frame, cv2_mod.COLOR_BGR2RGB)
            resized, pad_info = _letterbox_image(cv2_mod, rgb, self._in_w, self._in_h)
            if self._in_dtype == np.float32:
                inp = (np.expand_dims(resized, 0).astype(np.float32) - 127.5) / 127.5
            else:
                inp = np.expand_dims(resized, 0).astype(np.uint8)

            self._itp.set_tensor(self._in_det[0]["index"], inp)
            self._itp.invoke()
            boxes, classes, scores = _parse_outputs(self._itp, self._out_det)

            raw_bottles = []
            other_objs = []
            if boxes is not None and classes is not None and scores is not None:
                boxes = boxes.copy()
                if boxes.size > 0 and np.max(boxes) > 2.0:
                    boxes[:, [0, 2]] /= float(self._in_h)
                    boxes[:, [1, 3]] /= float(self._in_w)

                min_sc = min(BOTTLE_CONF_THRESH, OTHER_CONFLICT_THRESH)
                for i in range(len(scores)):
                    sc = float(scores[i])
                    if sc < min_sc:
                        continue
                    cid = int(round(float(classes[i])))
                    box = _unletterbox_box(boxes[i], self._in_w, self._in_h, pad_info)
                    if cid in BOTTLE_IDS:
                        if sc >= BOTTLE_CONF_THRESH:
                            raw_bottles.append((sc, box))
                    elif cid not in BOTTLE_LIKE_IDS and sc >= OTHER_CONFLICT_THRESH:
                        other_objs.append((sc, cid, box))

            filtered = []
            for sc, box in sorted(raw_bottles, key=lambda x: x[0], reverse=True):
                ymin, xmin, ymax, xmax = box
                bw = xmax - xmin
                bh = ymax - ymin
                if bw < 0.025 or bh < 0.05:
                    continue
                aspect_hw = (bh * h) / max(1.0, bw * w)
                if not (MIN_ASPECT_HW <= aspect_hw <= MAX_ASPECT_HW):
                    continue
                if any(_compute_iou(box, obox) >= CONFLICT_IOU_THRESH and osc >= sc for osc, _, obox in other_objs):
                    continue
                if any(_compute_iou(box, kb) >= NMS_IOU_THRESH for _, kb in filtered):
                    continue
                filtered.append((sc, box))

            best_corridor = None
            annotated_boxes = []
            for sc, box in filtered:
                ymin, xmin, ymax, xmax = box
                cx = 0.5 * (xmin + xmax)
                bh = ymax - ymin
                in_corridor = (BOTTLE_CENTER_MIN_X <= cx <= BOTTLE_CENTER_MAX_X)
                # Yêu cầu ĐỒNG THỜI đáy chai sát mũi xe (ymax >= 0.86) VÀ chiều cao đủ lớn (bh >= 0.34)
                # để tránh né sớm khi chai còn ở xa; chỉ dự phòng khi chai chiếm >= 48% chiều cao ảnh
                frame_close = in_corridor and (
                    (ymax >= BOTTLE_TRIGGER_YMAX and bh >= BOTTLE_TRIGGER_H_RATIO)
                    or (bh >= BOTTLE_VERY_CLOSE_H_RATIO)
                )
                annotated_boxes.append((sc, box, in_corridor, frame_close))
                if in_corridor:
                    # Ưu tiên chai gần nhất (đáy ymax lớn nhất / chiều cao lớn nhất)
                    score_dist = ymax + bh * 0.5
                    if best_corridor is None or score_dist > best_corridor[4]:
                        best_corridor = (sc, cx, bh, ymax, score_dist, frame_close)

            now_ts = time.monotonic()
            with self._lock:
                self._last_boxes = annotated_boxes
                if best_corridor is not None:
                    sc, cx, bh, ymax, _, frame_close = best_corridor
                    self._recent_window.append((now_ts, frame_close, cx, bh, ymax, sc))
                    self._last_detect_ts = now_ts
                else:
                    self._recent_window.append((now_ts, False, 0.5, 0.0, 0.0, 0.0))

                # Lọc bỏ các mẫu quá cũ trong cửa sổ
                fresh = [item for item in self._recent_window if (now_ts - item[0]) <= BOTTLE_STALE_SEC]
                close_hits = [item for item in fresh if item[1]]
                found_hits = [item for item in fresh if item[3] > 0.0]

                self._confirm_hits = len(close_hits)
                if found_hits:
                    med_cx = float(np.median([x[2] for x in found_hits]))
                    med_bh = float(np.median([x[3] for x in found_hits]))
                    med_ymax = float(np.median([x[4] for x in found_hits]))
                    med_sc = float(np.median([x[5] for x in found_hits]))
                else:
                    med_cx, med_bh, med_ymax, med_sc = 0.5, 0.0, 0.0, 0.0

                # Chỉ kích hoạt né khi >= 3/4 khung gần nhất đều xác nhận gần VÀ giá trị trung vị đạt ngưỡng AND
                median_close = (
                    (med_ymax >= BOTTLE_TRIGGER_YMAX and med_bh >= BOTTLE_TRIGGER_H_RATIO)
                    or (med_bh >= BOTTLE_VERY_CLOSE_H_RATIO)
                )
                too_close = bool(len(close_hits) >= BOTTLE_CONFIRM_HITS and median_close)

                self._state.update({
                    "ready": True,
                    "model_loaded": True,
                    "bottle_found": len(found_hits) > 0,
                    "bottle_any": len(annotated_boxes) > 0 or len(found_hits) > 0,
                    "bottle_cx": med_cx,
                    "bottle_h": med_bh,
                    "bottle_ymax": med_ymax,
                    "bottle_conf": med_sc,
                    "confirm_count": self._confirm_hits,
                    "too_close": too_close,
                })
                if found_hits and (now_ts - self._last_debug_log_t) >= 0.5:
                    self._last_debug_log_t = now_ts
                    print(
                        f"[Bottle] cx={med_cx:.2f} h={med_bh:.2f} ymax={med_ymax:.2f} "
                        f"conf={med_sc:.2f} hits={self._confirm_hits}/{BOTTLE_CONFIRM_WINDOW} "
                        f"NE={'YES' if too_close else 'no'}"
                    )
        except Exception as e:
            with self._lock:
                self._state["error"] = str(e)

    def _draw_overlay(self, cv2_mod, bgr_frame):
        out = bgr_frame.copy()
        h, w = out.shape[:2]

        # Hai vạch mảnh đánh dấu vùng hành lang trước mũi xe + vạch ngang ngưỡng kích hoạt né
        x_l = int(w * BOTTLE_CENTER_MIN_X)
        x_r = int(w * BOTTLE_CENTER_MAX_X)
        y_trig = int(h * BOTTLE_TRIGGER_YMAX)
        cv2_mod.line(out, (x_l, 0), (x_l, h), (235, 165, 60), 1)
        cv2_mod.line(out, (x_r, 0), (x_r, h), (235, 165, 60), 1)
        cv2_mod.line(out, (x_l, y_trig), (x_r, y_trig), (60, 140, 245), 1)

        with self._lock:
            boxes = list(self._last_boxes)

        for sc, box, in_corridor, is_close in boxes:
            ymin, xmin, ymax, xmax = box
            x1 = max(0, int(xmin * w))
            y1 = max(0, int(ymin * h))
            x2 = min(w - 1, int(xmax * w))
            y2 = min(h - 1, int(ymax * h))
            # Đỏ nếu chai đủ gần cần né, xanh lá nếu đang quan sát
            color = (48, 59, 255) if is_close else (60, 210, 80)
            cv2_mod.rectangle(out, (x1, y1), (x2, y2), color, 2)
            label = "CHAI NUOC - NE!" if is_close else "CHAI NUOC"
            ty = max(16, y1 - 6)
            cv2_mod.putText(out, label, (x1, ty), cv2_mod.FONT_HERSHEY_SIMPLEX, 0.48, color, 2, cv2_mod.LINE_AA)

        return out
