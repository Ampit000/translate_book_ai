from kafka import KafkaProducer

class Producer:
    def __init__(self):
        self.producer = KafkaProducer(bootstrap_servers=['localhost:9092'], )
        self.topic = "test_v2"

    def kafka_producer(self,message: str) -> None:
        self.producer.send(self.topic, value=message.encode('utf-8'))
        self.producer.flush()

    def kafka_producer_send(message: str):
        p = Producer()
        p.kafka_producer(message)
        print("Сообщение отправлено в consumer")