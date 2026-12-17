"""
Thread-safe persistent store for Dispenser Transactions, Pay-Later Ledger,
and IR Stock Alert State.
"""
import json
import os
import time
from datetime import datetime
from threading import Lock
from typing import Dict, List, Optional


class DispenserStore:
    """Manages pay-later dues, coin dispenses, and IR pad stock state."""

    def __init__(self, store_path: str = None):
        if store_path is None:
            store_path = os.path.join(
                os.path.dirname(__file__), "models", "dispenser_data.json"
            )
        self.store_path = store_path
        self._lock = Lock()
        self._ensure_exists()

    def _default_data(self) -> Dict:
        return {
            "transactions": [],
            "stock": {
                "pads_available": True,
                "alert_sent": False,
                "last_alert_at": None,
                "last_ir_update": None,
                "machine_id": "DISPENSER-01",
            },
            "settings": {
                "pad_price": float(os.environ.get("PAD_PRICE", "10.0")),
                "alert_email": os.environ.get("ALERT_EMAIL", ""),
            },
        }

    def _ensure_exists(self):
        os.makedirs(os.path.dirname(self.store_path), exist_ok=True)
        if not os.path.exists(self.store_path):
            with open(self.store_path, "w") as f:
                json.dump(self._default_data(), f, indent=2)

    def _load(self) -> Dict:
        with self._lock:
            try:
                with open(self.store_path, "r") as f:
                    data = json.load(f)
            except (json.JSONDecodeError, FileNotFoundError):
                data = self._default_data()
            for key, val in self._default_data().items():
                if key not in data:
                    data[key] = val
            return data

    def _save(self, data: Dict):
        with self._lock:
            with open(self.store_path, "w") as f:
                json.dump(data, f, indent=2)

    def record_face_pay_later(self, user_id: str, user_name: str, amount: Optional[float] = None) -> Dict:
        """Record a pad dispensed on credit (Pay Later) for an identified user."""
        data = self._load()
        price = float(amount if amount is not None else os.environ.get("PAD_PRICE", data["settings"].get("pad_price", 10.0)))
        entry = {
            "id": f"TXN-{int(time.time() * 1000)}",
            "user_id": user_id,
            "user_name": user_name,
            "method": "face_pay_later",
            "amount": price,
            "status": "due",
            "created_at": datetime.utcnow().isoformat(),
        }
        data["transactions"].insert(0, entry)
        data["transactions"] = data["transactions"][:200]
        self._save(data)
        return entry

    def record_coin_dispense(self, amount: float, machine_id: str = "DISPENSER-01") -> Dict:
        """Record a pad dispensed via Rs. 5 or Rs. 10 coin (no face required)."""
        data = self._load()
        entry = {
            "id": f"TXN-{int(time.time() * 1000)}",
            "user_id": "COIN_USER",
            "user_name": f"Coin Payment (Rs. {int(amount)})",
            "method": "coin",
            "amount": float(amount),
            "status": "paid",
            "machine_id": machine_id,
            "created_at": datetime.utcnow().isoformat(),
        }
        data["transactions"].insert(0, entry)
        data["transactions"] = data["transactions"][:200]
        self._save(data)
        return entry

    def settle_user_dues(self, user_id: str) -> int:
        """Mark all pending pay-later transactions for user_id as paid."""
        data = self._load()
        settled = 0
        for txn in data["transactions"]:
            if txn.get("user_id") == user_id and txn.get("status") == "due":
                txn["status"] = "paid"
                txn["paid_at"] = datetime.utcnow().isoformat()
                settled += 1
        if settled:
            self._save(data)
        return settled

    def get_pay_later_summary(self) -> List[Dict]:
        """Aggregate unpaid Pay-Later balances per user."""
        data = self._load()
        dues: Dict[str, Dict] = {}
        for txn in data["transactions"]:
            if txn.get("method") == "face_pay_later" and txn.get("status") == "due":
                uid = txn["user_id"]
                if uid not in dues:
                    dues[uid] = {
                        "user_id": uid,
                        "user_name": txn.get("user_name", uid),
                        "total_due": 0.0,
                        "count": 0,
                        "last_at": txn.get("created_at"),
                    }
                dues[uid]["total_due"] += float(txn.get("amount", 0.0))
                dues[uid]["count"] += 1
        return list(dues.values())

    def get_recent_transactions(self, limit: int = 20) -> List[Dict]:
        data = self._load()
        return data["transactions"][:limit]

    def update_stock_state(self, pads_available: bool, alert_sent: Optional[bool] = None, machine_id: str = "DISPENSER-01") -> Dict:
        data = self._load()
        stock = data["stock"]
        stock["pads_available"] = bool(pads_available)
        stock["machine_id"] = machine_id
        stock["last_ir_update"] = datetime.utcnow().isoformat()
        if pads_available:
            stock["alert_sent"] = False
        elif alert_sent is not None:
            stock["alert_sent"] = bool(alert_sent)
            if alert_sent:
                stock["last_alert_at"] = datetime.utcnow().isoformat()
        self._save(data)
        return stock

    def get_stock_state(self) -> Dict:
        return self._load()["stock"]

    def get_alert_email(self) -> str:
        env_email = os.environ.get("ALERT_EMAIL", "").strip()
        if env_email:
            return env_email
        return self._load()["settings"].get("alert_email", "")

    def set_alert_email(self, email: str):
        data = self._load()
        data["settings"]["alert_email"] = email.strip()
        self._save(data)
