"""Mock 支付客户端 — 模拟微信/支付宝沙箱行为"""

import uuid
from datetime import datetime


class MockWechatPay:
    """Mock 微信支付"""

    @staticmethod
    async def create_payment(order_no: str, amount: int, description: str, notify_url: str) -> dict:
        """生成模拟支付参数"""
        return {
            "prepay_id": f"wx_mock_{uuid.uuid4().hex[:16]}",
            "pay_url": f"https://mock.pay.wechat/{order_no}",
            "order_no": order_no,
            "amount": amount,
        }

    @staticmethod
    async def verify_callback(data: dict) -> bool:
        """Mock 验签——检查签名字段存在性（生产环境须实现 RSA/SM2 签名验证）"""
        # 至少需要 pay_no 和 amount 字段，模拟验签逻辑
        has_pay_no = bool(data.get("pay_no") or data.get("out_trade_no"))
        has_amount = bool(data.get("amount") or data.get("total_fee"))
        return has_pay_no and has_amount


class MockAlipay:
    """Mock 支付宝"""

    @staticmethod
    async def create_payment(order_no: str, amount: int, description: str, notify_url: str) -> dict:
        return {
            "trade_no": f"ali_mock_{uuid.uuid4().hex[:16]}",
            "pay_url": f"https://mock.pay.alipay/{order_no}",
            "order_no": order_no,
            "amount": amount,
        }

    @staticmethod
    async def verify_callback(data: dict) -> bool:
        has_pay_no = bool(data.get("pay_no") or data.get("out_trade_no"))
        has_amount = bool(data.get("amount") or data.get("total_fee"))
        return has_pay_no and has_amount
