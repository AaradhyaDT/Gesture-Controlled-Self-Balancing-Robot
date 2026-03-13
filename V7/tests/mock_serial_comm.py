class MockSerialComm:
    def __init__(self, logger=None, use_bluetooth=False):
        self.sent_bytes = []
        self.logger = logger
        self.use_bluetooth = use_bluetooth
        self.connected = False
    def connect(self, config=None):
        self.connected = True
        if self.logger:
            self.logger.info("MockSerialComm connected")
    def send_byte(self, value: int):
        self.sent_bytes.append(value)
        if self.logger:
            self.logger.info(f"Mock sent byte: {value}")
    def close(self):
        self.connected = False
        if self.logger:
            self.logger.info("MockSerialComm closed")
