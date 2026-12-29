"""Notification dispatching module.

Hỗ trợ gửi thông báo tự động (Telegram Bot, Webhook)
kèm hình ảnh snapshot vi phạm an toàn lao động tới quản lý.
"""

import os
import json
import logging
import asyncio
import ipaddress
import socket
from datetime import datetime
from typing import Dict, Any, Optional, Tuple
from urllib.parse import urlparse
import requests

from src.utils.text_utils import get_violation_vietnamese_label

logger = logging.getLogger("Notifier")

# Cấu hình cài đặt thông báo (mặc định đọc từ configs/settings.json)
CONFIG_FILE = os.path.abspath("configs/settings.json")
ENV_FILE = os.path.abspath(".env")


def _load_dotenv_fallback(env_path: str = ENV_FILE) -> None:
    """Nạp nhẹ các biến từ tệp `.env` cục bộ vào `os.environ` nếu chưa được thiết lập.

    Args:
        env_path: Đường dẫn tới tệp `.env`.
    """
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                clean_key = key.strip()
                clean_val = value.strip().strip('"').strip("'")
                if clean_key and clean_val and clean_key not in os.environ:
                    os.environ[clean_key] = clean_val
    except Exception as exc:
        logger.debug(f"Không thể đọc tệp .env cục bộ: {exc}")


def is_safe_webhook_url(url: str) -> bool:
    """Kiểm tra URL Webhook an toàn, ngăn chặn tấn công SSRF vào mạng nội bộ/loopback.

    Args:
        url: Đường dẫn URL cần kiểm tra.

    Returns:
        bool: True nếu URL hợp lệ và không trỏ vào dải IP nội bộ/loopback.
    """
    if not url or not isinstance(url, str):
        return False
    try:
        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        hostname = parsed.hostname.lower()
        if hostname in ("localhost", "127.0.0.1", "0.0.0.0", "::1", "169.254.169.254"):
            return False
        # Kiểm tra nếu hostname là địa chỉ IP trực tiếp
        try:
            ip_obj = ipaddress.ip_address(hostname)
            if (
                ip_obj.is_loopback
                or ip_obj.is_private
                or ip_obj.is_link_local
                or ip_obj.is_reserved
            ):
                return False
        except ValueError:
            # Hostname là tên miền: thử phân giải DNS nếu có mạng
            try:
                addr_info = socket.getaddrinfo(hostname, None)
                for item in addr_info:
                    ip_str = item[4][0]
                    ip_obj = ipaddress.ip_address(ip_str)
                    if (
                        ip_obj.is_loopback
                        or ip_obj.is_private
                        or ip_obj.is_link_local
                        or ip_obj.is_reserved
                    ):
                        return False
            except socket.gaierror:
                pass
        return True
    except Exception:
        return False


def mask_secret(value: str) -> str:
    """Che dấu khóa bí mật (Bot Token / API Key) khi trả về qua API GET.

    Args:
        value: Chuỗi bí mật gốc.

    Returns:
        str: Chuỗi đã được che dấu (vd: '********abcd').
    """
    if not value or not isinstance(value, str):
        return ""
    val = value.strip()
    if not val:
        return ""
    if len(val) <= 6:
        return "********"
    return f"********{val[-4:]}"


def is_masked_secret(value: Optional[str]) -> bool:
    """Kiểm tra xem chuỗi truyền lên có phải là chuỗi đang bị che dấu hay không."""
    return bool(value and isinstance(value, str) and value.startswith("****"))


def load_notification_config(mask_secrets: bool = False) -> Dict[str, Any]:
    """Đọc cấu hình thông báo và quy định giám sát an toàn từ file JSON settings.

    Args:
        mask_secrets: Nếu True, che dấu telegram_bot_token và gemini_api_key.

    Returns:
        Dict[str, Any]: Từ điển cấu hình cài đặt thông báo.
    """
    default_config: Dict[str, Any] = {
        "telegram_enabled": False,
        "telegram_bot_token": "",
        "telegram_chat_id": "",
        "webhook_enabled": False,
        "webhook_url": "",
        "gemini_api_key": "",
        "vlm_provider": "offline_expert",
        "snapshot_cooldown": 15,
        "notify_violations": [
            "no-helmet",
            "no-vest",
            "no-gloves",
            "no-boots",
            "no-goggles",
            "fall_detected",
            "zone_intrusion",
            "on_scaffold_no_harness",
            "on_scaffold_unhooked",
            "tool_drop_hazard",
            "fire_smoke_detected",
            "zone_overcrowding",
            "phone_usage_hazard",
        ],
        "active_rules": {
            "helmet": True,
            "vest": True,
            "boots": False,
            "gloves": False,
            "goggles": False,
        },
        "advanced_features": {
            "danger_zones_enabled": True,
            "fall_detection_enabled": True,
            "scaffold_harness_enabled": True,
            "risk_prediction_enabled": True,
            "physics_simulation_enabled": True,
            "clean_view_enabled": False,
            "draw_relation_arrows": True,
            "fire_smoke_enabled": True,
            "zone_occupancy_enabled": True,
            "distraction_detection_enabled": True,
        },
    }
    if not os.path.exists(CONFIG_FILE):
        return default_config
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            raw_notif = data.get("notifications", {})
            loaded = {**default_config, **raw_notif}
            # Deep merge cho active_rules và advanced_features để không bị mất khóa mặc định
            if not isinstance(loaded.get("active_rules"), dict):
                loaded["active_rules"] = dict(default_config["active_rules"])
            else:
                loaded["active_rules"] = {
                    **default_config["active_rules"],
                    **loaded["active_rules"],
                }
            if not isinstance(loaded.get("advanced_features"), dict):
                loaded["advanced_features"] = dict(default_config["advanced_features"])
            else:
                loaded["advanced_features"] = {
                    **default_config["advanced_features"],
                    **loaded["advanced_features"],
                }
            # Hỗ trợ nạp từ biến môi trường / tệp .env nếu cấu hình trống (bảo mật không lộ token trên git)
            _load_dotenv_fallback()
            if not loaded.get("telegram_bot_token"):
                loaded["telegram_bot_token"] = os.getenv("TELEGRAM_BOT_TOKEN", "")
            if not loaded.get("telegram_chat_id"):
                loaded["telegram_chat_id"] = os.getenv("TELEGRAM_CHAT_ID", "")
            if not loaded.get("gemini_api_key"):
                loaded["gemini_api_key"] = os.getenv("GEMINI_API_KEY", "")

            if mask_secrets:
                loaded["telegram_bot_token"] = mask_secret(loaded.get("telegram_bot_token", ""))
                loaded["gemini_api_key"] = mask_secret(loaded.get("gemini_api_key", ""))
            return loaded
    except Exception as e:
        logger.error(f"Lỗi khi đọc file cấu hình notification: {e}")
        return default_config


def save_notification_config(config_data: Dict[str, Any]) -> bool:
    """Lưu cấu hình thông báo vào file JSON settings (bảo toàn khóa bí mật nếu bị mask và deep-merge nested dicts).

    Args:
        config_data: Từ điển dữ liệu cấu hình cần lưu.

    Returns:
        bool: True nếu lưu thành công, ngược lại False.
    """
    try:
        os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
        existing: Dict[str, Any] = {}
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)

        current_notif = load_notification_config(mask_secrets=False)
        merged = {**current_notif, **config_data}

        # Bảo toàn secret gốc nếu client gửi lại chuỗi đã bị che dấu ('********...')
        if is_masked_secret(config_data.get("telegram_bot_token")):
            merged["telegram_bot_token"] = current_notif.get("telegram_bot_token", "")
        if is_masked_secret(config_data.get("gemini_api_key")):
            merged["gemini_api_key"] = current_notif.get("gemini_api_key", "")

        # Deep merge cho active_rules và advanced_features
        if isinstance(config_data.get("active_rules"), dict):
            merged["active_rules"] = {
                **current_notif.get("active_rules", {}),
                **config_data["active_rules"],
            }
        if isinstance(config_data.get("advanced_features"), dict):
            merged["advanced_features"] = {
                **current_notif.get("advanced_features", {}),
                **config_data["advanced_features"],
            }

        # Không ghi ngược khóa bí mật từ biến môi trường (.env) vào configs/settings.json để tránh lộ trên Git
        raw_existing_notif = (
            existing.get("notifications", {}) if isinstance(existing, dict) else {}
        )
        for secret_field, env_key in (
            ("telegram_bot_token", "TELEGRAM_BOT_TOKEN"),
            ("telegram_chat_id", "TELEGRAM_CHAT_ID"),
            ("gemini_api_key", "GEMINI_API_KEY"),
        ):
            env_val = os.getenv(env_key, "")
            if (
                env_val
                and merged.get(secret_field) == env_val
                and not raw_existing_notif.get(secret_field)
            ):
                merged[secret_field] = ""

        existing["notifications"] = merged
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
        logger.info("Đã cập nhật cấu hình thông báo mới thành công.")
        return True
    except Exception as e:
        logger.error(f"Lỗi khi lưu cấu hình notification: {e}")
        return False


def _send_telegram_sync(
    token: str, chat_id: str, message: str, image_path: Optional[str] = None
) -> Tuple[bool, str]:
    """Gửi tin nhắn Telegram đồng bộ.

    Args:
        token: Bot token Telegram.
        chat_id: ID nhóm/kênh/người dùng nhận tin nhắn.
        message: Nội dung tin nhắn định dạng HTML.
        image_path: Đường dẫn ảnh đính kèm (nếu có).

    Returns:
        Tuple[bool, str]: (Thành công hay không, Thông báo kết quả / lỗi chi tiết).
    """
    if not token or not chat_id:
        return False, "Thiếu Bot Token hoặc Chat ID."

    token = token.strip()
    chat_id = chat_id.strip()

    try:
        if image_path and os.path.exists(image_path) and os.path.getsize(image_path) > 0:
            if len(message) <= 1024:
                url = f"https://api.telegram.org/bot{token}/sendPhoto"
                with open(image_path, "rb") as photo:
                    payload = {
                        "chat_id": chat_id,
                        "caption": message,
                        "parse_mode": "HTML",
                    }
                    files = {"photo": photo}
                    resp = requests.post(url, data=payload, files=files, timeout=12)
            else:
                # Caption ảnh Telegram tối đa 1024 ký tự: gửi ảnh trước rồi gửi toàn văn HTML
                photo_url = f"https://api.telegram.org/bot{token}/sendPhoto"
                with open(image_path, "rb") as photo:
                    requests.post(
                        photo_url,
                        data={"chat_id": chat_id, "caption": "📸 Ảnh bằng chứng vi phạm an toàn"},
                        files={"photo": photo},
                        timeout=12,
                    )
                msg_url = f"https://api.telegram.org/bot{token}/sendMessage"
                resp = requests.post(
                    msg_url,
                    data={
                        "chat_id": chat_id,
                        "text": message[:4096],
                        "parse_mode": "HTML",
                    },
                    timeout=12,
                )
        else:
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            payload = {
                "chat_id": chat_id,
                "text": message[:4096],
                "parse_mode": "HTML",
            }
            resp = requests.post(url, data=payload, timeout=12)

        if resp.status_code == 200:
            logger.info("Đã gửi thông báo Telegram thành công!")
            return True, "Gửi thông báo Telegram thành công!"
        else:
            try:
                err_data = resp.json()
                err_desc = err_data.get("description", resp.text)
            except Exception:
                err_desc = resp.text
            logger.error(f"Gửi Telegram thất bại (Mã {resp.status_code}): {err_desc}")
            return False, f"Telegram API lỗi ({resp.status_code}): {err_desc}"
    except requests.exceptions.Timeout:
        logger.error("Hết thời gian chờ kết nối tới Telegram API (Timeout).")
        return False, "Hết thời gian chờ kết nối tới Telegram API (Timeout)."
    except Exception as e:
        logger.error(f"Lỗi khi gửi tin nhắn qua Telegram: {e}")
        return False, f"Lỗi kết nối Telegram: {str(e)}"


def send_test_telegram(
    token: Optional[str] = None,
    chat_id: Optional[str] = None,
    custom_message: Optional[str] = None,
) -> Tuple[bool, str]:
    """Gửi tin nhắn kiểm tra kết nối Telegram Bot (sử dụng mẫu tin nhắn đang cấu hình).

    Args:
        token: Bot Token (nếu không truyền sẽ lấy từ cấu hình đã lưu).
        chat_id: Chat ID (nếu không truyền sẽ lấy từ cấu hình đã lưu).
        custom_message: Nội dung HTML tùy chọn để gửi thử trực tiếp từ trình chỉnh sửa mẫu.

    Returns:
        Tuple[bool, str]: (Thành công hay không, Thông báo kết quả).
    """
    if not token or not chat_id or is_masked_secret(token):
        cfg = load_notification_config(mask_secrets=False)
        if not token or is_masked_secret(token):
            token = cfg.get("telegram_bot_token", "")
        chat_id = chat_id or cfg.get("telegram_chat_id", "")

    if not token or not chat_id:
        return False, "Vui lòng nhập đầy đủ Telegram Bot Token và Chat ID!"

    if custom_message is not None and custom_message.strip():
        msg = custom_message.strip()
    else:
        from src.templates.service import (
            get_template_service,
            render_telegram_test_message,
        )

        tpl_cfg = get_template_service().get_templates().telegram
        msg = render_telegram_test_message(tpl_cfg)

    return _send_telegram_sync(token, chat_id, msg)


def _send_webhook_sync(webhook_url: str, payload: Dict[str, Any]) -> Tuple[bool, str]:
    """Gửi Webhook đồng bộ (chạy trong background thread), có kiểm tra chống SSRF.

    Args:
        webhook_url: URL Webhook đích.
        payload: Dữ liệu JSON cảnh báo.

    Returns:
        Tuple[bool, str]: (Thành công hay không, Thông báo kết quả).
    """
    if not is_safe_webhook_url(webhook_url):
        logger.warning(f"Từ chối gửi Webhook tới URL không an toàn (nghi vấn SSRF): {webhook_url}")
        return False, "URL Webhook không hợp lệ hoặc trỏ vào dải mạng nội bộ bị chặn."

    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        if resp.status_code in (200, 201, 202, 204):
            logger.info("Đã gửi Webhook cảnh báo thành công!")
            return True, "Đã gửi Webhook thành công!"
        else:
            logger.error(f"Gửi Webhook thất bại. Status code: {resp.status_code}")
            return False, f"Webhook trả về lỗi mã {resp.status_code}"
    except Exception as e:
        logger.error(f"Lỗi khi gửi Webhook: {e}")
        return False, f"Lỗi gửi Webhook: {str(e)}"


async def send_violation_alert(
    violation_type: str,
    confidence: float,
    snapshot_path: Optional[str] = None,
    track_id: Optional[int] = None,
    camera_id: str = "CAM-01",
    camera_name: str = "Khu vực chính",
) -> None:
    """Gửi cảnh báo vi phạm qua Telegram / Webhook bất đồng bộ sử dụng mẫu cấu hình.

    Args:
        violation_type: Loại vi phạm (vd: no-helmet).
        confidence: Độ tin cậy (0.0 - 1.0).
        snapshot_path: Đường dẫn tới file ảnh snapshot vi phạm.
        track_id: ID theo dõi đối tượng (ByteTrack).
        camera_id: Mã kênh camera phát hiện vi phạm.
        camera_name: Tên khu vực / camera phát hiện vi phạm.
    """
    config = load_notification_config()

    # Kiểm tra xem loại vi phạm này có trong danh sách cần thông báo không
    notify_list = config.get("notify_violations", [])
    if (
        notify_list
        and violation_type not in notify_list
        and not violation_type.startswith("relation_")
    ):
        return

    from src.templates.service import (
        get_template_service,
        render_telegram_violation_message,
    )

    tpl_cfg = get_template_service().get_templates().telegram
    message = render_telegram_violation_message(
        template_cfg=tpl_cfg,
        violation_type=violation_type,
        confidence=confidence,
        camera_id=camera_id,
        camera_name=camera_name,
        track_id=track_id,
    )

    # Chạy gửi thông báo trong thread riêng để không block asyncio event loop
    loop = asyncio.get_event_loop()

    if (
        config.get("telegram_enabled")
        and config.get("telegram_bot_token")
        and config.get("telegram_chat_id")
    ):
        loop.run_in_executor(
            None,
            _send_telegram_sync,
            config["telegram_bot_token"],
            config["telegram_chat_id"],
            message,
            snapshot_path,
        )

    if config.get("webhook_enabled") and config.get("webhook_url"):
        webhook_payload = {
            "event": "SAFETY_VIOLATION",
            "type": violation_type,
            "label": get_violation_vietnamese_label(violation_type),
            "confidence": confidence,
            "track_id": track_id,
            "camera_id": camera_id,
            "camera_name": camera_name,
            "timestamp": datetime.now().isoformat(),
            "snapshot_url": snapshot_path,
        }
        loop.run_in_executor(
            None,
            _send_webhook_sync,
            config["webhook_url"],
            webhook_payload,
        )
