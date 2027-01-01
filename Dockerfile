FROM python:3.13-slim
# Lets the same image run on AWS Lambda. Everywhere else this file does nothing.
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0 /lambda-adapter /opt/extensions/lambda-adapter

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py prepare.py mcp_server.py ./
COPY simplifier simplifier
COPY static static
COPY questions questions
# The brackets make these two optional: the checks on GitHub build the image without the voice and the demo's books.
COPY model[s] models
COPY demo-dat[a] demo-data

RUN useradd --create-home reader && mkdir -p data && chown reader data
USER reader
ENV PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
