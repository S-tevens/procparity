FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends libseccomp2 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir -e .
COPY samples ./samples
COPY eval ./eval
RUN useradd --system --create-home procparity && mkdir -p /app/var && chown procparity /app/var
USER procparity
EXPOSE 8501
CMD ["uvicorn", "procparity.api:app", "--host", "0.0.0.0", "--port", "8501"]
