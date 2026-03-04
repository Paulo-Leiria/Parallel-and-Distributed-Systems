Instalação:

git clone <repositorio> ou extraia o ZIP


Requesitos:

Docker
Docker Compose
Ferramenta hey (opcional)


How to use:

#build dos containers e criação do cluster
chmod +x start.sh (opcional no linux/macOS)
./start.sh

# PUT
token='{"data":{"key":"demo","value":"teste"}}'
curl -X PUT -H "Content-Type: application/json" -d "$token" http://localhost:8090/store

# GET
curl "http://localhost:8090/store?key=demo"

# DELETE
curl -X DELETE "http://localhost:8090/store?key=demo"

#Testes
./test_system.sh         # Teste funcional
./stress_test.sh         # Teste de stress com hey
./test_concurrency.sh    # Teste de concorrência variada

#Encerrar os containers
docker compose down


Documentação do Projeto:

Tecnologias Utilizadas

Python + Flask: Implementação da API REST (emitem comandos PUT/DELETE no RabbitMQ)

RabbitMQ: Comunicação assíncrona com filas put_queue e delete_queue

Redis: Cache de valores lidos da base

PostgreSQL com replicação: Armazenamento persistente com failover

HAProxy: Balanceamento entre os bancos de dados

NGINX: Balanceamento de carga HTTP para APIs

Docker Compose: Orquestração dos serviços

hey: Ferramenta de benchmark utilizada para testar o sistema


Estrutura:

├── api/                  # API Flask
├── consumer/             # Worker de mensagens (Consumers escutam as filas e processam os comandos no PostgreSQL)
├── haproxy/              # Configurações de proxy TCP (atua como um load balancer entre instâncias PostgreSQL)
├── nginx/, nginx2/       # Configuração de proxies HTTP (Requisições chegam via NGINX e são roteadas para APIs Flask)
├── create-cluster.sh     # Inicializa o cluster RabbitMQ
├── docker-compose.yml    # Infraestrutura dos serviços
├── test_*.sh             # Scripts de teste (manual, carga, concorrência)


Manual da API:

Health Check:
GET /health
Retorna: {"status": "ok"}

Obter Valor (GET):
GET /store?key=chave

Primeiro tenta buscar do Redis; se não existir, busca do PostgreSQL

Sucesso: {"data": {"value": "valor"}}
Erro: {"error": "Key not found"}

Inserir/Atualizar Valor (PUT):
PUT /store
Corpo JSON:
{
  "data": {
    "key": "minha-chave",
    "value": "meu-valor"
  }
}

Remover Valor (DELETE):
DELETE /store?key=chave
A mensagem é enfileirada em delete_queue e processada assincronamente



Relatório de Testes:

Utilizando o script test_concurrency.sh, foram realizadas 2000 requisições para cada nível de concorrência (10, 50, 100, 200 e 400). O objetivo foi analisar o impacto da concorrência no tempo médio de resposta da API.

(fig 1)

Observa-se que conforme a concorrência aumenta, o tempo médio de resposta também cresce de forma significativa:

Em concorrência 10, o sistema responde rapidamente (média ~26ms)

Em concorrência 100, o tempo médio já ultrapassa 240ms

Em concorrência 400, o tempo sobe para mais de 860ms

Essa tendência mostra que o sistema escala até certo ponto, mas começa a degradar com alto volume simultâneo de requisições, o que é esperado considerando o uso de filas e leitura em banco replicado.

O sistema distribui bem a carga até cerca de 100 conexões simultâneas. A partir disso, o tempo de espera nas filas e o acesso ao banco (apesar do uso de cache e replicação) torna-se o gargalo. Para produção, estratégias adicionais como auto scaling, particionamento de filas ou uso de workers mais eficientes podem ser considerados.



