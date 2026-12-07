import time
import RPi.GPIO as GPIO

# ==================== CẤU HÌNH CHÂN DÒ LINE (BCM) ====================
LINE_L = 10  # Pin 19
LINE_C = 9   # Pin 21
LINE_R = 11  # Pin 23

GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

for pin in [LINE_L, LINE_C, LINE_R]:
    GPIO.setup(pin, GPIO.IN)

print("Bắt đầu test cảm biến dò line (Pin 19, 21, 23)... Nhấn Ctrl+C để dừng.")
print("Lưu ý: Thông thường 1 = Gặp vạch đen | 0 = Nền trắng (tùy biến trở trên mạch)\n")

try:
    while True:
        val_l = GPIO.input(LINE_L)
        val_c = GPIO.input(LINE_C)
        val_r = GPIO.input(LINE_R)

        # Hiển thị trực quan trạng thái 3 mắt đọc
        bar_l = "[ĐEN]" if val_l == 1 else "[   ]"
        bar_c = "[ĐEN]" if val_c == 1 else "[   ]"
        bar_r = "[ĐEN]" if val_r == 1 else "[   ]"

        print(f"L (Pin 19): {val_l} {bar_l}  |  C (Pin 21): {val_c} {bar_c}  |  R (Pin 23): {val_r} {bar_r}", end="\r")
        time.sleep(0.08)

except KeyboardInterrupt:
    print("\nĐã dừng test dò line.")

finally:
    # Chỉ dọn dẹp 3 chân của cảm biến dò line
    GPIO.cleanup([LINE_L, LINE_C, LINE_R])
    print("Đã giải phóng GPIO dò line an toàn.")