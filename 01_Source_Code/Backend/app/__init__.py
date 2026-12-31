# NewNivaran Agentic Grievance Redressal Package
import os

# Prevent OpenBLAS/OMP thread-pool memory exhaustion on Windows multi-core hosts
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
