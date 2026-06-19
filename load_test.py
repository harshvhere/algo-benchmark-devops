import requests
import time
import concurrent.futures

API_URL = "http://localhost:8001"

def fire_request():
    payload = {
        "algorithms": ["quick"],
        "sizes": [1000, 2000],
        "distribution": "random",
        "runs": 1,
        "timeout": 10
    }
    try:
        start = time.time()
        res = requests.post(f"{API_URL}/run-benchmark", json=payload)
        return res.status_code, time.time() - start
    except Exception as e:
        return 500, str(e)

print("Starting load test with 50 concurrent requests...")
start_time = time.time()
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
    futures = [executor.submit(fire_request) for _ in range(50)]
    results = [f.result() for f in concurrent.futures.as_completed(futures)]

successes = sum(1 for r in results if r[0] == 200)
print(f"Load test complete in {time.time() - start_time:.2f}s")
print(f"Successes: {successes}/50")
