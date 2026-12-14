import json
import time
from blockchain.crypto import sha256
from blockchain.wallet import Wallet

class Transaction:
    '''
    Represents a signed operation recorded in the blockchain.
    '''

    VALID_TYPES = {"MINT", "CREATE_BET", "BET", "PAYOUT"}

    def __init__(self,
        tx_type: str,
        sender: str,recipient: str,amount: float,
        sender_public_key: str = "",metadata: dict = None,
        timestamp: float = None,signature: str = "",
    ):
        if tx_type not in self.VALID_TYPES:
            raise ValueError(f"Invalid transaction type : {tx_type}")
        if amount < 0:
            raise ValueError("The amount of a transaction cannot be negative.")

        self.tx_type = tx_type
        self.sender = sender
        self.recipient = recipient
        self.amount = round(float(amount), 4)
        self.sender_public_key = sender_public_key
        self.metadata = metadata or {}
        self.timestamp = timestamp if timestamp is not None else time.time()
        self.signature = signature
        self.tx_id = self.calculate_hash()

    def get_signing_payload(self) -> str:
        '''
        Builds the canonical string to be signed (excluding the signature).
        :return: A JSON string representation of the transaction payload.   
        '''
        payload = {
            "tx_type": self.tx_type,
            "sender": self.sender,
            "recipient": self.recipient,
            "amount": self.amount,
            "metadata": self.metadata,
            "timestamp": self.timestamp,
        }
        return json.dumps(payload, sort_keys=True)

    def calculate_hash(self) -> str:
        '''
        Calculates the unique SHA-256 identifier of the transaction.
        :return: The SHA-256 hash of the transaction payload.
        '''
        return sha256(self.get_signing_payload())

    def sign(self, wallet: Wallet) -> None:
        '''
        Signs the transaction with the private key of the sender's wallet.
        :param wallet: The sender's wallet.
        '''
        if self.tx_type == "MINT":
            return
        if wallet.address != self.sender:
            raise PermissionError("The wallet address does not match the sender of the transaction.")
        self.sender_public_key = wallet.public_key
        self.signature = wallet.sign(self.get_signing_payload())

    def is_valid(self) -> bool:
        '''
        Checks the integrity and cryptographic signature of the transaction.
        :return: True if the transaction is valid, False otherwise.
        '''
        if self.amount < 0:
            return False

        # MINT transactions (system Faucet) do not have a user sender
        if self.tx_type == "MINT":
            return self.sender == "SYSTEM_FAUCET" and self.amount > 0

        if not self.signature or not self.sender_public_key:
            return False

        # Verify that the public key corresponds to the Base58 address of the sender
        if Wallet._derive_address(self.sender_public_key) != self.sender:
            return False

        return Wallet.verify(self.sender_public_key, self.get_signing_payload(), self.signature)

    def to_dict(self) -> dict:
        return {
            "tx_id": self.tx_id,
            "tx_type": self.tx_type,
            "sender": self.sender,
            "recipient": self.recipient,
            "amount": self.amount,
            "sender_public_key": self.sender_public_key,
            "metadata": self.metadata,
            "timestamp": self.timestamp,
            "signature": self.signature,
        }