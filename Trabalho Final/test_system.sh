#!/bin/bash

echo "🔁 Testando sistema de key-value via API..."

BASE_URL="http://localhost:8090/store"
KEY="teste"
VALUE="valor-teste"

echo "➡️  PUT (inserindo valor)..."
curl -s -X PUT "$BASE_URL" \
     -H "Content-Type: application/json" \
     -d "{\"data\": {\"key\": \"$KEY\", \"value\": \"$VALUE\"}}"
echo -e "\n✅ PUT realizado."

sleep 1

echo "➡️  GET (buscando valor)..."
RESPONSE=$(curl -s "$BASE_URL?key=$KEY")
echo "$RESPONSE"

if [[ "$RESPONSE" == *"$VALUE"* ]]; then
  echo "✅ Valor recuperado com sucesso."
else
  echo "❌ Falha ao recuperar valor."
fi

echo "➡️  DELETE (removendo chave)..."
curl -s -X DELETE "$BASE_URL?key=$KEY"
echo -e "\n✅ DELETE realizado."

sleep 1

echo "➡️  GET após DELETE (esperando erro)..."
RESPONSE=$(curl -s "$BASE_URL?key=$KEY")
echo "$RESPONSE"

if [[ "$RESPONSE" == *"not found"* || "$RESPONSE" == *"Key not found"* ]]; then
  echo "✅ Chave foi removida corretamente."
else
  echo "❌ Chave ainda existe — DELETE pode ter falhado."
fi
