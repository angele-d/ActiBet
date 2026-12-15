import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from blockchain.wallet import Wallet
from blockchain.chain import Blockchain
from blockchain.prediction import PredictionMarket


def run_tests():
    print("=== BEGINNING OF PHASE 3 TESTS ===\n")

    bc = Blockchain()
    market = PredictionMarket(bc)

    # Player wallet creation
    baptiste = Wallet("Baptiste")
    alice = Wallet("Alice")
    bob = Wallet("Bob")
    charlie = Wallet("Charlie")

    # Give 500 coins to everyone using Faucet
    for user in [baptiste, alice, bob, charlie]:
        bc.mint_coins(user.address, 500.0)

    # Test T3.1 : Creation of a custom bet by Baptiste
    event = market.create_event(
        creator_wallet=baptiste,
        title="How many minutes late will Baptiste be?",
        options=["Between 0 and 5 minutes", "6 to 10 minutes", "+ 10 minutes"],
    )
    assert event.status == "OPEN"
    assert len(event.options) == 3
    print(f"[OK] Test T3.1 : Baptiste has created a bet (ID Base58: {event.event_id}, Hash: {event.commitment_hash[:12]}...).")

    # Test T3.2 : Players place bets on different options and the total pool is updated correctly
    # Alice bets 200 on Option 0 ("Between 0 and 5 minutes")
    market.place_bet(alice, event.event_id, 0, 200.0)
    # Bob bets 300 on Option 1 ("6 to 10 minutes")
    market.place_bet(bob, event.event_id, 1, 300.0)
    # Charlie bets 100 on Option 0 ("Between 0 and 5 minutes")
    market.place_bet(charlie, event.event_id, 0, 100.0)

    assert event.total_pool == 600.0
    assert bc.get_balance(event.pool_wallet.address) == 600.0
    print(f"[OK] Test T3.2 : Bets placed correctly (Global pool = {event.total_pool} Coins).")

    # Test T3.3 : Unauthorized resolution attempt by Alice (not the creator of the bet)
    try:
        market.resolve_event(alice, event.event_id, 0)
        assert False, "Alice should not be able to resolve the event!"
    except PermissionError as e:
        print(f"[OK] Test T3.3 : Unauthorized resolution attempt blocked ({e}).")

    # Test T3.4 : Resolution of the bet by Baptiste and correct redistribution of winnings
    # Baptiste resolves the event with Option 0 as the winning option
    payouts = market.resolve_event(baptiste, event.event_id, 0)
    # Pool = 600 | Winning stakes = 300 (Alice: 200 [2/3], Charlie: 100 [1/3])
    # Expected payouts -> Alice: 400 (final balance = 300 + 400 = 700), Charlie: 200 (final balance = 400 + 200 = 600), Bob: 0 (final balance = 200)
    assert len(payouts) == 2
    assert bc.get_balance(alice.address) == 700.0
    assert bc.get_balance(charlie.address) == 600.0
    assert bc.get_balance(bob.address) == 200.0
    assert bc.get_balance(event.pool_wallet.address) == 0.0
    print(
        f"[OK] Test T3.4 : Correct redistribution of winnings validated "
        f"(Alice={bc.get_balance(alice.address)}, Charlie={bc.get_balance(charlie.address)}, "
        f"Bob={bc.get_balance(bob.address)}, Pool={bc.get_balance(event.pool_wallet.address)})."
    )

    # Test T3.5 : Resolution of a bet where no player has chosen the winning option, ensuring full refund of all bets
    event2 = market.create_event(alice, "What's the weather tomorrow ?", ["Sunny", "Rainy", "Snowy"])
    market.place_bet(bob, event2.event_id, 0, 50.0)
    market.place_bet(charlie, event2.event_id, 1, 100.0)
    # The winning option is 2 ("Snowy"), which no one chose, so all bets should be refunded proportionally
    market.resolve_event(alice, event2.event_id, 2)
    assert bc.get_balance(bob.address) == 200.0
    assert bc.get_balance(charlie.address) == 600.0
    assert bc.get_balance(event2.pool_wallet.address) == 0.0
    print("[OK] Test T3.5 : Full refund of all bets validated when no player chose the winning option.")

    # Final audit of the blockchain to ensure integrity after all operations
    valid, msg = bc.is_chain_valid()
    assert valid is True, msg
    print(f"[OK] Final audit : {msg} ({len(bc.chain)} mined blocks).")

    print("\n=== ALL TESTS OF PHASE 3 ARE VALIDATED ===")


if __name__ == "__main__":
    run_tests()