# Intranet — Hospital Nossa Senhora de Aparecida
# Imagem de produção usada pelo EasyPanel (build a partir do repositório Git).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_DATA_DIR=/data

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Compila os arquivos estáticos para o WhiteNoise servir
RUN python manage.py collectstatic --noinput

# /data guarda o banco SQLite e os uploads — monte um VOLUME neste caminho
# no EasyPanel para os dados sobreviverem a redeploys.
RUN mkdir -p /data/media

EXPOSE 8000

# Aplica as migrações pendentes e sobe o Gunicorn
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn intranet_hospitalar.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 120"]
