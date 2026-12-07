import time
import RPi.GPIO as GPIO

# ==================== CẤU HÌNH CHÂN (BCM) ====================
# Cảm biến Trái (U_US1)
TRIG_L = 17  # Pin 11
ECHO_L = 27  # Pin 13

# Cảm biến Phải (U_US2)
TRIG_R = 23  # Pin 16
ECHO_R = 24  # Pin 18

GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

for pin in [TRIG_L, TRIG_R]:
    GPIO.setup(pin, GPIO.OUT)
    GPIO.output(pin, False)

for pin in [ECHO_L, ECHO_R]:
    GPIO.setup(pin, GPIO.IN)

time.sleep(0.3)  # Ổn định cảm biến ban đầu


def read_distance(trig_pin, echo_pin):
    """Đo khoảng cách (cm) cho 1 cảm biến, trả về None nếu mất tín hiệu Echo"""
    # Phát xung kích hoạt 10us
    GPIO.output(trig_pin, True)
    time.sleep(0.00001)
    GPIO.output(trig_pin, False)

    pulse_start = time.time()
    pulse_end = time.time()
    timeout = pulse_start + 0.03  # Giới hạn tối đa ~5m để không treo vòng lặp

    # Chờ ECHO lên mức HIGH
    while GPIO.input(echo_pin) == 0:
        pulse_start = time.time()
        if pulse_start > timeout:
            return None

    # Chờ ECHO hạ về mức LOW
    while GPIO.input(echo_pin) == 1:
        pulse_end = time.time()
        if pulse_end > timeout:
            return None

    duration = pulse_end - pulse_start
    distance = (duration * 34300) / 2
    return round(distance, 1)


try:
    print("Bắt đầu test 2 cảm biến HC-SR04... (Nhấn Ctrl+C để dừng)")
    while True:
        # 1. Đọc cảm biến Trái
        dist_l = read_distance(TRIG_L, ECHO_L)
        
        # Nghỉ 30ms để sóng siêu âm bên trái tắt hẳn, tránh dội nhiễu sang bên phải
        time.sleep(0.03)
        
        # 2. Đọc cảm biến Phải
        dist_r = read_distance(TRIG_R, ECHO_R)

        # Hiển thị kết quả
        str_l = f"{dist_l:5.1f} cm" if dist_l is not None else " Mất Echo"
        str_r = f"{dist_r:5.1f} cm" if dist_r is not None else " Mất Echo"

        print(f"Trái (Pin 11/13): {str_l}  |  Phải (Pin 16/18): {str_r}", end="\r")
        
        time.sleep(0.1)

except KeyboardInterrupt:
    print("\nĐã dừng test cảm biến.")

finally:
    # Chỉ giải phóng 4 chân của 2 cảm biến HC-SR04, giữ nguyên trạng thái các chân khác
    GPIO.cleanup([TRIG_L, ECHO_L, TRIG_R, ECHO_R])
    print("Đã dọn dẹp GPIO an toàn.")