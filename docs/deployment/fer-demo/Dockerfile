# FER expression demo (tools/expression_monitor). Versions pinned to the FER-Dataset uv.lock and the
# Face Embedding image. Model weights and the research checkpoint are NOT in the image: they are mounted
# read-only from /srv/fer-demo/models (root-only directory, not web-served).
FROM python:3.12.13-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*
RUN pip wheel --wheel-dir /wheels \
      numpy==2.5.1 opencv-python-headless==4.14.0.94 onnxruntime==1.28.0 onnx==1.22.0 \
      scipy==1.18.0 scikit-image==0.26.0 tqdm==4.70.0 requests==2.32.5 \
      scikit-learn==1.9.0 joblib==1.6.0 \
 && pip wheel --no-deps --wheel-dir /wheels insightface==1.0.1 hsemotion-onnx==0.3.1

FROM python:3.12.13-slim AS runtime
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links /wheels \
      numpy opencv-python-headless onnxruntime onnx scipy scikit-image tqdm requests scikit-learn joblib \
 && pip install --no-cache-dir --no-index --no-deps --find-links /wheels insightface hsemotion-onnx \
 && rm -rf /wheels
COPY app/ /app/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src HOME=/home/app MPLCONFIGDIR=/tmp OMP_NUM_THREADS=1
USER 10003:10003
WORKDIR /app
EXPOSE 8790
CMD ["python", "/app/tools/expression_monitor/server.py", "--host", "0.0.0.0", "--port", "8790", "--per-user"]
