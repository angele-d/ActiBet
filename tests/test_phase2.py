import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from blockchain.wallet import Wallet
from blockchain.transaction import Transaction
from blockchain.chain import Blockchain


def run_tests():
    print("=== BEGINNING OF PHASE 2 TESTS ===\n")

    bc = Blockchain()
    alice = Wallet("Alice")
    bob = Wallet("Bob")

    # Test T2.1 : Faucet (MINT) Attribution and dynamic balance calculation
    bc.mint_coins(alice.address, 100.0)
    assert bc.get_balance(alice.address) == 100.0
    assert bc.get_balance(bob.address) == 0.0
    print(f"[OK] Test T2.1 : Faucet validated (Alice funds = {bc.get_balance(alice.address)} Coins).")

    # Test T2.2 : Protection against double spending (inter-block and intra-block)
    tx1 = Transaction("BET", alice.address, bob.address, 70.0, metadata={"event": "test"})
    tx1.sign(alice)
    bc.add_block_with_transactions([tx1])
    assert bc.get_balance(alice.address) == 30.0
    assert bc.get_balance(bob.address) == 70.0

    # Try to spend more than the available balance
    tx2 = Transaction("BET", alice.address, bob.address, 70.0, metadata={"event": "test"})
    tx2.sign(alice)
    try:
        bc.add_block_with_transactions([tx2])
        assert False, "The transaction should have been rejected !"
    except ValueError as e:
        print(f"[OK] Test T2.2a : Double spending (inter-block) blocked ({e}).")

    # Attempt to spend 2 times 20 Coins in the same block while the balance is 30
    tx3 = Transaction("BET", alice.address, bob.address, 20.0)
    tx3.sign(alice)
    tx4 = Transaction("BET", alice.address, bob.address, 20.0)
    tx4.sign(alice)
    try:
        bc.add_block_with_transactions([tx3, tx4])
        assert False, "The transaction should have been rejected !"
    except ValueError as e:
        print(f"[OK] Test T2.2b : Double spending (intra-block) blocked ({e}).")

    # Test T2.3 : Integrity audit and tampering detection
    valid, msg = bc.is_chain_valid()
    assert valid is True, f"The chain must have been validated : {msg}"

    # Malicious falsification of the amount in Block 1 (Faucet)
    bc.chain[1].transactions[0].amount = 999999.0
    valid_after_hack, err_msg = bc.is_chain_valid()
    assert valid_after_hack is False, "The corruption should have been detected !"
    print(f"[OK] Test T2.3 : Falsification detected immediately -> '{err_msg}'")

    print("\n=== ALL TESTS OF PHASE 1 ARE VALIDATED ===")


if __name__ == "__main__":
    run_tests()