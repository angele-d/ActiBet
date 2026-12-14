from blockchain.block import Block
from blockchain.transaction import Transaction


class Blockchain:
    '''
    Local distributed ledger managing blocks, balances, and integrity auditing.
    '''

    def __init__(self):
        self.chain: list[Block] = [self._create_genesis_block()]

    def _create_genesis_block(self) -> Block:
        '''
        Create the initial block (Block 0).
        '''
        return Block(index=0, transactions=[], previous_hash="0" * 64, timestamp=0.0)

    def get_latest_block(self) -> Block:
        '''
        Get the most recent block in the blockchain.
        :return: The latest Block object.
        '''
        return self.chain[-1]

    def get_balance(self, address: str) -> float:
        '''
        Dynamically calculates the balance of an address from the Genesis block.
        :param address: The Base58 address of the wallet.
        :return: The current balance of the address.
        '''
        balance = 0.0
        for block in self.chain:
            for tx in block.transactions:
                if tx.recipient == address:
                    balance += tx.amount
                if tx.sender == address:
                    balance -= tx.amount
        return round(balance, 4) # Precision of 4 decimals

    def add_block_with_transactions(self, transactions: list[Transaction]) -> Block:
        '''
        Validate each transaction (signature + solvency), create a new block, and add it to the chain.
        :param transactions: List of Transaction objects to include in the new block.
        :return: The newly created Block object.
        '''
        if not transactions:
            raise ValueError("Cannot mine a block with no transactions.")

        # Follow up on cumulative spends within this block to prevent any intra-block double spending
        pending_spends: dict[str, float] = {}

        for tx in transactions:
            if not tx.is_valid():
                raise ValueError(f"Invalid transaction or corrupted signature : {tx.tx_id}")

            if tx.tx_type != "MINT" and tx.amount > 0:
                current_balance = self.get_balance(tx.sender)
                already_spent = pending_spends.get(tx.sender, 0.0)
                if round(current_balance - already_spent, 4) < tx.amount:
                    raise ValueError(
                        f"Not enough funds for {tx.sender} "
                        f"(Available: {current_balance - already_spent}, Required: {tx.amount})"
                    )
                pending_spends[tx.sender] = round(already_spent + tx.amount, 4)

        latest = self.get_latest_block()
        new_block = Block(
            index=latest.index + 1,
            transactions=transactions,
            previous_hash=latest.hash,
        )
        self.chain.append(new_block)
        return new_block

    def mint_coins(self, recipient_address: str, amount: float) -> Block:
        '''
        Attributes MIN-Coins via the local Faucet.
        '''
        tx = Transaction(
            tx_type="MINT",
            sender="SYSTEM_FAUCET",
            recipient=recipient_address,
            amount=amount,
            metadata={"note": "Faucet allocation"},
        )
        return self.add_block_with_transactions([tx])

    def is_chain_valid(self) -> tuple[bool, str]:
        '''
        Validates the integrity of the entire blockchain.
        :return: (True, message) if valid, (False, reason) in case of corruption.
        '''

        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]

            # 1. Check that the stored hash matches the actual content of the block
            if current_block.hash != current_block.calculate_hash():
                return False, f"Corruption detected in Block #{current_block.index} (altered hash)."

            # 2. Verify the cryptographic chaining with the previous block
            if current_block.previous_hash != previous_block.hash:
                return False, f"Chain break between Block #{previous_block.index} and #{current_block.index}."

            # 3. Verify the authenticity of each transaction in the block
            for tx in current_block.transactions:
                if not tx.is_valid():
                    return False, f"Invalid signature on transaction {tx.tx_id} in Block #{current_block.index}."

        return True, "Blockchain valid and intact."

    def to_list(self) -> list[dict]:
        return [block.to_dict() for block in self.chain]