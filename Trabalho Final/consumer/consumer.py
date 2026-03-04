import logging
import pika
import json
import os
import psycopg2
import redis
import time
from datetime import datetime

logging.basicConfig(level=logging.INFO)

# PostgreSQL
DB_HOST = os.getenv('DB_HOST', 'postgresql1')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_NAME = os.getenv('DB_NAME', 'kvstore')
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'root')

# Redis (standalone)
REDIS_HOST = os.getenv('REDIS_HOST', 'redis')
redis_client = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)

# RabbitMQ
RMQ_HOST = os.getenv("RMQ_HOST", "rabbitmq1")
RMQ_USER = os.getenv("RMQ_USER", "admin")
RMQ_PASS = os.getenv("RMQ_PASS", "admin")

logging.info("🔍 consumer.py carregado")

def get_connection():
    return psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT
    )

def requeue_message(queue, message_dict):
    try:
        credentials = pika.PlainCredentials(RMQ_USER, RMQ_PASS)
        connection = pika.BlockingConnection(pika.ConnectionParameters(host=RMQ_HOST, credentials=credentials))
        channel = connection.channel()
        channel.queue_declare(queue=queue, durable=True)
        channel.basic_publish(
            exchange='',
            routing_key=queue,
            body=json.dumps(message_dict),
            properties=pika.BasicProperties(delivery_mode=2)
        )
        connection.close()
    except Exception as e:
        logging.error(f"❌ Erro ao reenfileirar mensagem: {e}")

def process_put(ch, method, properties, body):
    try:
        data = json.loads(body)
        key = data["key"]
        value = data["value"]

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO store (key, value, updated_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (key) DO UPDATE SET
                        value = EXCLUDED.value,
                        updated_at = EXCLUDED.updated_at;
                """, (key, value))
                conn.commit()

        redis_client.setex(key, 60, value)
        logging.info(f"✅ PUT processado: {key} -> {value}")
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception as e:
        logging.error(f"❌ Erro ao processar PUT: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

def process_delete(ch, method, properties, body):
    try:
        logging.info(f"📥 Mensagem recebida na fila DELETE: {body}")
        data = json.loads(body)
        key = data["key"]
        tries = data.get("tries", 0)

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM store WHERE key = %s;", (key,))
                exists = cur.fetchone()

        if exists:
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM store WHERE key = %s;", (key,))
                    conn.commit()
            redis_client.delete(key)
            logging.info(f"🗑️ DELETE processado com sucesso: {key}")
        else:
            if tries < 2:
                logging.warning(f"🔁 DELETE sem chave, reprocessando ({tries + 1}/3): {key}")
                data["tries"] = tries + 1
                requeue_message('delete_queue', data)
            else:
                logging.error(f"❌ DELETE descartado após 3 tentativas: {key}")
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception as e:
        logging.error(f"❌ Erro ao processar DELETE: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

def main():
    while True:
        try:
            logging.info("🚀 consumer.py foi iniciado")
            logging.info("🔌 Testando conexão com Redis...")
            redis_client.ping()
            logging.info("✅ Redis conectado com sucesso!")

            logging.info("🔌 Tentando conectar ao RabbitMQ...")
            credentials = pika.PlainCredentials(RMQ_USER, RMQ_PASS)
            connection = pika.BlockingConnection(pika.ConnectionParameters(host=RMQ_HOST, credentials=credentials))
            logging.info("✅ RabbitMQ conectado com sucesso!")

            channel = connection.channel()
            channel.queue_declare(queue='put_queue', durable=True)
            channel.queue_declare(queue='delete_queue', durable=True)

            channel.basic_consume(queue='put_queue', on_message_callback=process_put, auto_ack=False)
            channel.basic_consume(queue='delete_queue', on_message_callback=process_delete, auto_ack=False)

            logging.info("🎧 Aguardando mensagens PUT e DELETE...")
            channel.start_consuming()

        except Exception as e:
            logging.error(f"❌ Erro ao conectar ao RabbitMQ ou Redis: {e}")
            time.sleep(5)

if __name__ == "__main__":
    logging.info("🚨 consumer.py iniciou execução")
    main()
