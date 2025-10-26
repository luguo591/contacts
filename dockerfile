FROM python:3.13-slim

WORKDIR /app
RUN pip install flask

COPY app.py .

EXPOSE 8000
CMD ["python", "-m", "app.main"]