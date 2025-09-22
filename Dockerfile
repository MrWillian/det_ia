FROM python:3.9-slim

WORKDIR /app

# Instalar dependências do sistema
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements e instalar dependências Python
COPY app/requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copiar código da aplicação
COPY app/src/ ./src/
COPY app/src/input/ ./src/input/

# Criar diretório de output
RUN mkdir -p /app/output && chmod -R 777 /app/output

# Definir variáveis de ambiente
ENV PYTHONPATH=/app

# Comando padrão
CMD ["python", "./src/det_processor.py"]
