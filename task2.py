import re
import time
import math
import mmh3

LOG_FILE = "lms-stage-access.log"

IP_PATTERN = re.compile(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b")


class HyperLogLog:
    def __init__(self, p=14):
        self.p = p
        self.m = 1 << p
        self.registers = [0] * self.m
        self.alpha = self._get_alpha()
        self.small_range_correction = 5 * self.m / 2

    def _get_alpha(self):
        if self.p == 4:
            return 0.673
        elif self.p == 5:
            return 0.697
        elif self.p == 6:
            return 0.709
        else:
            return 0.7213 / (1 + 1.079 / self.m)

    def add(self, item):
        x = mmh3.hash(str(item), signed=False)
        j = x & (self.m - 1)
        w = x >> self.p
        self.registers[j] = max(self.registers[j], self._rho(w))

    def _rho(self, w):
        return len(bin(w)) - 2 if w > 0 else 32

    def count(self):
        z = sum(2.0**-r for r in self.registers)
        estimate = self.alpha * self.m * self.m / z

        if estimate <= self.small_range_correction:
            empty_registers = self.registers.count(0)

            if empty_registers > 0:
                return self.m * math.log(self.m / empty_registers)

        return estimate


def is_valid_ip(ip: str) -> bool:
    parts = ip.split(".")

    if len(parts) != 4:
        return False

    return all(part.isdigit() and 0 <= int(part) <= 255 for part in parts)


def load_ip_addresses(file_path: str):
    with open(file_path, "r", encoding="utf-8") as file:
        for line in file:
            match = IP_PATTERN.search(line)

            if not match:
                continue

            ip = match.group()

            if is_valid_ip(ip):
                yield ip


def count_unique_exact(file_path: str) -> int:
    unique_ips = set()

    for ip in load_ip_addresses(file_path):
        unique_ips.add(ip)

    return len(unique_ips)


def count_unique_hll(file_path: str) -> float:
    hll = HyperLogLog(p=14)

    for ip in load_ip_addresses(file_path):
        hll.add(ip)

    return hll.count()


def measure_time(func, file_path: str):
    start = time.perf_counter()
    result = func(file_path)
    end = time.perf_counter()

    return result, end - start


if __name__ == "__main__":
    exact_count, exact_time = measure_time(count_unique_exact, LOG_FILE)
    hll_count, hll_time = measure_time(count_unique_hll, LOG_FILE)

    print("Результати порівняння:")
    print(f"{'':<30}{'Точний підрахунок':>20}{'HyperLogLog':>15}")
    print(f"{'Унікальні елементи':<30}" f"{exact_count:>20.1f}" f"{hll_count:>15.1f}")
    print(f"{'Час виконання (сек.)':<30}" f"{exact_time:>20.5f}" f"{hll_time:>15.5f}")
