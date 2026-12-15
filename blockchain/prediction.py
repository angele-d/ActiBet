import json
import secrets
from blockchain.crypto import sha256, base58_encode
from blockchain.wallet import Wallet
from blockchain.transaction import Transaction
from blockchain.chain import Blockchain


class PredictionEvent:
    '''
    Represents a custom mutual betting event with a dedicated escrow wallet.
    '''

    def __init__(
        self,
        creator_address: str, creator_name: str,
        title: str, options: list[str],
    ):
        if len(options) < 2:
            raise ValueError("A minimum of 2 valid options is required for a betting event.")

        self.salt = secrets.token_hex(16)
        self.creator_address = creator_address
        self.creator_name = creator_name
        self.title = title.strip()
        self.options = [opt.strip() for opt in options]

        # Unique escrow wallet dedicated to this bet
        self.pool_wallet = Wallet(f"Pool_{self.title[:15]}")

        # Cryptographic commitment: SHA256 hash of the JSON representation of the title, options, and salt
        raw_commitment = json.dumps(
            {"title": self.title, "options": self.options, "salt": self.salt},
            sort_keys=True,
        )
        self.commitment_hash = sha256(raw_commitment)

        # Human-readable Base58-encoded identifier (first 8 bytes of the hash)
        self.event_id = base58_encode(bytes.fromhex(self.commitment_hash[:16]))

        self.status = "OPEN"  # OPEN or RESOLVED
        self.winning_option_index: int | None = None
        # Bets list : [{"bettor": address, "bettor_name": str, "option_index": int, "amount": float}]
        self.bets: list[dict] = []

    @property
    def total_pool(self) -> float:
        return round(sum(b["amount"] for b in self.bets), 4)

    def get_options_stats(self) -> list[dict]:
        '''
        Calculates for each option the total amount bet, the percentage, and the dynamic odds.
        :return: List of dictionaries with option statistics
        '''
        total = self.total_pool
        stats = []
        for idx, label in enumerate(self.options):
            opt_amount = round(
                sum(b["amount"] for b in self.bets if b["option_index"] == idx), 4
            )
            pct = round((opt_amount / total) * 100, 1) if total > 0 else 0.0
            odds = round(total / opt_amount, 2) if opt_amount > 0 else None
            stats.append(
                {
                    "index": idx,
                    "label": label,
                    "amount": opt_amount,
                    "percentage": pct,
                    "odds": odds,
                }
            )
        return stats

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "creator_address": self.creator_address,
            "creator_name": self.creator_name,
            "title": self.title,
            "options": self.options,
            "pool_address": self.pool_wallet.address,
            "commitment_hash": self.commitment_hash,
            "status": self.status,
            "winning_option_index": self.winning_option_index,
            "total_pool": self.total_pool,
            "options_stats": self.get_options_stats(),
            "bets": self.bets,
        }


class PredictionMarket:
    '''
    Manager for free betting events and mutual redistribution on the Blockchain.
    '''

    def __init__(self, blockchain: Blockchain):
        self.blockchain = blockchain
        self.events: dict[str, PredictionEvent] = {}

    def create_event(self, creator_wallet: Wallet, title: str, options: list[str]) -> PredictionEvent:
        '''
        Create a new free betting event and record its cryptographic commitment in a block.
        :param creator_wallet: Wallet of the event creator
        :param title: Title of the betting event
        :param options: List of valid betting options (minimum 2)
        :return: The created PredictionEvent object
        '''
        clean_options = [opt.strip() for opt in options if opt.strip()]
        if not title or not title.strip():
            raise ValueError("The title of the betting event cannot be empty.")
        if len(clean_options) < 2:
            raise ValueError("Please provide at least 2 valid options.")

        event = PredictionEvent(
            creator_address=creator_wallet.address,
            creator_name=creator_wallet.owner_name,
            title=title,
            options=clean_options,
        )

        # Record the event creation in the blockchain with a CREATE_BET transaction
        tx = Transaction(
            tx_type="CREATE_BET",
            sender=creator_wallet.address,
            recipient=event.pool_wallet.address,
            amount=0.0,
            metadata={
                "event_id": event.event_id,
                "title": event.title,
                "options": event.options,
                "commitment_hash": event.commitment_hash,
            },
        )
        tx.sign(creator_wallet)
        self.blockchain.add_block_with_transactions([tx])

        self.events[event.event_id] = event
        return event

    def place_bet(
        self, user_wallet: Wallet,
        event_id: str, option_index: int, amount: float,
    ) -> PredictionEvent:
        '''
        Place a bet from a user to the betting escrow and mine the transaction.
        :param user_wallet: Wallet of the bettor
        :param event_id: Identifier of the betting event
        :param option_index: Index of the chosen option
        :param amount: Amount of the bet (must be > 0)
        :return: The updated PredictionEvent object
        '''
        event = self.events.get(event_id)
        if not event:
            raise ValueError(f"Cannot find event : {event_id}")
        if event.status != "OPEN":
            raise ValueError("This betting event has already been resolved.")
        if not (0 <= option_index < len(event.options)):
            raise ValueError("Invalid option for this betting event.")
        if amount <= 0:
            raise ValueError("The bet amount must be greater than zero.")

        # Create a BET transaction from the user to the event's escrow wallet
        tx = Transaction(
            tx_type="BET",
            sender=user_wallet.address,
            recipient=event.pool_wallet.address,
            amount=amount,
            metadata={
                "event_id": event.event_id,
                "option_index": option_index,
                "option_label": event.options[option_index],
            },
        )
        tx.sign(user_wallet)
        self.blockchain.add_block_with_transactions([tx])

        event.bets.append(
            {
                "bettor": user_wallet.address,
                "bettor_name": user_wallet.owner_name,
                "option_index": option_index,
                "option_label": event.options[option_index],
                "amount": round(float(amount), 4),
            }
        )
        return event

    def resolve_event(
        self, caller_wallet: Wallet,
        event_id: str, winning_option_index: int,
    ) -> list[Transaction]:
        '''
        Close the bet (reserved for the creator) and redistribute the pool proportionally
        via PAYOUT transactions signed by the pool's wallet.
        :param caller_wallet: Wallet of the caller (must be the event creator)
        :param event_id: Identifier of the betting event
        :param winning_option_index: Index of the winning option
        :return: List of PAYOUT transactions created for the winners
        '''
        event = self.events.get(event_id)
        if not event:
            raise ValueError(f"Cannot find event : {event_id}")
        if event.status != "OPEN":
            raise ValueError("This betting event has already been resolved.")
        if caller_wallet.address != event.creator_address:
            raise PermissionError("Only the creator of the betting event can resolve it.")
        if not (0 <= winning_option_index < len(event.options)):
            raise ValueError("Invalid winning option index for this betting event.")

        total_pool = self.blockchain.get_balance(event.pool_wallet.address)
        payout_transactions: list[Transaction] = []

        if total_pool > 0 and event.bets:
            winning_bets = [
                b for b in event.bets if b["option_index"] == winning_option_index
            ]
            winning_pool = round(sum(b["amount"] for b in winning_bets), 4)

            if winning_pool > 0:
                # Redistribution proportionally to the winning bets
                distributed = 0.0
                for i, bet in enumerate(winning_bets):
                    if i == len(winning_bets) - 1:
                        # Last winner gets the remaining amount to avoid rounding issues
                        share = round(total_pool - distributed, 4)
                    else:
                        share = round((bet["amount"] / winning_pool) * total_pool, 4)
                        distributed = round(distributed + share, 4)

                    if share > 0:
                        tx = Transaction(
                            tx_type="PAYOUT",
                            sender=event.pool_wallet.address,
                            recipient=bet["bettor"],
                            amount=share,
                            metadata={
                                "event_id": event.event_id,
                                "reason": "WIN_PRO_RATA",
                                "winning_option": event.options[winning_option_index],
                            },
                        )
                        tx.sign(event.pool_wallet)
                        payout_transactions.append(tx)
            else:
                # No winners scenario: refund all bets proportionally
                for bet in event.bets:
                    tx = Transaction(
                        tx_type="PAYOUT",
                        sender=event.pool_wallet.address,
                        recipient=bet["bettor"],
                        amount=bet["amount"],
                        metadata={
                            "event_id": event.event_id,
                            "reason": "REFUND_NO_WINNER",
                        },
                    )
                    tx.sign(event.pool_wallet)
                    payout_transactions.append(tx)

        if payout_transactions:
            self.blockchain.add_block_with_transactions(payout_transactions)

        event.status = "RESOLVED"
        event.winning_option_index = winning_option_index
        return payout_transactions
