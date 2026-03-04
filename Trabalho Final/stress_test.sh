#!/bin/bash

# Teste de carga com hey (50 requisições PUT concorrentes)

echo "\n🚀 Iniciando teste de performance com hey (PUT)"

hey -n 10000 -c 100 -m PUT \
  -H "Content-Type: application/json" \
  -d '{"data":{"key":"teste","value":"benchmark"}}' \
  http://localhost:8090/store

echo "\n✅ Teste com hey finalizado."