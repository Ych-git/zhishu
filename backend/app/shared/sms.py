"""阿里云短信服务客户端 — 验证码发送与校验"""

import json
import logging
import random
from typing import Optional

from app.config import settings

logger = logging.getLogger("sms")

# 模块加载时检测 SDK 是否可用
_ALIYUN_SDK_AVAILABLE = False
try:
    import alibabacloud_dypnsapi20170525  # noqa: F401
    import alibabacloud_tea_util          # noqa: F401
    import alibabacloud_tea_openapi       # noqa: F401

    _ALIYUN_SDK_AVAILABLE = True
except ImportError:
    logger.warning(
        "阿里云 Dypnsapi SDK 未安装，SMS 将降级为 Mock 模式。"
        "如需使用真实短信，请执行: pip install alibabacloud_dypnsapi20170525 alibabacloud_tea_util alibabacloud_tea_openapi"
    )


class MockSmsClient:
    """Mock 模式 — 验证码固定为 000000，控制台打印（开发环境使用）"""

    async def send_verify_code(self, phone_number: str, scene: str = "login") -> str:
        logger.info(f"[MockSMS] 发送验证码到 {phone_number}，场景={scene}，验证码=000000")
        return "000000"

    async def check_verify_code(self, phone_number: str, code: str) -> bool:
        logger.info(f"[MockSMS] 校验验证码: phone={phone_number}, code={code}")
        return code == "000000"


class AliyunSmsClient:
    """阿里云 Dypnsapi 短信客户端"""

    def __init__(
        self,
        access_key_id: str,
        access_key_secret: str,
        endpoint: str = "dypnsapi.aliyuncs.com",
        sign_name: str = "",
        template_code: str = "",
    ):
        self.access_key_id = access_key_id
        self.access_key_secret = access_key_secret
        self.endpoint = endpoint
        self.sign_name = sign_name
        self.template_code = template_code
        self._client: Optional[object] = None

    def _get_client(self):
        if self._client is None:
            from alibabacloud_dypnsapi20170525.client import Client as DypnsapiClient
            from alibabacloud_credentials.client import Client as CredentialClient
            from alibabacloud_tea_openapi import models as open_api_models

            credential = CredentialClient()
            config = open_api_models.Config(credential=credential)
            config.access_key_id = self.access_key_id
            config.access_key_secret = self.access_key_secret
            config.endpoint = self.endpoint
            self._client = DypnsapiClient(config)
        return self._client

    @staticmethod
    def _generate_code() -> str:
        """生成 6 位随机数字验证码"""
        return f"{random.randint(0, 999999):06d}"

    async def send_verify_code(self, phone_number: str, scene: str = "login") -> str:
        """
        发送短信验证码。
        返回生成的验证码（用于存入 Redis），失败抛出异常。
        """
        from alibabacloud_dypnsapi20170525 import models as dypnsapi_models
        from alibabacloud_tea_util import models as util_models

        code = self._generate_code()
        client = self._get_client()
        request = dypnsapi_models.SendSmsVerifyCodeRequest(
            phone_number=phone_number,
            sign_name=self.sign_name,
            template_code=self.template_code,
            template_param=json.dumps({"code": code, "min": "5"}),
        )
        runtime = util_models.RuntimeOptions()
        try:
            resp = await client.send_sms_verify_code_with_options_async(request, runtime)
            body = resp.body
            resp_info = {
                "code": body.code,
                "message": body.message,
                "request_id": body.request_id,
            }
            logger.info(f"[AliyunSMS] 发送响应: {json.dumps(resp_info, ensure_ascii=False)}")

            if body.code != "OK":
                raise RuntimeError(f"短信发送失败: [{body.code}] {body.message}")

            logger.info(f"[AliyunSMS] 发送成功: phone={phone_number}")
            return code
        except RuntimeError:
            raise
        except Exception as exc:
            logger.error(f"[AliyunSMS] 发送异常: phone={phone_number}, error={exc}")
            raise

    async def check_verify_code(self, phone_number: str, code: str) -> bool:
        """校验短信验证码 — 调用阿里云 CheckSmsVerifyCode API"""
        from alibabacloud_dypnsapi20170525 import models as dypnsapi_models
        from alibabacloud_tea_util import models as util_models

        client = self._get_client()
        request = dypnsapi_models.CheckSmsVerifyCodeRequest(
            phone_number=phone_number,
            verify_code=code,
        )
        runtime = util_models.RuntimeOptions()
        try:
            resp = await client.check_sms_verify_code_with_options_async(request, runtime)
            body = resp.body
            logger.info(
                f"[AliyunSMS] 校验响应: code={body.code}, msg={body.message}, "
                f"phone={phone_number}"
            )
            return body.code == "OK"
        except Exception as exc:
            logger.error(f"[AliyunSMS] 校验异常: phone={phone_number}, error={exc}")
            raise


def get_sms_client():
    """工厂函数 — 根据配置返回 Mock 或真实客户端；SDK 不可用时降级到 Mock"""
    if not settings.SMS_ENABLED or not settings.SMS_ACCESS_KEY_ID:
        return MockSmsClient()
    if not _ALIYUN_SDK_AVAILABLE:
        logger.warning("SMS 已启用但 SDK 不可用，降级为 Mock 模式")
        return MockSmsClient()
    return AliyunSmsClient(
        access_key_id=settings.SMS_ACCESS_KEY_ID,
        access_key_secret=settings.SMS_ACCESS_KEY_SECRET,
        endpoint=settings.SMS_ENDPOINT,
        sign_name=settings.SMS_SIGN_NAME,
        template_code=settings.SMS_TEMPLATE_CODE,
    )
