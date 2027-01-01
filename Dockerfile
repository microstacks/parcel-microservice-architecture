FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/ .
COPY tests/ /tests/
USER nobody
CMD ["python", "-u", "main.py"]
