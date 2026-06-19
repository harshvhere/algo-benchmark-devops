# Contributing to AlgoBench PRO

## Adding Built-in Algorithms
1. Create a new file in `algorithms/` (e.g., `radix_sort.py`)
2. Define your function.
3. Import and add it to the `ALGORITHMS` and `ALGORITHM_METADATA` dictionaries in `backend/engine.py`.

## Running Tests
\`\`\`bash
make test
\`\`\`

## Style Guide
- Python: Follow PEP8. Use `flake8`.
- React: Use functional components and hooks.
