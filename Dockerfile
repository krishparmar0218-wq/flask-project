# Stage 1: Build dependencies
FROM python:3.13-slim AS builder

WORKDIR /app

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Remove pip from application virtual environment
RUN /opt/venv/bin/python -m pip uninstall -y pip


# Stage 2: Runtime
FROM python:3.13-slim AS runtime

WORKDIR /app

# Remove unnecessary system pip
RUN /usr/local/bin/python -m pip uninstall -y pip

COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY app.py .

# Create a non-root user
RUN useradd --create-home appuser

RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--access-logfile", "-", "app:app"]
