import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
from blockchain.wallet import Wallet
from blockchain.chain import Blockchain
from blockchain.prediction import PredictionMarket
from blockchain.storage import save_state, load_state, DEFAULT_STORAGE_FILE

app = Flask(__name__)
app.secret_key = "actibet-erasmus-ferit-secret-key"

# Global state of the application initialized once at startup
blockchain = Blockchain()
market = PredictionMarket(blockchain)
users: dict[str, Wallet] = {}  # {address: Wallet}

def seed_initial_data() -> tuple[Blockchain, PredictionMarket, dict[str, Wallet]]:
    '''
    Initialize some users and a sample bet ready for demonstration.
    '''
    bc = Blockchain()
    mkt = PredictionMarket(bc)
    usr: dict[str, Wallet] = {}

    demo_names = ["Alice", "Bob", "Charlie", "Baptiste"]
    created_wallets = []
    for name in demo_names:
        w = Wallet(name)
        usr[w.address] = w
        bc.mint_coins(w.address, 500.0)
        created_wallets.append(w)

    baptiste = created_wallets[3]
    mkt.create_event(
        creator_wallet=baptiste,
        title="How many minutes late will Baptiste be?",
        options=["Between 0 and 5 minutes", "6 to 10 minutes", "+10 minutes"],
    )
    save_state(bc, mkt, usr)
    return bc, mkt, usr

# Automatic loading of the state from the JSON file or seeding initial data if the file does not exist
loaded = load_state()
if loaded is not None:
    blockchain, market, users = loaded
else:
    blockchain, market, users = seed_initial_data()

@app.template_filter("datetimeformat")
def datetimeformat(value):
    if value == 0 or value == 0.0:
        return "Genesis (0)"
    return datetime.fromtimestamp(value).strftime("%d/%m/%Y %H:%M:%S")


def get_active_user() -> Wallet | None:
    '''
    Gets the wallet of the currently selected user in the session.
    :return: Wallet object of the active user or None if no user is active.
    '''
    addr = session.get("active_address")
    if addr and addr in users:
        return users[addr]
    if users:
        first_addr = next(iter(users))
        session["active_address"] = first_addr
        return users[first_addr]
    return None


@app.context_processor
def inject_global_context():
    '''
    Provides the list of users, their balances, and the active user to all templates.
    :return: Dictionary with all users, active user, and active user's balance.
    '''
    active_user = get_active_user()
    user_list = [
        {
            "name": w.owner_name,
            "address": w.address,
            "balance": blockchain.get_balance(w.address),
        }
        for w in users.values()
    ]
    return {
        "all_users": user_list,
        "active_user": active_user,
        "active_balance": blockchain.get_balance(active_user.address) if active_user else 0.0,
    }


@app.route("/switch_user", methods=["POST"])
def switch_user():
    '''
    Switches the active user in the session.
    :return: Redirect to the previous page or the index page.
    '''
    address = request.form.get("address")
    if address in users:
        session["active_address"] = address
        flash(f"Connected as {users[address].owner_name}.", "info")
    return redirect(request.referrer or url_for("index"))


@app.route("/", methods=["GET"])
def index():
    events_list = list(reversed(list(market.events.values())))
    return render_template("index.html", events=events_list)


@app.route("/events/create", methods=["POST"])
def create_event():
    active_user = get_active_user()
    if not active_user:
        flash("No active user.", "danger")
        return redirect(url_for("index"))

    title = request.form.get("title", "")
    options = request.form.getlist("options[]")

    try:
        event = market.create_event(active_user, title, options)
        flash(
            f"Bet '{event.title}' published successfully (Base58 ID : {event.event_id}).",
            "success",
        )
    except Exception as e:
        flash(str(e), "danger")

    return redirect(url_for("index"))


@app.route("/events/<event_id>/bet", methods=["POST"])
def place_bet(event_id):
    active_user = get_active_user()
    if not active_user:
        flash("No active user.", "danger")
        return redirect(url_for("index"))

    try:
        option_index = int(request.form.get("option_index", -1))
        amount = float(request.form.get("amount", 0))
        market.place_bet(active_user, event_id, option_index, amount)
        save_state(blockchain, market, users)
        flash(f"Bet of {amount} MIN-Coins recorded and mined in a block!", "success")
    except Exception as e:
        flash(str(e), "danger")

    return redirect(url_for("index"))


@app.route("/events/<event_id>/resolve", methods=["POST"])
def resolve_event(event_id):
    active_user = get_active_user()
    if not active_user:
        flash("No active user.", "danger")
        return redirect(url_for("index"))

    try:
        winning_option_index = int(request.form.get("winning_option_index", -1))
        payouts = market.resolve_event(active_user, event_id, winning_option_index)
        save_state(blockchain, market, users)
        flash(
            f"Bet closed! {len(payouts)} winning transaction(s) redistributed automatically.",
            "success",
        )
    except Exception as e:
        flash(str(e), "danger")

    return redirect(url_for("index"))


@app.route("/wallets", methods=["GET"])
def wallets_page():
    wallets_data = [
        {
            "name": w.owner_name,
            "address": w.address,
            "public_key": w.public_key,
            "private_key": w.private_key,
            "balance": blockchain.get_balance(w.address),
        }
        for w in users.values()
    ]
    return render_template("wallets.html", wallets=wallets_data)


@app.route("/wallets/create", methods=["POST"])
def create_wallet():
    name = request.form.get("owner_name", "").strip()
    if not name:
        flash("Please enter a username.", "danger")
        return redirect(url_for("wallets_page"))

    w = Wallet(name)
    users[w.address] = w
    session["active_address"] = w.address
    save_state(blockchain, market, users)
    flash(f"Wallet created for {name} (Base58 Address : {w.address}).", "success")
    return redirect(url_for("wallets_page"))


@app.route("/wallets/faucet", methods=["POST"])
def faucet():
    address = request.form.get("address")
    amount = float(request.form.get("amount", 500.0))
    if address not in users:
        flash("Wallet not found.", "danger")
        return redirect(url_for("wallets_page"))

    try:
        blockchain.mint_coins(address, amount)
        save_state(blockchain, market, users)
        flash(
            f"Faucet : +{amount} MIN-Coins given to {users[address].owner_name} (Mined block).",
            "success",
        )
    except Exception as e:
        flash(str(e), "danger")

    return redirect(url_for("wallets_page"))


@app.route("/explorer", methods=["GET"])
def explorer():
    audit_result = None
    if request.args.get("audit") == "1":
        is_valid, message = blockchain.is_chain_valid()
        audit_result = {"is_valid": is_valid, "message": message}

    blocks = list(reversed(blockchain.chain))
    return render_template(
        "explorer.html",
        blocks=blocks,
        total_blocks=len(blockchain.chain),
        audit_result=audit_result,
    )

@app.route("/reset", methods=["POST"])
def reset_demo():
    '''
    Reinitializes the blockchain, market, and users to the initial demo state.
    '''
    global blockchain, market, users
    if os.path.exists(DEFAULT_STORAGE_FILE):
        os.remove(DEFAULT_STORAGE_FILE)
    blockchain, market, users = seed_initial_data()
    session.clear()
    flash("Demo reset successfully.", "warning")
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True, port=5000)