FROM python:3.12-slim

# faiss-cpu dynamically links OpenMP; python:3.12-slim doesn't ship it by
# default, which causes "ImportError: libgomp.so.1" on `import faiss`.
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

ENV HF_HOME=/app/.cache/huggingface
# nbconvert's ExecutePreprocessor starts the kernel in the notebook's own
# directory (notebooks/), not the process cwd, so imports of top-level
# packages (storage, contracts, bronze, ...) need PYTHONPATH set explicitly.
ENV PYTHONPATH=/app
WORKDIR /app

COPY requirements.txt .
# Install the CPU-only torch wheel first so sentence-transformers' transitive
# `torch` dependency is already satisfied and pip doesn't pull the much
# larger CUDA build (irrelevant on this CPU-only container).
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["jupyter", "nbconvert", "--to", "notebook", "--execute", \
     "--ExecutePreprocessor.timeout=1200", \
     "--output", "executed_pipeline_guitarra_clasica.ipynb", "--output-dir", "notebooks", \
     "notebooks/pipeline_guitarra_clasica.ipynb"]
