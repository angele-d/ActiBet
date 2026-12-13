import hashlib
from blockchain.crypto import (
    base58_encode,
    generate_keypair,
    sign_message,
    verify_signature,
)


class Wallet:
    '''
    Represents the cryptographic wallet of a user or a Pool.
    '''

    def __init__(self, owner_name: str, private_key: str = None, public_key: str = None):
        self.owner_name = owner_name
        if private_key and public_key:
            self.private_key = private_key
            self.public_key = public_key
        else:
            self.private_key, self.public_key = generate_keypair()

        self.address = self._derive_address(self.public_key)

    @staticmethod
    def _derive_address(public_key_hex: str) -> str:
        '''
        Generates a human-readable Base58-encoded address from the public key
        (network prefix 0x00 + truncated hash + SHA-256 checksum).
        :param public_key_hex: The public key in hex format (uncompressed).
        :return: The Base58-encoded address.
        '''
        pub_bytes = bytes.fromhex(public_key_hex)
        sha_hash = hashlib.sha256(pub_bytes).digest()
        # Préfixe 0x00 (donnera un '1' en tête en Base58, style Bitcoin)
        payload = b"\x00" + sha_hash[:20]
        checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
        return base58_encode(payload + checksum)

    def sign(self, data: str) -> str:
        '''
        Sign a string of data with the wallet's private key.
        :param data: The data to sign.
        :return: The signature in the format 'r:s' where r and s are hex strings.
        '''
        return sign_message(self.private_key, data)

    @staticmethod
    def verify(public_key: str, data: str, signature: str) -> bool:
        '''
        Check the authenticity of a signature using the public key.
        :param public_key: The public key in hex format (uncompressed).
        :param data: The original data that was signed.
        :param signature: The signature in the format 'r:s' where r and s are hex strings.
        :return: True if the signature is valid, False otherwise.
        '''
        return verify_signature(public_key, data, signature)

    def to_dict(self) -> dict:
        return {
            "owner_name": self.owner_name,
            "address": self.address,
            "public_key": self.public_key,
        }
