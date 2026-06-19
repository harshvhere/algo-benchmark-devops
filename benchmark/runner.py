import sys
import os

# Add parent directory to path so Python can find 'algorithms'
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import time
import random
from algorithms.bubble_sort import bubble_sort
from algorithms.quick_sort import quick_sort


def generate_data(size):
    return [random.randint(0, 10000) for _ in range(size)]


def benchmark(func, data):
    start = time.time()
    func(data.copy())
    end = time.time()
    return end - start


if __name__ == "__main__":
    sizes = [100, 500, 1000]

    for size in sizes:
        data = generate_data(size)

        bubble_time = benchmark(bubble_sort, data)
        quick_time = benchmark(quick_sort, data)

        print(f"{size},bubble,{bubble_time}")
        print(f"{size},quick,{quick_time}")