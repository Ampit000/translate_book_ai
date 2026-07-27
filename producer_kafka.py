from kafka_directory.producer import Producer

p = Producer()

def kafka_producer_send(message: str):
    p.kafka_producer(message)
    print("Сообщение отправлено в consumer")