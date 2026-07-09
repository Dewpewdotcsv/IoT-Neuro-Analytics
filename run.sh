#!/bin/bash
echo "Precomputing dashboard data..."
python scripts/precompute.py

echo "Starting Neuromotor Analytics API..."
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
