"""测试推荐系统 — profiles, rules, engine, budget, scorer."""

import sqlite3
import pytest
from app.recommendation.profiles import UserProfile, CityTier
from app.recommendation.rules import (
    rule_compulsory, rule_third_party_base, rule_third_party_high,
    rule_damage_old_car, rule_damage_new_car, rule_damage_optional,
    rule_occupant, rule_spontaneous, rule_flood, rule_scratch,
    rule_medical_extra, rule_old_car_skip_damage, rule_low_budget_warning,
    Recommendation,
)
from app.recommendation.engine import RecommendationEngine
from app.recommendation.budget import BudgetOptimizer
from app.recommendation.scorer import CompanyScorer


# ═══════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════

def make_profile(**overrides) -> UserProfile:
    """Create a default test profile."""
    tier = overrides.pop("_tier", "tier_2")
    region = overrides.pop("_region", "other")
    params = dict(
        car_age=3, city="TestCity", annual_mileage=15000,
        accident_history_3yr=0, budget=4000, car_price=150000,
    )
    params.update(overrides)
    p = UserProfile(**params)
    p.derive(tier=tier, region=region)
    return p


def make_test_db() -> sqlite3.Connection:
    """Create an in-memory test database with required tables and seed data."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE insurance_companies (
            id INTEGER PRIMARY KEY, name TEXT, short_name TEXT, website TEXT
        );
        CREATE TABLE vehicle_types (
            id INTEGER PRIMARY KEY, category TEXT, seats TEXT, usage_type TEXT
        );
        CREATE TABLE compulsory_base_rates (
            id INTEGER PRIMARY KEY, vehicle_type_id INTEGER, base_premium REAL, effective_year INTEGER
        );
        CREATE TABLE commercial_plans (
            id INTEGER PRIMARY KEY, company_id INTEGER, plan_name TEXT,
            coverage_type TEXT, liability_limit TEXT, premium_rate REAL, deductible REAL
        );
    """)
    # Seed minimal data
    for i, name in enumerate(["PICC", "PingAn", "CPIC"], 1):
        conn.execute("INSERT INTO insurance_companies VALUES (?,?,?,?)", (i, name, name, ""))
    conn.execute("INSERT INTO vehicle_types VALUES (1,'Test','5座','family')")
    conn.execute("INSERT INTO compulsory_base_rates VALUES (1,1,950,2026)")
    # Commercial plans for testing
    plans = [
        (1, "三者险100万", "三者险", "100万", 1600, 0),
        (1, "三者险150万", "三者险", "150万", 1900, 0),
        (1, "车损险", "车损险", "按车价", 0.012, 0),
        (1, "车上人员", "车上人员", "1万/座", 100, 0),
        (1, "不计免赔", "不计免赔", "—", 320, 0),
        (1, "自燃险", "自燃险", "按车价", 0.0016, 0),
        (1, "涉水险", "涉水险", "—", 120, 0),
        (1, "划痕险", "划痕险", "—", 450, 0),
        (1, "医保外用药", "医保外用药", "—", 80, 0),
        (2, "三者险100万", "三者险", "100万", 1550, 0),
        (2, "车损险", "车损险", "按车价", 0.011, 0),
        (2, "车上人员", "车上人员", "1万/座", 95, 0),
        (3, "三者险100万", "三者险", "100万", 1580, 0),
        (3, "车损险", "车损险", "按车价", 0.0115, 0),
        (3, "车上人员", "车上人员", "1万/座", 98, 0),
    ]
    for p in plans:
        conn.execute(
            "INSERT INTO commercial_plans (company_id, plan_name, coverage_type, liability_limit, premium_rate, deductible) VALUES (?,?,?,?,?,?)",
            p,
        )
    conn.commit()
    return conn


# ═══════════════════════════════════════════
# Profile Tests
# ═══════════════════════════════════════════

class TestUserProfile:
    def test_new_car(self):
        p = make_profile(car_age=1)
        assert p.is_new_car is True
        assert p.is_old_car is False

    def test_old_car(self):
        p = make_profile(car_age=10)
        assert p.is_old_car is True
        assert p.is_new_car is False

    def test_mid_car(self):
        p = make_profile(car_age=5)
        assert p.is_new_car is False
        assert p.is_old_car is False

    def test_high_mileage(self):
        p = make_profile(annual_mileage=25000)
        assert p.is_high_mileage is True

    def test_low_mileage(self):
        p = make_profile(annual_mileage=8000)
        assert p.is_high_mileage is False

    def test_accident_history(self):
        p = make_profile(accident_history_3yr=0)
        assert p.has_accident_history is False
        p2 = make_profile(accident_history_3yr=2)
        assert p2.has_accident_history is True

    def test_tier1(self):
        p = make_profile(_tier="tier_1")
        assert p.is_tier1_city is True

    def test_southern(self):
        p = make_profile(_region="south")
        assert p.is_southern is True

    def test_not_southern(self):
        p = make_profile(_region="north")
        assert p.is_southern is False

    def test_low_budget(self):
        p = make_profile(budget=1000)
        assert p.is_low_budget is True

    def test_adequate_budget(self):
        p = make_profile(budget=3000)
        assert p.is_low_budget is False


# ═══════════════════════════════════════════
# Rule Tests
# ═══════════════════════════════════════════

class TestRules:
    def test_compulsory_always(self):
        p = make_profile()
        r = rule_compulsory(p)
        assert r.action == "recommended"
        assert r.priority == 1

    def test_third_party_base_always(self):
        p = make_profile()
        r = rule_third_party_base(p)
        assert r.action == "recommended"
        assert "100" in r.liability_limit

    def test_third_party_high_in_tier1(self):
        p = make_profile(_tier="tier_1")
        r = rule_third_party_high(p)
        assert r is not None
        assert "150" in r.liability_limit

    def test_third_party_high_with_accidents(self):
        p = make_profile(accident_history_3yr=1)
        r = rule_third_party_high(p)
        assert r is not None
        assert "150" in r.liability_limit

    def test_third_party_high_not_triggered(self):
        p = make_profile(_tier="tier_3", annual_mileage=10000, accident_history_3yr=0)
        r = rule_third_party_high(p)
        assert r is None

    def test_damage_old_car(self):
        p = make_profile(car_age=8)
        r = rule_damage_old_car(p)
        assert r is not None
        assert r.action == "recommended"

    def test_damage_new_car_high_budget(self):
        p = make_profile(car_age=1, budget=6000)
        r = rule_damage_new_car(p)
        assert r is not None

    def test_damage_new_car_low_budget(self):
        p = make_profile(car_age=1, budget=3000)
        r = rule_damage_new_car(p)
        assert r is None  # budget < 5000, doesn't trigger

    def test_damage_optional(self):
        p = make_profile(car_age=3, budget=3000)
        r = rule_damage_optional(p)
        assert r is not None
        assert r.action == "optional"

    def test_damage_optional_not_triggered(self):
        p = make_profile(car_age=3, budget=5000)
        r = rule_damage_optional(p)
        assert r is None  # budget >= 4000, doesn't trigger

    def test_occupant_high_mileage(self):
        p = make_profile(annual_mileage=25000)
        r = rule_occupant(p)
        assert r is not None
        assert r.action == "recommended"

    def test_occupant_not_triggered(self):
        p = make_profile(annual_mileage=10000)
        r = rule_occupant(p)
        assert r is None

    def test_spontaneous_old_car(self):
        p = make_profile(car_age=10)
        r = rule_spontaneous(p)
        assert r is not None

    def test_spontaneous_not_old(self):
        p = make_profile(car_age=5)
        r = rule_spontaneous(p)
        assert r is None

    def test_flood_southern(self):
        p = make_profile(_region="south")
        r = rule_flood(p)
        assert r is not None
        assert r.action == "optional"

    def test_flood_northern(self):
        p = make_profile(_region="north")
        r = rule_flood(p)
        assert r is None

    def test_scratch_new_car(self):
        p = make_profile(car_age=1)
        r = rule_scratch(p)
        assert r is not None

    def test_scratch_old_car(self):
        p = make_profile(car_age=5)
        r = rule_scratch(p)
        assert r is None

    def test_medical_always(self):
        p = make_profile()
        r = rule_medical_extra(p)
        assert r is not None
        assert r.action == "recommended"

    def test_old_car_skip_damage(self):
        p = make_profile(car_age=12, car_price=30000)
        r = rule_old_car_skip_damage(p)
        assert r is not None
        assert r.action == "skip"

    def test_old_car_no_skip_if_valuable(self):
        p = make_profile(car_age=12, car_price=80000)
        r = rule_old_car_skip_damage(p)
        assert r is None  # car_price >= 50000

    def test_low_budget_warn(self):
        p = make_profile(budget=800)
        r = rule_low_budget_warning(p)
        assert r is not None
        assert r.priority == 0


# ═══════════════════════════════════════════
# Engine Tests
# ═══════════════════════════════════════════

class TestEngine:
    def test_runs_all_rules(self):
        p = make_profile(car_age=10, _tier="tier_1", _region="south",
                         annual_mileage=25000, accident_history_3yr=1, car_price=30000)
        engine = RecommendationEngine()
        result = engine.evaluate(p)
        # Should have multiple recommendations
        assert len(result.recommendations) >= 5
        # Check dedup: 三者险 should be 150万 not 100万
        tp = [r for r in result.recommended if r.coverage_type == "三者险"]
        assert len(tp) == 1
        assert "150" in tp[0].liability_limit

    def test_dedup_third_party_prefers_high_limit(self):
        p = make_profile(_tier="tier_1")
        engine = RecommendationEngine()
        result = engine.evaluate(p)
        tp = [r for r in result.recommended if r.coverage_type == "三者险"]
        assert len(tp) == 1
        assert "150" in tp[0].liability_limit

    def test_no_crash_on_unknown_profile(self):
        """Even with extreme values, engine shouldn't crash."""
        p = make_profile(car_age=30, annual_mileage=200000, accident_history_3yr=20,
                         budget=500, car_price=0)
        engine = RecommendationEngine()
        result = engine.evaluate(p)
        assert isinstance(result.recommendations, list)

    def test_groups_by_action(self):
        p = make_profile(car_age=12, _region="south", car_price=30000, annual_mileage=5000)
        engine = RecommendationEngine()
        result = engine.evaluate(p)
        assert len(result.recommended) >= 1  # at least compulsory + third party
        # skip might be empty or have car damage skip
        assert isinstance(result.skip, list)


# ═══════════════════════════════════════════
# Budget Optimizer Tests
# ═══════════════════════════════════════════

class TestBudgetOptimizer:
    def test_basic_allocation(self):
        db = make_test_db()
        p = make_profile(budget=4000, car_price=120000)
        engine = RecommendationEngine()
        result = engine.evaluate(p)
        optimizer = BudgetOptimizer(db)
        allocation = optimizer.allocate(p, result, 1)
        assert allocation.total_estimated > 0

    def test_tight_budget(self):
        db = make_test_db()
        p = make_profile(budget=1500, car_price=100000)
        engine = RecommendationEngine()
        result = engine.evaluate(p)
        optimizer = BudgetOptimizer(db)
        allocation = optimizer.allocate(p, result, 1)
        assert allocation.remaining_budget >= 0

    def test_generous_budget(self):
        db = make_test_db()
        p = make_profile(budget=10000, car_price=200000)
        engine = RecommendationEngine()
        result = engine.evaluate(p)
        optimizer = BudgetOptimizer(db)
        allocation = optimizer.allocate(p, result, 1)
        assert allocation.remaining_budget >= 0
        assert len(allocation.coverages_excluded) == 0


# ═══════════════════════════════════════════
# Scorer Tests
# ═══════════════════════════════════════════

class TestCompanyScorer:
    def test_scores_all_companies(self):
        db = make_test_db()
        scorer = CompanyScorer(db)
        companies = scorer.score_companies(1, ["三者险", "车损险"], 120000)
        assert len(companies) >= 3
        # First company should have the highest score
        assert companies[0].score >= companies[-1].score

    def test_empty_coverages(self):
        db = make_test_db()
        scorer = CompanyScorer(db)
        companies = scorer.score_companies(1, [], 120000)
        assert len(companies) >= 3

    def test_score_components(self):
        db = make_test_db()
        scorer = CompanyScorer(db)
        companies = scorer.score_companies(1, ["三者险", "车上人员"], 120000)
        for c in companies:
            assert 0 <= c.score <= 10
            assert c.total_premium >= 0
            assert c.coverage_count >= 0
