from bs4 import BeautifulSoup
from kafka import KafkaConsumer


class Consumer:
    def __init__(self):
        self.topic = "test_v2"
        self.consumer = KafkaConsumer(
            self.topic,
            bootstrap_servers='localhost:9092',
            auto_offset_reset='latest'
        )
    def get_consumer(self):
        consumer = self.consumer
        return consumer

