from kafka import KafkaProducer

producer = KafkaProducer(bootstrap_servers=['localhost:9092'],)
topic = "test_v2"

def kafka_producer(message):
    producer.send(topic, value=message.encode('utf-8'))
    producer.flush()
    print("Сообщение отправлено в consumer")