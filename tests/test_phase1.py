import sys
import os

# Permit importing the blockchain package from the root folder
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from blockchain.crypto import sha256, base58_encode, base58_decode
from blockchain.wallet import Wallet


def run_tests():
    print("=== BEGINNING OF PHASE 1 TESTS ===\n")

    # Test T1.1 :  SHA-256 and Base58 validation
    assert sha256("FERIT") == "0ec299f96b70e36bc823d0a546b725fccc97c00e00dba67f7322abc9ab6ce0eb"
    encoded = base58_encode(b"FERIT")
    assert encoded == "8vpytW7", f"Wanted '8vpytW7', obtained '{encoded}'"
    decoded = base58_decode(encoded)
    assert decoded == b"FERIT", f"Expected b'FERIT', obtained {decoded}"
    print("[OK] Test T1.1 : Valid SHA-256 and Base58 ('FERIT' <-> '8vpytW7').")

    # Test T1.2 : Wallet generation and address uniqueness
    alice = Wallet("Alice")
    bob = Wallet("Bob")
    assert alice.address.startswith("1"), "The Base58 address must start with '1'"
    assert alice.address != bob.address, "Two wallets must have distinct addresses"
    print(f"[OK] Test T1.2 : Wallets generated successfully (Alice: {alice.address} | Bob: {bob.address}).")

    # Test T1.3 : Valid signature and reject if usurpation or tampering
    tx_payload = f"{alice.address}->Pool_1:200:Option1"
    sig_alice = alice.sign(tx_payload)

    # 1. Check legitimate verification with Alice's public key
    assert Wallet.verify(alice.public_key, tx_payload, sig_alice) is True
    # 2. Attempt to verify with Bob's public key (should fail)
    assert Wallet.verify(bob.public_key, tx_payload, sig_alice) is False
    # 3. Try to falsify the amount after signing (should fail)
    tampered_payload = f"{alice.address}->Pool_1:2000:Option1"
    assert Wallet.verify(alice.public_key, tampered_payload, sig_alice) is False
    print("[OK] Test T1.3 : ECDSA signature validated (authentification OK, usurpation and tampering blocked).")

    print("\n=== ALL TESTS OF PHASE 1 ARE VALIDATED ===")


if __name__ == "__main__":
    run_tests()