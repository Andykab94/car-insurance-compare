"""测试理赔模拟器."""

import pytest
from app.claims_simulator import (
    calc_compulsory,
    calc_third_party,
    calc_vehicle_damage,
    calc_special_coverages,
    simulate_one_plan,
    simulate_scenarios,
    CoveragePayout,
    PlanSimulation,
)


class TestCompulsory:
    def test_rear_end_full(self):
        r = calc_compulsory("rear_end", 80000)
        assert r.pays == 2000  # capped at property limit

    def test_rear_end_small(self):
        r = calc_compulsory("rear_end", 1500)
        assert r.pays == 1500  # capped at actual loss

    def test_hit_pedestrian(self):
        r = calc_compulsory("hit_pedestrian", 50000)
        assert r.pays == 18000  # capped at medical limit

    def test_self_ignition(self):
        r = calc_compulsory("self_ignition", 50000)
        assert r.pays == 0

    def test_flood(self):
        r = calc_compulsory("flood", 50000)
        assert r.pays == 0

    def test_parking_scratch(self):
        r = calc_compulsory("parking_scratch", 5000)
        assert r.pays == 0


class TestThirdParty:
    def test_with_waiver(self):
        r = calc_third_party("rear_end", 80000, 2000, "150万", True)
        assert r.pays == 78000  # remaining after 2000 compulsory

    def test_without_waiver(self):
        r = calc_third_party("rear_end", 80000, 2000, "100万", False)
        assert r.pays == 62400.0  # 80% of 78000

    def test_exceeds_limit(self):
        r = calc_third_party("rear_end", 2000000, 2000, "100万", True)
        assert r.pays == 1000000  # capped at limit

    def test_not_applicable(self):
        r = calc_third_party("self_ignition", 50000, 0, "100万", True)
        assert r.pays == 0


class TestVehicleDamage:
    def test_with_coverage(self):
        r = calc_vehicle_damage("parking_scratch", 5000, 150000, True, True)
        assert r.pays == 5000

    def test_without_coverage(self):
        r = calc_vehicle_damage("parking_scratch", 5000, 150000, False, True)
        assert r.pays == 0

    def test_self_ignition_not_covered(self):
        r = calc_vehicle_damage("self_ignition", 50000, 150000, True, True)
        assert r.pays == 0  # vehicle damage doesn't cover self-ignition

    def test_without_waiver(self):
        r = calc_vehicle_damage("parking_scratch", 5000, 150000, True, False)
        assert r.pays == 4000.0  # 80% of 5000


class TestSpecialCoverages:
    def test_self_ignition_with_coverage(self):
        results = calc_special_coverages("self_ignition", 50000, 80000, ["自燃险"])
        assert any(p.coverage_name == "自燃险" and p.pays == 50000 for p in results)

    def test_self_ignition_without_coverage(self):
        results = calc_special_coverages("self_ignition", 50000, 80000, [])
        assert any(p.coverage_name == "自燃险" and p.pays == 0 for p in results)

    def test_flood_with_wading(self):
        results = calc_special_coverages("flood", 50000, 100000, ["涉水险"])
        wading = [p for p in results if p.coverage_name == "涉水险"][0]
        assert wading.pays > 0  # engine portion paid

    def test_flood_without_wading(self):
        results = calc_special_coverages("flood", 50000, 100000, [])
        wading = [p for p in results if p.coverage_name == "涉水险"][0]
        assert wading.pays == 0

    def test_scratch_with_coverage(self):
        results = calc_special_coverages("parking_scratch", 3000, 150000, ["划痕险"])
        scratch = [p for p in results if p.coverage_name == "划痕险"][0]
        assert scratch.pays == 3000  # under 5000 cap

    def test_scratch_exceeds_cap(self):
        results = calc_special_coverages("parking_scratch", 8000, 150000, ["划痕险"])
        scratch = [p for p in results if p.coverage_name == "划痕险"][0]
        assert scratch.pays == 5000  # capped


class TestFullSimulation:
    def test_rear_end_with_full_coverage(self):
        sim = simulate_one_plan(
            "rear_end", 80000, 150000,
            ["三者险", "车损险"], True, "150万", "Test Plan"
        )
        assert sim.out_of_pocket == 0
        assert sim.total_insured_pays == 80000

    def test_rear_end_without_waiver(self):
        sim = simulate_one_plan(
            "rear_end", 80000, 150000,
            ["三者险"], False, "100万", "Test Plan"
        )
        assert sim.out_of_pocket > 0

    def test_self_ignition_without_coverage(self):
        sim = simulate_one_plan(
            "self_ignition", 50000, 80000,
            ["三者险"], False, "100万", "Test Plan"
        )
        assert sim.out_of_pocket == 50000  # nothing covers it

    def test_simulate_scenarios_returns_three_plans(self):
        sims = simulate_scenarios("rear_end", 80000, 150000, ["三者险", "不计免赔"], "150万")
        assert len(sims) == 3  # Plan A, B, C

    def test_best_plan_has_lowest_out_of_pocket(self):
        sims = simulate_scenarios("parking_scratch", 5000, 100000, ["车损险"], "100万")
        assert sims[0].out_of_pocket <= sims[-1].out_of_pocket
        assert sims[0].is_best is True
