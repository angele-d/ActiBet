import json
import time
from blockchain.crypto import sha256
from blockchain.transaction import Transaction


class Block:
    '''
    Represents an immutable block in the blockchain.
    '''

    def __init__(
        self,
        index: int,transactions: list[Transaction],
        previous_hash: str,timestamp: float = None,
    ):
        self.index = index
        self.timestamp = timestamp if timestamp is not None else time.time()
        self.transactions = transactions
        self.previous_hash = previous_hash
        self.hash = self.calculate_hash()

    def calculate_hash(self) -> str:
        '''
        Calculate the SHA-256 fingerprint of the block from all its content.
        :return: The SHA-256 hash of the block's content.
        '''
        block_content = {
            "index": self.index,
            "timestamp": self.timestamp,
            "transactions": [tx.to_dict() for tx in self.transactions],
            "previous_hash": self.previous_hash,
        }
        return sha256(json.dumps(block_content, sort_keys=True))

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "transactions": [tx.to_dict() for tx in self.transactions],
            "previous_hash": self.previous_hash,
            "hash": self.hash,
        }