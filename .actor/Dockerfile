FROM apify/actor-python:3.12

WORKDIR /usr/src/app

# Install the existing pyfunda package and its declared runtime dependencies.
COPY pyproject.toml README.md ./
COPY funda ./funda
RUN pip install --no-cache-dir .

# The Apify SDK is installed from the project's declared dependencies above.
COPY main.py ./main.py

CMD ["python", "main.py"]
