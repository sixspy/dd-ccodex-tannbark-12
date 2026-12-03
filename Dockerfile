FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV TANNBARK_DB=/data/tannbark.db
RUN mkdir -p /data
EXPOSE 13240
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "13240"]