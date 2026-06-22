# AlgoBench PRO 🚀

AlgoBench PRO is a professional, full-stack platform designed for benchmarking, analyzing, and visualizing the performance of various sorting and searching algorithms. It provides a highly interactive and visually stunning web interface to compare how different algorithms scale across various input sizes and data distributions.

Whether you are a student learning about Big-O notation, a developer optimizing a critical function, or a data scientist comparing algorithms, AlgoBench PRO provides the insights you need with real-time execution tracking, AI-powered suggestions, and comprehensive performance metrics.

---

## 🌟 What the Project Does

At its core, AlgoBench PRO allows you to pit different algorithms against each other. You select the algorithms, the input sizes, and the data distribution, and the system executes them, measuring execution time and peak memory usage.

### Key Features

*   **Extensive Algorithm Support**: Comes pre-loaded with 8 built-in algorithms:
    *   *Sorting*: Bubble Sort, Quick Sort, Merge Sort, Heap Sort, Insertion Sort, Selection Sort.
    *   *Searching*: Linear Search, Binary Search.
*   **Custom Algorithm Sandbox**: Want to test your own code? Write or paste your Python functions directly into the browser using the built-in code editor. The backend safely compiles and benchmarks your custom code alongside the built-ins.
*   **Advanced Benchmarking Engine**:
    *   **Data Distributions**: Test how algorithms perform on different types of data: Random, Sorted, Reverse Sorted, or Nearly Sorted arrays.
    *   **Multi-run Averaging**: To eliminate OS-level noise, the engine runs each algorithm/size combination multiple times and returns the median result.
    *   **Memory Tracking**: Tracks the peak memory (in KB) used by each algorithm during execution using Python's `tracemalloc`. 
*   **AI-Powered Insights**: The system analyzes your benchmark results and provides actionable suggestions:
    *   Estimates the Big-O time complexity (e.g., detecting if an algorithm is scaling quadratically $O(n^2)$ or logarithmically $O(n \log n)$).
    *   Flags performance regressions compared to your previous runs.
    *   Recommends the best algorithm for large datasets.
*   **Real-time Visualization**:
    *   **Live Progress**: As benchmarks run asynchronously on the backend, a WebSocket connection streams live progress to the UI.
    *   **Interactive Charts**: View execution times on an Area Chart (with a Logarithmic Scale toggle for comparing vastly different speeds) and peak memory on a Bar Chart.
*   **Tournament Mode**: A single-click feature that throws all available algorithms into a head-to-head battle on a standardized dataset to crown the fastest algorithm.
*   **DevOps & Monitoring Integration**: Fully containerized with Docker, featuring integrated Prometheus metrics scraping and pre-provisioned Grafana dashboards for system-level monitoring.

---

## 🛠️ Tech Stack

*   **Frontend**: React, Vite, Recharts (for data visualization), Lucide React (for icons), Vanilla CSS (Glassmorphism & Dark/Light modes).
*   **Backend**: FastAPI, Python 3.9, SQLite (for persistent run history), WebSockets (for live updates).
*   **Infrastructure**: Docker, Docker Compose, Prometheus, Grafana, Nginx.

---

## 🚀 How to Run the Project

You can run AlgoBench PRO either using Docker (Recommended for the full experience with Grafana/Prometheus) or locally using Python and Node.js.

### Option A: Running with Docker (Recommended)

This is the easiest way to start the entire stack, including the monitoring services.

**Prerequisites**: You must have [Docker](https://docs.docker.com/get-docker/) and Docker Compose installed.

1.  Clone the repository and navigate to the project root:
    ```bash
    cd algo-benchmark-devops
    ```
2.  Start all services using Docker Compose:
    ```bash
    docker-compose up --build -d
    ```
3.  Access the applications in your browser:
    *   **Frontend UI (AlgoBench PRO)**: [http://localhost:5173](http://localhost:5173)
    *   **Backend API Docs (Swagger)**: [http://localhost:8001/docs](http://localhost:8001/docs)
    *   **Grafana Dashboards**: [http://localhost:3000](http://localhost:3000)
    *   **Prometheus**: [http://localhost:9090](http://localhost:9090)

To stop the services, run:
```bash
docker-compose down
```

### Option B: Running Locally (Development Mode)

If you want to modify the code and see changes instantly without rebuilding Docker containers, run the backend and frontend separately.

**Prerequisites**: Python 3.9+ and Node.js 18+ installed.

#### 1. Start the Backend API
Open a terminal in the project root:
```bash
# Optional: Create a virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r backend/requirements.txt

# Start the FastAPI server
python -m uvicorn backend.main:app --reload --port 8001
```

#### 2. Start the Frontend UI
Open a second terminal, navigate to the `frontend` directory:
```bash
cd frontend

# Install Node dependencies
npm install

# Start the Vite development server
npm run dev
```
Access the application at [http://localhost:5173](http://localhost:5173).

*(Note: Running locally bypasses Prometheus and Grafana, but the core application will function perfectly).*

---

## 🎮 How to Use the Platform

1.  **Select Algorithms**: Click the chips (e.g., Bubble Sort, Quick Sort) to toggle which algorithms you want to test.
2.  **Add Custom Code**: Click "+ Custom" to open the code editor. Write a standard Python function (e.g., `def my_sort(arr): ...`) and click Save.
3.  **Configure Parameters**: Select a "Data Distribution" type and enter a comma-separated list of "Input Sizes" (e.g., `100, 1000, 5000`).
4.  **Run**: Click the large blue "Run" button. Watch the live progress bar.
5.  **Analyze**: 
    *   Switch between the "Time Chart", "Memory Chart", and "Data Table" tabs.
    *   Toggle "Log Scale" if fast algorithms (like Quick Sort) are hugging the bottom axis.
    *   Read the "AI Insights" cards below the charts for performance analysis.
6.  **History & Cheat Sheet**: Use the icons in the top right header to view past runs or open the algorithm complexity dictionary.

---

## 🤝 Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md) for details on how to add new algorithms or run the test suite.
