from prometheus_client import start_http_server, Gauge
import time
import subprocess

execution_time = Gauge(
    'algorithm_execution_time',
    'Execution time of algorithms',
    ['algorithm', 'input_size']
)

def run_benchmark():
    try:
        result = subprocess.check_output(["python", "benchmark/runner.py"]).decode()

        for line in result.strip().split("\n"):
            size, algo, t = line.split(",")
            execution_time.labels(algorithm=algo, input_size=size).set(float(t))
    except Exception as e:
        print("Error:", e)

if __name__ == "__main__":
    print("🚀 Starting Prometheus exporter on port 8000...")

    start_http_server(8000)

    while True:
        run_benchmark()
        time.sleep(5)