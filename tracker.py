# ============================================================
#   tracker.py — Persistent Live Suite Analytics & Tracker
#   @kEn_erls
# ============================================================

import json
import os
import threading

TRACKER_FILE = "bot_results/tracker.json"
_lock = threading.Lock()


class Tracker:
    @staticmethod
    def _load():
        if os.path.exists(TRACKER_FILE):
            try:
                with open(TRACKER_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "total_checks": 0,
            "total_hits": 0,
            "checkers": {},
            "seen_users": []
        }

    @staticmethod
    def _save(data):
        os.makedirs(os.path.dirname(TRACKER_FILE), exist_ok=True)
        with open(TRACKER_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def record_user(cls, user_id: int) -> bool:
        """Record user visit. Returns True if this is their very first time."""
        with _lock:
            data = cls._load()
            if user_id not in data["seen_users"]:
                data["seen_users"].append(user_id)
                cls._save(data)
                return True
            return False

    @classmethod
    def record_job(cls, checker_key: str, checked_count: int, hits_count: int):
        """Record check statistics for analytics."""
        with _lock:
            data = cls._load()
            data["total_checks"] += checked_count
            data["total_hits"] += hits_count
            if checker_key not in data["checkers"]:
                data["checkers"][checker_key] = {"checked": 0, "hits": 0}
            data["checkers"][checker_key]["checked"] += checked_count
            data["checkers"][checker_key]["hits"] += hits_count
            cls._save(data)

    @classmethod
    def get_summary(cls) -> str:
        """Format human-readable tracking report."""
        with _lock:
            data = cls._load()
            users = len(data["seen_users"])
            checks = data["total_checks"]
            hits = data["total_hits"]
            rate = round((hits / checks * 100), 1) if checks > 0 else 0.0

            lines = [
                "📊 *kEn_erls Suite Live Tracker*",
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
                f"👥 *Total Unique Users*: `{users}`",
                f"🔍 *Total Accounts Checked*: `{checks}`",
                f"💎 *Total Premium Hits*: `{hits}`",
                f"⚡ *Overall Hit Rate*: `{rate}%`",
                ""
            ]
            if data["checkers"]:
                lines.append("🏆 *Checker Activity Breakdown*:")
                for k, v in sorted(data["checkers"].items()):
                    c = v["checked"]
                    h = v["hits"]
                    lines.append(f"• 🔹 *{k.title()}*: `{c}` checked (`{h}` hits)")
            else:
                lines.append("ℹ️ _No account checks recorded yet._")

            lines.append("\n👑 *Analytics Powered by @kEn_erls*")
            return "\n".join(lines)
