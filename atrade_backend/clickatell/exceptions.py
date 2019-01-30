
class MessageSendException(Exception):
    def __init__(self, recipient, code, error, description):
        super().__init__(recipient, code, error, description)

        self.recipient = recipient
        self.code = code
        self.error = error
        self.description = description

    def __str__(self):
        return f"Error sending message to {self.recipient}: ({self.code}) {self.error} - {self.description}."
