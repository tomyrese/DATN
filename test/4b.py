import time
from gpiozero import DigitalOutputDevice, PWMOutputDevice

PWM_FREQ = 1000

# ==================== TB6612 TRÁI (U_TB1) ====================
PWMA_L = PWMOutputDevice(13, frequency=PWM_FREQ)  # Pin 33
AIN2_L = DigitalOutputDevice(19)                  # Pin 35
AIN1_L = DigitalOutputDevice(26)                  # Pin 37

# ==================== TB6612 PHẢI (U_TB2) ====================
PWMA_R = PWMOutputDevice(12, frequency=PWM_FREQ)  # Pin 32
AIN2_R = DigitalOutputDevice(16)                  # Pin 36 (đảo từ Pin 38 để đổi chiều quay)
AIN1_R = DigitalOutputDevice(20)                  # Pin 38 (đảo từ Pin 36 để đổi chiều quay)


def drive_motor(in1, in2, pwm, speed):
    speed = max(-1.0, min(1.0, speed))
    if speed > 0:
        in1.on()
        in2.off()
        pwm.value = speed
    elif speed < 0:
        in1.off()
        in2.on()
        pwm.value = abs(speed)
    else:
        in1.on()
        in2.on()
        pwm.value = 1.0


def stop_all():
    drive_motor(AIN1_L, AIN2_L, PWMA_L, 0)
    drive_motor(AIN1_R, AIN2_R, PWMA_R, 0)


try:
    print("Test 2 bánh TRÁI tiến (0.8s)...")
    drive_motor(AIN1_L, AIN2_L, PWMA_L, 0.35)
    time.sleep(0.8)
    stop_all()
    time.sleep(0.5)

    print("Test 2 bánh PHẢI tiến (0.8s)...")
    drive_motor(AIN1_R, AIN2_R, PWMA_R, 0.35)
    time.sleep(0.8)
    stop_all()
    time.sleep(0.5)

    print("Test cả 4 bánh TIẾN (0.8s)...")
    drive_motor(AIN1_L, AIN2_L, PWMA_L, 0.35)
    drive_motor(AIN1_R, AIN2_R, PWMA_R, 0.35)
    time.sleep(0.8)
    stop_all()

finally:
    AIN1_L.off(); AIN2_L.off(); PWMA_L.value = 0
    AIN1_R.off(); AIN2_R.off(); PWMA_R.value = 0
    print("Hoàn tất test khối động cơ.")