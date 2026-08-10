"""认证模块 Pydantic Schemas"""

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class LoginRequest(BaseModel):
    """密码登录 — username 字段可接受用户名或手机号，后端自动识别"""
    username: str = Field(..., min_length=1, max_length=50, description="用户名或手机号")
    password: str = Field(..., min_length=8, max_length=100, description="密码(至少8位，含大小写字母和数字)")

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("密码至少8位")
        if not any(c.isupper() for c in v):
            raise ValueError("密码必须包含大写字母")
        if not any(c.islower() for c in v):
            raise ValueError("密码必须包含小写字母")
        if not any(c.isdigit() for c in v):
            raise ValueError("密码必须包含数字")
        return v


class SendSmsRequest(BaseModel):
    """发送短信验证码"""
    phone_number: str = Field(..., min_length=11, max_length=11, description="手机号（11位）")
    scene: str = Field(default="login", description="场景: login / register")

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        if not re.match(r"^1[3-9]\d{9}$", v):
            raise ValueError("请输入正确的11位手机号")
        return v

    @field_validator("scene")
    @classmethod
    def validate_scene(cls, v: str) -> str:
        if v not in ("login", "register"):
            raise ValueError("scene 必须为 login 或 register")
        return v


class SmsLoginRequest(BaseModel):
    """短信验证码登录"""
    phone_number: str = Field(..., min_length=11, max_length=11, description="手机号（11位）")
    verify_code: str = Field(..., min_length=6, max_length=6, description="短信验证码（6位）")

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        if not re.match(r"^1[3-9]\d{9}$", v):
            raise ValueError("请输入正确的11位手机号")
        return v


class RegisterRequest(BaseModel):
    """客户自助注册 — 短信验证码注册"""
    username: str = Field(..., min_length=1, max_length=50, description="用户名")
    phone: str = Field(..., description="手机号（11位）")
    verify_code: str = Field(..., min_length=6, max_length=6, description="短信验证码（6位）")
    password: str = Field(..., min_length=8, max_length=100, description="密码(至少8位，含大小写字母和数字)")
    confirm_password: str = Field(..., min_length=8, max_length=100, description="确认密码")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        if not re.match(r"^1[3-9]\d{9}$", v):
            raise ValueError("请输入正确的11位手机号")
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("密码至少8位")
        if not any(c.isupper() for c in v):
            raise ValueError("密码必须包含大写字母")
        if not any(c.islower() for c in v):
            raise ValueError("密码必须包含小写字母")
        if not any(c.isdigit() for c in v):
            raise ValueError("密码必须包含数字")
        return v

    @model_validator(mode="after")
    def validate_password_match(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("两次输入的密码不一致")
        return self


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: "UserBrief"


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., description="Refresh Token")


class UserBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    real_name: str
    role: str
    phone: str | None = None
    email: str | None = None
