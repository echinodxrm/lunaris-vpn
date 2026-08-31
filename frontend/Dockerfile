FROM node:18-alpine

WORKDIR /app

# Копируем только файлы зависимостей
COPY package*.json ./

# Ставим зависимости
RUN npm install

# Копируем всё остальное
COPY . .

# Открываем порт Vite
EXPOSE 5173

# Запуск в режиме разработки с пробросом хоста
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]