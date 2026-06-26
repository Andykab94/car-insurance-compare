"""推荐引擎 — 编排规则，产出结构化推荐结果."""

import sqlite3
from dataclasses import dataclass, field
from app.recommendation.profiles import UserProfile
from app.recommendation.rules import Recommendation, ALL_RULES


@dataclass
class RecommendationResult:
    """推荐引擎输出."""

    profile: UserProfile
    recommendations: list[Recommendation] = field(default_factory=list)

    @property
    def recommended(self) -> list[Recommendation]:
        return [r for r in self.recommendations if r.action == "recommended"]

    @property
    def optional(self) -> list[Recommendation]:
        return [r for r in self.recommendations if r.action == "optional"]

    @property
    def skip(self) -> list[Recommendation]:
        return [r for r in self.recommendations if r.action == "skip"]

    @property
    def warnings(self) -> list[Recommendation]:
        """优先级为0的是系统警告（如预算不足）."""
        return [r for r in self.recommendations if r.priority == 0]


class RecommendationEngine:
    """规则编排引擎 — 注册规则 → 评估用户画像 → 返回结果."""

    def __init__(self):
        self._rules: list = list(ALL_RULES)

    def register_rule(self, rule_fn) -> None:
        """动态注册新规则。"""
        self._rules.append(rule_fn)

    def evaluate(self, profile: UserProfile) -> RecommendationResult:
        """对所有已注册规则逐一评估，去重后返回结果。

        去重逻辑：同一 coverage_type 保留优先级最高（数字最小）的结果。
        规则可能输出不同 action（如同时有 recommended 和 skip），
        recommended 优先于 optional 优先于 skip。
        """
        seen: dict[str, Recommendation] = {}
        action_rank = {"recommended": 0, "optional": 1, "skip": 2}

        for rule in self._rules:
            try:
                result = rule(profile)
            except Exception:
                continue
            if result is None:
                continue

            key = result.coverage_type
            if key in seen:
                existing = seen[key]
                new_rank = action_rank.get(result.action, 9)
                old_rank = action_rank.get(existing.action, 9)

                if new_rank < old_rank:
                    # 新结果 action 更强
                    seen[key] = result
                elif new_rank == old_rank and result.priority < existing.priority:
                    # 同 action，新结果优先级更高
                    seen[key] = result
                elif new_rank == old_rank and result.priority == existing.priority:
                    # 同 action 同优先级，三者险保留保额更高的
                    if key == "三者险":
                        try:
                            new_limit = int(result.liability_limit.replace("万", ""))
                            old_limit = int(existing.liability_limit.replace("万", ""))
                            if new_limit > old_limit:
                                seen[key] = result
                        except ValueError:
                            pass
                # 否则保留已有的
            else:
                seen[key] = result

        recommendations = sorted(seen.values(), key=lambda r: (r.priority, r.action))
        return RecommendationResult(profile=profile, recommendations=recommendations)


# ═══════════════════════════════════════════
# AI 增强接口（预留）
# ═══════════════════════════════════════════

class AIRuleEvaluator:
    """第二期接入 Claude API 时实现此类 —— 对规则结果做深度自然语言解读."""

    async def evaluate(
        self, profile: UserProfile, rule_results: RecommendationResult
    ) -> str:
        """返回针对该用户画像的个性化深度分析文本。"""
        raise NotImplementedError(
            "AI增强功能尚未启用。后续在 engine.py 中接入 Claude API 后实现。"
        )
