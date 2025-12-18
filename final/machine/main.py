# main.py — ESP32 (MicroPython)
# Управление моторами по UDP: F,<pct> — вперёд, B,<pct> — назад, S — стоп
# Включён watchdog: если команды не приходят дольше WATCHDOG_S — моторы останавливаются

import network
import socket
import time
from MX1508 import MX1508

# Настройки Wi-Fi
ssid = "iPhone 16 Pro(Антон)"
password = "1234567890"

#  Настройки UDP
UDP_PORT = 9999
WATCHDOG_TIMEOUT = 10  # секунды: если дольше нет команд — стоп

#  Инициализация моторов (GPIO пины IN1, IN2)
motor_L = MX1508(2, 4)  # левый мотор
motor_R = MX1508(19, 18)  # правый мотор


def pct_to_duty(percent):
    """Переводит проценты (0–100) в значение ШИМ (0–1023) для ESP32."""
    percent = max(0, min(100, int(percent)))  # ограничиваем диапазон
    return int(1023 * percent / 100)


def stop():
    """Останавливает оба мотора."""
    motor_L.stop()
    motor_R.stop()


def forward_pct(percent):
    """Запускает моторы вперёд с заданной скоростью (%)."""
    duty = pct_to_duty(percent)
    motor_L.forward(duty)
    motor_R.forward(duty)


def backward_pct(percent):
    """Запускает моторы назад с заданной скоростью (%)."""
    duty = pct_to_duty(percent)
    motor_L.reverse(duty)
    motor_R.reverse(duty)


#  Подключение к Wi-Fi
# Создаём объект для управления Wi-Fi в режиме клиента (STA = Station)
sta = network.WLAN(network.STA_IF)
sta.active(False)
sta.active(True)  # Включаем Wi-Fi модуль

# Подключаемся только если ещё не подключены
if not sta.isconnected():
    print(f"Connecting to Wi-Fi '{ssid}'...")
    sta.connect(ssid, password)

    # Ждём подключения с таймаутом (максимум 15 секунд)
    start_time = time.time()
    while not sta.isconnected() and (time.time() - start_time) < 15:
        time.sleep(0.2)  # даём время Wi-Fi-стеку и не грузим CPU

# Проверяем результат подключения
if sta.isconnected():
    print("Wi-Fi: connected")
    print("IP config:", sta.ifconfig())
else:
    print("Wi-Fi: FAILED to connect! Check SSID/password or router.")

# Безопасный старт: моторы выключены
stop()

#  Настройка UDP-сервера
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  # UDP сокет
sock.bind(("0.0.0.0", UDP_PORT))  # принимаем с любого IP на порт UDP_PORT
sock.settimeout(0.1)
print(f"UDP server listening on port {UDP_PORT}...")

last_command_time = time.time()

try:
    while True:
        #  Приём команды
        try:
            # recvfrom() блокирует выполнение, но можно задать таймаут через settimeout(),
            data, addr = sock.recvfrom(128)
            last_command_time = time.time()
            msg = data.decode().strip()

            if not msg:
                continue

            cmd = msg[0].upper()
            speed_pct = None

            # Парсинг команды
            if "," in msg:
                try:
                    speed_pct = int(msg.split(",")[1])
                except ValueError:
                    pass  # игнорируем некорректное число

            # Обработка команд
            if cmd == "F":  # Вперёд
                forward_pct(speed_pct if speed_pct is not None else 70)
                sock.sendto(b"ACK\n", addr)

            elif cmd == "B":  # Назад
                backward_pct(speed_pct if speed_pct is not None else 60)
                sock.sendto(b"ACK\n", addr)

            elif cmd == "S":  # Стоп
                stop()
                sock.sendto(b"ACK\n", addr)

            elif cmd == "T":  # Проверка связи
                sock.sendto(b"OK\n", addr)

        except OSError:
            pass

        #  Watchdog: остановка при отсутствии команд
        if time.time() - last_command_time > WATCHDOG_TIMEOUT:
            stop()

        # Небольшая пауза, чтобы не грузить процессор
        time.sleep(0.01)

except KeyboardInterrupt:
    pass

finally:
    stop()
    try:
        sock.close()
    except:
        pass
    print("Bye")