#!/bin/bash

TOTAL_REQUESTS=2000
URL="http://localhost:8090/store"
DATA='{"data":{"key":"teste","value":"benchmark"}}'
CONTENT_TYPE="application/json"

echo "🚀 Testando carga com $TOTAL_REQUESTS requisições totais, variando concorrência..."

for CONCURRENCY in 10 50 100 200 400
do
  echo -e "\n⚙️  Concorrência: $CONCURRENCY"
  hey -n $TOTAL_REQUESTS -c $CONCURRENCY -m PUT \
    -H "Content-Type: $CONTENT_TYPE" \
    -d "$DATA" \
    "$URL"
done

echo -e "\n✅ Testes finalizados."
