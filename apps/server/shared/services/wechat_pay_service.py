"""微信支付 JSAPI（团长开关 + 全局配置）。"""

from __future__ import annotations

import json
import time
import uuid
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.models.order_line import OrderLine
from shared.models.shop_storefront import ShopStorefront
from shared.services.settings_service import SettingsService


class WechatPayService:
    def __init__(self, db: Session):
        self.db = db

    def _pay_settings(self) -> dict[str, str]:
        return SettingsService(self.db).get_plain_values("wechat_pay")

    def is_globally_enabled(self) -> bool:
        raw = (self._pay_settings().get("enabled") or "false").strip().lower()
        return raw in ("1", "true", "yes", "on")

    def create_jsapi_prepay(
        self,
        sf: ShopStorefront,
        *,
        order_ids: list[UUID],
        openid: str,
    ) -> dict:
        if not self.is_globally_enabled():
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="支付未配置")
        if not sf.payment_enabled:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="店铺未开启支付")

        lines = list(
            self.db.execute(
                select(OrderLine).where(
                    OrderLine.id.in_(order_ids),
                    OrderLine.seller_user_id == sf.user_id,
                    OrderLine.order_source == "mini_shop",
                    OrderLine.payment_status == "pending",
                    OrderLine.deleted_at.is_(None),
                )
            ).scalars()
        )
        if not lines:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="待支付订单不存在")

        total_fen = int(sum(Decimal(str(ln.amount_est or 0)) for ln in lines) * 100)
        if total_fen <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="订单金额无效")

        out_trade_no = f"tx{int(time.time())}{uuid.uuid4().hex[:8]}"
        for ln in lines:
            ln.payment_trade_no = out_trade_no
        self.db.commit()

        # ponytail: 未接商户证书时返回 mock 参数，联调时替换为 APIv3 统一下单
        pay_cfg = self._pay_settings()
        if not (pay_cfg.get("mch_id") or "").strip():
            return {
                "mock": True,
                "out_trade_no": out_trade_no,
                "total_fen": total_fen,
                "openid": openid,
                "message": "请配置 wechat_pay 商户参数后启用真实支付",
            }

        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="商户证书已配置，统一下单接口待接入",
        )

    def handle_notify(self, body: bytes) -> dict:
        """支付回调占位。"""
        _ = json.loads(body or b"{}")
        return {"code": "SUCCESS", "message": "成功"}
