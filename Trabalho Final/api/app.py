import logging
from flask import Flask, request, jsonify
import psycopg2
from psycopg2 import OperationalError
import os
import time
import sys
from redis import Redis
import pika
import json

logging.basicConfig(level=logging.INFO)

app = Flask(__name__)

DB_HOST = os.getenv('DB_HOST', 'postgres1')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_NAME = os.getenv('DB_NAME', 'kvstore')
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'root')
RMQ_HOST = os.getenv("RMQ_HOST", "rabbitmq1")
RMQ_USER = os.getenv("RMQ_USER", "admin")
RMQ_PASS = os.getenv("RMQ_PASS", "admin")
REDIS_HOST = os.getenv('REDIS_HOST', 'redis')
REDIS_URL = f"redis://{REDIS_HOST}:6379"

redis_client = Redis(host=REDIS_HOST, port=6379, decode_responses=True)



def get_connection(retries=30, delay=2):
    for attempt in range(retries):
        try:
            logging.info(f"🌀 Tentando conectar ao banco (tentativa {attempt + 1})...")
            return psycopg2.connect(
                dbname=DB_NAME,
                user=DB_USER,
                password=DB_PASSWORD,
                host=DB_HOST,
                port=DB_PORT,
                sslmode='disable'
            )
        except OperationalError as e:
            logging.warning(f"⚠️ Erro na conexão: {e}")
            time.sleep(delay)
    raise Exception("❌ Falha ao conectar ao banco de dados após várias tentativas.")

def wait_for_db(retries=10, delay=3):
    for i in range(retries):
        try:
            with get_connection() as conn:
                conn.cursor().execute("SELECT 1;")
                logging.info("✅ Banco de dados está acessível.")
                return
        except Exception as e:
            logging.warning(f"⏳ Esperando pelo banco de dados... Tentativa {i+1}/{retries}")
            time.sleep(delay)
    logging.error("❌ Não foi possível conectar ao banco de dados.")
    raise Exception("Banco de dados indisponível.")

def init_db():
    logging.info("🚀 Executando init_db()")
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS store (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                """)
            conn.commit()
            logging.info("✅ Tabela 'store' verificada/criada com sucesso.")
    except Exception as e:
        logging.error(f"❌ Erro ao criar tabela: {e}")

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"}), 200

@app.route('/store', methods=['PUT'])
def put_value():
    data = request.get_json()
    try:
        key = data['data']['key']
        value = data['data']['value']
    except (KeyError, TypeError):
        return jsonify({"error": "Invalid request format"}), 400

    try:
        credentials = pika.PlainCredentials(RMQ_USER, RMQ_PASS)
        parameters = pika.ConnectionParameters(host=RMQ_HOST, credentials=credentials)
        with pika.BlockingConnection(parameters) as connection:
            channel = connection.channel()
            channel.queue_declare(queue='put_queue', durable=True)

            message = json.dumps({"key": key, "value": value})
            channel.basic_publish(
                exchange='',
                routing_key='put_queue',
                body=message,
                properties=pika.BasicProperties(delivery_mode=2)
            )

        logging.info(f"📨 Enviado PUT para fila: {key} -> {value}")
        return '', 200

    except Exception as e:
        logging.error(f"❌ Erro ao enviar PUT para RabbitMQ: {e}")
        return jsonify({"error": "Failed to enqueue message"}), 500

@app.route('/store', methods=['GET'])
def get_value():
    key = request.args.get('key')
    if not key:
        return jsonify({"error": "Missing key parameter"}), 400

    cached_value = redis_client.get(key)
    if cached_value:
        return jsonify({"data": {"value": cached_value}}), 200

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT value FROM store WHERE key = %s;", (key,))
            result = cur.fetchone()
            if result:
                return jsonify({"data": {"value": result[0]}}), 200
            else:
                return jsonify({"error": "Key not found"}), 404

@app.route('/store', methods=['DELETE'])
def delete_value():
    key = request.args.get('key')
    if not key:
        return jsonify({"error": "Missing key parameter"}), 400

    message = json.dumps({"key": key, "tries": 0})
    logging.info(f"🧪 Enfileirando DELETE: {message}")

    try:
        credentials = pika.PlainCredentials(RMQ_USER, RMQ_PASS)
        parameters = pika.ConnectionParameters(host=RMQ_HOST, credentials=credentials)
        with pika.BlockingConnection(parameters) as connection:
            channel = connection.channel()
            channel.queue_declare(queue='delete_queue', durable=True)

            channel.basic_publish(
                exchange='',
                routing_key='delete_queue',
                body=message,
                properties=pika.BasicProperties(delivery_mode=2)
            )

        logging.info(f"🗑️ DELETE enfileirado com sucesso: {key}")
        return '', 200

    except Exception as e:
        logging.error(f"❌ Erro ao enviar DELETE para RabbitMQ: {e}")
        return jsonify({"error": "Failed to enqueue delete"}), 500

@app.route('/queue', methods=['POST'])
def queue_push():
    data = request.get_json()
    msg = data.get('message')
    if not msg:
        return jsonify({"error": "Missing 'message'"}), 400
    redis_client.lpush("message_queue", msg)
    return jsonify({"status": "queued"}), 200

@app.route('/queue', methods=['GET'])
def queue_pop():
    msg = redis_client.rpop("message_queue")
    if msg:
        return jsonify({"message": msg}), 200
    return jsonify({"message": None}), 200

wait_for_db()
init_db()

if __name__ == '__main__':
    logging.info("🟡 Inicializando backend Flask...")
    wait_for_db()
    init_db()
    logging.info("🚀 Iniciando servidor Flask em http://0.0.0.0:5000")
    app.run(host='0.0.0.0', port=5000)
