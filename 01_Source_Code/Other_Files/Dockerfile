FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OPENBLAS_NUM_THREADS=1 \
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

WORKDIR /workspace/newnivaran_backend

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY newnivaran_backend/requirements.txt /workspace/newnivaran_backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /workspace/newnivaran_backend/requirements.txt

COPY other/grievance_category_master.csv /workspace/grievance_category_master.csv
COPY other/department_directory.csv /workspace/department_directory.csv
COPY other/mock_grievance_history.csv /workspace/mock_grievance_history.csv
COPY policy_updates /workspace/policy_updates
COPY Frontend/stitch_newnivaran_ai_grievance_redressal /workspace/Frontend/stitch_newnivaran_ai_grievance_redressal
COPY newnivaran_backend/app /workspace/newnivaran_backend/app
COPY newnivaran_backend/scripts /workspace/newnivaran_backend/scripts
COPY newnivaran_backend/workflows /workspace/newnivaran_backend/workflows
COPY newnivaran_backend/artifacts /workspace/newnivaran_backend/artifacts

RUN mkdir -p /workspace/newnivaran_backend/uploads /workspace/newnivaran_backend/artifacts \
    && useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /workspace

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=8s --start-period=45s --retries=3 \
    CMD curl -fsS http://127.0.0.1:${PORT:-8000}/healthz || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --backlog 2048 --timeout-keep-alive 30 --log-level warning"]
