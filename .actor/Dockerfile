FROM apify/actor-python:3.12

WORKDIR /usr/src/app

# Install the existing pyfunda package and its declared runtime dependencies.
COPY pyproject.toml README.md ./
COPY funda ./funda
RUN pip install --no-cache-dir .

# Apify SDK is included in the official Apify Python base image.
COPY main.py ./main.py

CMD ["python", "main.py"]
