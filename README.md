# ActiBet

ActiBet is a local web application that allows a community of users (N players) to freely create their own bets on any topic from everyday life or current events, wager virtual currency (MINI-Coins) on them, and automatically split the prize pool using a pari-mutuel betting mechanism recorded on a local blockchain.

## Table of content

- [ActiBet](#actibet)
  - [Table of content](#table-of-content)
  - [Modular Architecture of the ActiBet Application](#modular-architecture-of-the-actibet-application)

## Modular Architecture of the ActiBet Application

```text
actibet/
├── app.py                  # Flask server, HTTP routes, vue controller
├── blockchain/
│   ├── __init__.py
│   ├── crypto.py           # SHA-256 functions, Base58 encoding/decoding, signature verification
│   ├── wallet.py           # Wallet class (public/private keys, Base58 addresses)
│   ├── transaction.py      # Transaction class (MINT, CREATE_BET, BET, PAYOUT)
│   ├── block.py            # Block class and hash calculation
│   ├── chain.py            # Blockchain class (ledger, balances, audit)
│   └── prediction.py       # PredictionEvent class (free creation, pool, proportional calculation)
├── tests/
│   └── test_suite.py       # Unit tests for blockchain and prediction modules
├── templates/
│   ├── base.html           # HTML squeleton, navigation bar, active user selection
│   ├── index.html          # Open bets, active bets, closed bets with payouts, bets creation form
│   ├── wallets.html        # Account management, wallet creation, MINI-Coins minting, Base58 address display and Faucet
│   └── explorer.html       # JSON blockchain explorer, button for integrity verification, and wallet balance display
└── static/
    └── style.css           # CSS styling for the web application

```