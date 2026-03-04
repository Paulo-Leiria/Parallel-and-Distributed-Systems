#!/bin/bash

echo "⏳ Aguardando os containers ficarem prontos..."
sleep 10  # tempo para os serviços subirem — ajuste conforme necessário

NODES=("rabbitmq2" "rabbitmq3")

for NODE in "${NODES[@]}"; do
  echo "🔧 Unindo $NODE com rabbit@rabbitmq1..."

  docker exec -it $NODE rabbitmqctl stop_app
  docker exec -it $NODE rabbitmqctl reset
  docker exec -it $NODE rabbitmqctl join_cluster rabbit@rabbitmq1
  docker exec -it $NODE rabbitmqctl start_app

  echo "✅ $NODE unido ao cluster com sucesso."
done

