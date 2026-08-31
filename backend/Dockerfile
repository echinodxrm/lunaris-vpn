# Используем официальный минималистичный образ
FROM python:3.11-slim

# Устанавливаем переменные окружения для Python
# Запрещаем писать .pyc файлы и буферизировать вывод (чтобы логи шли сразу в консоль)
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Создаем рабочую директорию
WORKDIR /app

# Сначала копируем только requirements, чтобы закэшировать слой с установкой библиотек
COPY requirements.txt .

# Обновляем pip и ставим зависимости без кэша (для уменьшения веса образа)
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Копируем весь остальной код проекта
COPY . .

# Команда запуска бота
CMD ["python", "main.py"]