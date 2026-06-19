import time
import random
import tracemalloc
import concurrent.futures
import sys
import os

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT_ROOT)

from algorithms.bubble_sort import bubble_sort
from algorithms.quick_sort import quick_sort
from algorithms.insertion_sort import insertion_sort
from algorithms.selection_sort import selection_sort
from algorithms.merge_sort import merge_sort
from algorithms.heap_sort import heap_sort
from algorithms.search import linear_search, binary_search

ALGORITHMS = {
    "bubble": bubble_sort,
    "quick": quick_sort,
    "insertion": insertion_sort,
    "selection": selection_sort,
    "merge": merge_sort,
    "heap": heap_sort,
    "linear_search": linear_search,
    "binary_search": binary_search
}

ALGORITHM_METADATA = {
    "bubble": {"name": "Bubble Sort", "best": "O(n)", "worst": "O(n²)", "avg": "O(n²)", "space": "O(1)", "stable": True},
    "quick": {"name": "Quick Sort", "best": "O(n log n)", "worst": "O(n²)", "avg": "O(n log n)", "space": "O(log n)", "stable": False},
    "insertion": {"name": "Insertion Sort", "best": "O(n)", "worst": "O(n²)", "avg": "O(n²)", "space": "O(1)", "stable": True},
    "selection": {"name": "Selection Sort", "best": "O(n²)", "worst": "O(n²)", "avg": "O(n²)", "space": "O(1)", "stable": False},
    "merge": {"name": "Merge Sort", "best": "O(n log n)", "worst": "O(n log n)", "avg": "O(n log n)", "space": "O(n)", "stable": True},
    "heap": {"name": "Heap Sort", "best": "O(n log n)", "worst": "O(n log n)", "avg": "O(n log n)", "space": "O(1)", "stable": False},
    "linear_search": {"name": "Linear Search", "best": "O(1)", "worst": "O(n)", "avg": "O(n)", "space": "O(1)", "stable": True},
    "binary_search": {"name": "Binary Search", "best": "O(1)", "worst": "O(log n)", "avg": "O(log n)", "space": "O(1)", "stable": True},
}

def generate_data(size: int, distribution: str = "random") -> list:
    if distribution == "sorted":
        return list(range(size))
    elif distribution == "reverse":
        return list(range(size, 0, -1))
    elif distribution == "nearly_sorted":
        arr = list(range(size))
        # Swap 5% of elements
        for _ in range(max(1, size // 20)):
            i, j = random.randint(0, size - 1), random.randint(0, size - 1)
            arr[i], arr[j] = arr[j], arr[i]
        return arr
    else:  # random
        return [random.randint(0, 10000) for _ in range(size)]

def _compile_custom_algorithm(name: str, code: str):
    forbidden = ["import os", "import sys", "import subprocess", "__import__",
                 "eval(", "exec(", "open(", "compile("]
    for f in forbidden:
        if f in code:
            raise ValueError(f"Forbidden construct detected: '{f}'")

    namespace = {"__builtins__": {"range": range, "len": len, "int": int,
                                   "float": float, "list": list, "sorted": sorted,
                                   "min": min, "max": max, "abs": abs,
                                   "enumerate": enumerate, "zip": zip,
                                   "True": True, "False": False, "None": None}}
    try:
        exec(code, namespace)
    except Exception as e:
        raise ValueError(f"Failed to compile custom algorithm: {e}")

    func = None
    for k, v in namespace.items():
        if callable(v) and k != "__builtins__":
            func = v
            break
    if func is None:
        raise ValueError("No function found in custom code.")
    return func

def _worker_run(algo_name: str, custom_code: str, data: list, is_search: bool):
    """Run in a worker process."""
    if custom_code:
        func = _compile_custom_algorithm(algo_name, custom_code)
    else:
        func = ALGORITHMS[algo_name]

    tracemalloc.start()
    start_time = time.perf_counter()
    try:
        if is_search:
            # For search, target a random element in the list, or random number
            target = random.choice(data) if data else 0
            func(data, target)
        else:
            func(data.copy())
    finally:
        end_time = time.perf_counter()
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        
    return end_time - start_time, peak

def benchmark_run(algo_name: str, custom_code: str, size: int, distribution: str, runs: int = 3, timeout: int = 30):
    is_search = "search" in algo_name and not custom_code
    
    times = []
    memories = []
    
    with concurrent.futures.ProcessPoolExecutor(max_workers=1) as executor:
        for _ in range(runs):
            data = generate_data(size, distribution)
            future = executor.submit(_worker_run, algo_name, custom_code, data, is_search)
            try:
                exec_time, peak_memory = future.result(timeout=timeout)
                times.append(exec_time)
                memories.append(peak_memory)
            except concurrent.futures.TimeoutError:
                return {"status": "timeout", "execution_time": -1, "peak_memory": -1}
            except Exception as e:
                return {"status": "error", "error": str(e), "execution_time": -1, "peak_memory": -1}
                
    times.sort()
    memories.sort()
    return {
        "status": "success", 
        "execution_time": times[len(times)//2], 
        "peak_memory": memories[len(memories)//2]
    }
