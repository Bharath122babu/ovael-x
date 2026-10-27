FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLBACKEND=Agg
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-hin ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 ovael && useradd --uid 10001 --gid ovael --no-create-home ovael \
    && mkdir -p /data/uploads /data/memory && chown -R ovael:ovael /data
COPY pyproject.toml constraints-tested.txt requirements.lock ./
COPY src ./src
COPY scripts ./scripts
RUN pip install --no-cache-dir --require-hashes -r requirements.lock && pip install --no-cache-dir --no-deps .
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz',timeout=4)"
CMD ["uvicorn","adaptive_backend.app:create_app","--factory","--host","0.0.0.0","--port","8000","--no-access-log","--proxy-headers"]
