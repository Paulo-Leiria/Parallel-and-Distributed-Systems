#!/bin/bash

echo "🔨 Construindo containers com Docker Compose..."
docker compose build

if [ $? -ne 0 ]; then
  echo "❌ Erro ao construir os containers."
  exit 1
fi

echo "🐰 Configurando cluster RabbitMQ..."
./create_cluster.sh

echo "✅ Build completo e cluster RabbitMQ configurado."
