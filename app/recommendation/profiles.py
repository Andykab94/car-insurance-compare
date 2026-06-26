"""UserProfile — 用户车险需求画像."""

from dataclasses import dataclass, field
from enum import Enum


class CityTier(str, Enum):
    TIER_1 = "tier_1"    # 北上广深
    TIER_2 = "tier_2"    # 省会/新一线
    TIER_3 = "tier_3"    # 地级市
    TIER_4 = "tier_4"    # 县城/农村


@dataclass
class UserProfile:
    """用户车辆与驾驶画像，经过验证后所有衍生字段自动计算。"""

    car_age: int                # 车龄（年），0-30
    city: str                   # 城市名
    annual_mileage: int         # 年行驶里程（公里）
    accident_history_3yr: int   # 近3年出险次数
    budget: float               # 年度预算（元）
    car_price: float | None = None  # 车辆购买价（可选，计算车损险用）

    # 衍生字段（由 _derive 自动填充）
    city_tier: CityTier = field(init=False)
    region: str = field(init=False, default="其他")
    is_new_car: bool = field(init=False)
    is_old_car: bool = field(init=False)
    is_high_mileage: bool = field(init=False)
    has_accident_history: bool = field(init=False)
    is_tier1_city: bool = field(init=False)
    is_southern: bool = field(init=False)

    def derive(self, tier: str, region: str) -> None:
        """根据城市分级数据填充衍生字段。"""
        tier_map = {
            "tier_1": CityTier.TIER_1,
            "tier_2": CityTier.TIER_2,
            "tier_3": CityTier.TIER_3,
            "tier_4": CityTier.TIER_4,
        }
        self.city_tier = tier_map.get(tier, CityTier.TIER_3)
        self.region = region
        self.is_new_car = self.car_age <= 2
        self.is_old_car = self.car_age >= 8
        self.is_high_mileage = self.annual_mileage > 20000
        self.has_accident_history = self.accident_history_3yr > 0
        self.is_tier1_city = self.city_tier == CityTier.TIER_1
        self.is_southern = region in ("south", "central")

    @property
    def is_low_budget(self) -> bool:
        """预算低于基础方案门槛。"""
        return self.budget < 1200  # 交强险+三者险最低约1200
