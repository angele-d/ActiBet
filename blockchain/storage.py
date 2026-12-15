import json
import os
from blockchain.wallet import Wallet
from blockchain.transaction import Transaction
from blockchain.block import Block
from blockchain.chain import Blockchain
from blockchain.prediction import PredictionEvent, PredictionMarket

DEFAULT_STORAGE_FILE = "blockchain_data.json"

def save_state(
    blockchain: Blockchain, market: PredictionMarket,
    users: dict[str, Wallet], filepath: str = DEFAULT_STORAGE_FILE,
) -> None:
    '''
    Save the global state (blocks, wallets, bets, and pools) to a JSON file.
    :param blockchain: The Blockchain instance to save.
    :param market: The PredictionMarket instance to save.
    :param users: A dictionary of user wallets to save.
    :param filepath: The path to the JSON file where the state will be saved.
    '''
    data = {
        "blockchain": blockchain.to_list(),
        "users": [
            {
                "owner_name": w.owner_name,
                "private_key": w.private_key,
                "public_key": w.public_key,
            }
            for w in users.values()
        ],
        "events": [
            {
                "event_id": ev.event_id,
                "salt": ev.salt,
                "creator_address": ev.creator_address,
                "creator_name": ev.creator_name,
                "title": ev.title,
                "options": ev.options,
                "commitment_hash": ev.commitment_hash,
                "status": ev.status,
                "winning_option_index": ev.winning_option_index,
                "bets": ev.bets,
                "pool_wallet": {
                    "owner_name": ev.pool_wallet.owner_name,
                    "private_key": ev.pool_wallet.private_key,
                    "public_key": ev.pool_wallet.public_key,
                },
            }
            for ev in market.events.values()
        ],
    }

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_state(filepath: str = DEFAULT_STORAGE_FILE,
) -> tuple[Blockchain, PredictionMarket, dict[str, Wallet]] | None:
    '''
    Load the global state (blocks, wallets, bets, and pools) from a JSON file.
    :param filepath: The path to the JSON file from which the state will be loaded.
    :return: A tuple containing the Blockchain instance, PredictionMarket instance, and a dictionary of user wallets, or None if the file does not exist.
    '''
    if not os.path.exists(filepath):
        return None

    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 1. Rebuild the Blockchain
    bc = Blockchain()
    bc.chain = []
    for b_data in data.get("blockchain", []):
        txs = []
        for t_data in b_data.get("transactions", []):
            tx = Transaction(
                tx_type=t_data["tx_type"],
                sender=t_data["sender"],
                recipient=t_data["recipient"],
                amount=t_data["amount"],
                sender_public_key=t_data.get("sender_public_key", ""),
                metadata=t_data.get("metadata", {}),
                timestamp=t_data["timestamp"],
                signature=t_data.get("signature", ""),
            )
            tx.tx_id = t_data["tx_id"]
            txs.append(tx)

        block = Block(
            index=b_data["index"],
            transactions=txs,
            previous_hash=b_data["previous_hash"],
            timestamp=b_data["timestamp"],
        )
        # Keep the hash recorded so that the integrity audit detects any manual modification of the JSON
        block.hash = b_data["hash"]
        bc.chain.append(block)

    # 2. Rebuild user wallets from the saved data
    users: dict[str, Wallet] = {}
    for u_data in data.get("users", []):
        w = Wallet(
            owner_name=u_data["owner_name"],
            private_key=u_data["private_key"],
            public_key=u_data["public_key"],
        )
        users[w.address] = w

    # 3. Rebuild the PredictionMarket and its events from the saved data
    market = PredictionMarket(bc)
    for ev_data in data.get("events", []):
        ev = PredictionEvent(
            creator_address=ev_data["creator_address"],
            creator_name=ev_data["creator_name"],
            title=ev_data["title"],
            options=ev_data["options"],
        )
        ev.event_id = ev_data["event_id"]
        ev.salt = ev_data["salt"]
        ev.commitment_hash = ev_data["commitment_hash"]
        ev.status = ev_data["status"]
        ev.winning_option_index = ev_data["winning_option_index"]
        ev.bets = ev_data.get("bets", [])

        pw_data = ev_data["pool_wallet"]
        ev.pool_wallet = Wallet(
            owner_name=pw_data["owner_name"],
            private_key=pw_data["private_key"],
            public_key=pw_data["public_key"],
        )
        market.events[ev.event_id] = ev

    return bc, market, users