import os
import time
from datetime import datetime

SAVE_DIR = os.path.dirname(os.path.abspath(__file__))
WIDTH = 640
HEIGHT = 480


def has_display():
    return bool(os.environ.get("DISPLAY"))


def test_with_picamera2():
    from picamera2 import Picamera2

    print("[INFO] Phát hiện thư viện picamera2 -> Test Camera CSI trên Raspberry Pi 4...")
    picam2 = Picamera2()
    config = picam2.create_preview_configuration(main={"size": (WIDTH, HEIGHT), "format": "RGB888"})
    picam2.configure(config)
    picam2.start()
    time.sleep(1.0)  # Chờ ổn định sáng / cân bằng trắng

    try:
        frame = picam2.capture_array()
        out_path = os.path.join(SAVE_DIR, "test_cam_pi4.jpg")
        picam2.capture_file(out_path)
        print(f"[OK] Đọc khung hình thành công: {frame.shape[1]}x{frame.shape[0]}")
        print(f"[OK] Đã lưu ảnh test tại: {out_path}")

        if has_display():
            import cv2

            print("[INFO] Mở cửa sổ xem trực tiếp (Nhấn 's' để chụp thêm, 'q' để thoát)...")
            prev_t = time.monotonic()
            while True:
                img = picam2.capture_array()
                now = time.monotonic()
                fps = 1.0 / max(0.001, now - prev_t)
                prev_t = now

                cv2.putText(
                    img,
                    f"Pi4 CSI Cam | FPS: {fps:.1f}",
                    (10, 28),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2,
                )
                cv2.imshow("Test Camera Pi 4 (q: thoat, s: chup)", img)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord("s"):
                    snap = os.path.join(SAVE_DIR, f"snap_{datetime.now().strftime('%H%M%S')}.jpg")
                    cv2.imwrite(snap, img)
                    print(f"[OK] Đã chụp: {snap}")
            cv2.destroyAllWindows()
        else:
            print("[INFO] Đang chạy SSH không có màn hình Desktop -> Chỉ kiểm tra FPS 3 giây...")
            t0 = time.monotonic()
            frames = 0
            while (time.monotonic() - t0) < 3.0:
                _ = picam2.capture_array()
                frames += 1
            print(f"[OK] Camera hoạt động ổn định! Tốc độ đo được: {frames / 3.0:.1f} FPS")

    finally:
        picam2.stop()
        print("[INFO] Đã đóng Camera CSI an toàn.")


def test_with_opencv(cam_index=0):
    import cv2

    print(f"[INFO] Không dùng được picamera2 -> Chuyển sang test OpenCV (Camera index {cam_index})...")
    cap = cv2.VideoCapture(cam_index)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)

    if not cap.isOpened():
        print("[LOI] Không mở được camera! Kiểm tra lại cáp CSI/USB hoặc chạy: rpicam-hello")
        return

    try:
        ret, frame = cap.read()
        if not ret or frame is None:
            print("[LOI] Mở được thiết bị nhưng không đọc được khung hình.")
            return

        out_path = os.path.join(SAVE_DIR, "test_cam_pi4.jpg")
        cv2.imwrite(out_path, frame)
        print(f"[OK] Đọc khung hình thành công: {frame.shape[1]}x{frame.shape[0]}")
        print(f"[OK] Đã lưu ảnh test tại: {out_path}")

        if has_display():
            print("[INFO] Mở cửa sổ xem trực tiếp (Nhấn 's' để chụp thêm, 'q' để thoát)...")
            prev_t = time.monotonic()
            while True:
                ret, img = cap.read()
                if not ret:
                    break
                now = time.monotonic()
                fps = 1.0 / max(0.001, now - prev_t)
                prev_t = now

                cv2.putText(
                    img,
                    f"Pi4 OpenCV Cam | FPS: {fps:.1f}",
                    (10, 28),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2,
                )
                cv2.imshow("Test Camera Pi 4 (q: thoat, s: chup)", img)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord("s"):
                    snap = os.path.join(SAVE_DIR, f"snap_{datetime.now().strftime('%H%M%S')}.jpg")
                    cv2.imwrite(snap, img)
                    print(f"[OK] Đã chụp: {snap}")
            cv2.destroyAllWindows()
        else:
            print("[INFO] Đang chạy SSH không có màn hình Desktop -> Chỉ kiểm tra FPS 3 giây...")
            t0 = time.monotonic()
            frames = 0
            while (time.monotonic() - t0) < 3.0:
                ret, _ = cap.read()
                if ret:
                    frames += 1
            print(f"[OK] Camera hoạt động ổn định! Tốc độ đo được: {frames / 3.0:.1f} FPS")

    finally:
        cap.release()
        print("[INFO] Đã đóng Camera OpenCV an toàn.")


if __name__ == "__main__":
    try:
        test_with_picamera2()
    except ImportError:
        test_with_opencv(0)
    except Exception as e:
        print(f"[CANH BAO] Lỗi picamera2 ({e}) -> Thử fallback sang OpenCV...")
        test_with_opencv(0)
