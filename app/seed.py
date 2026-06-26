"""种子数据 — 保证数据库至少有几家保险公司和车型数据可用对比."""


def seed_companies(db) -> None:
    companies = [
        ("中国人民财产保险", "人保车险", "https://www.picc.com"),
        ("中国平安财产保险", "平安车险", "https://www.pingan.com"),
        ("中国太平洋财产保险", "太保车险", "https://www.cpic.com.cn"),
        ("中国人寿财产保险", "国寿财险", "https://www.chinalife.com.cn"),
        ("中华联合财产保险", "中华保险", "https://www.cic.cn"),
        ("中国大地财产保险", "大地保险", "https://www.ccic-net.com.cn"),
    ]
    cur = db.cursor()
    for name, short, site in companies:
        cur.execute(
            "INSERT OR IGNORE INTO insurance_companies (name, short_name, website) VALUES (?, ?, ?)",
            (name, short, site),
        )
    db.commit()


def seed_vehicle_types(db) -> None:
    types = [
        ("6座以下家庭自用汽车", "6座以下", "家庭自用"),
        ("6座及以上家庭自用汽车", "6座及以上", "家庭自用"),
        ("2吨以下非营业货车", "2吨以下", "非营业"),
    ]
    cur = db.cursor()
    for category, seats, usage in types:
        cur.execute(
            "INSERT OR IGNORE INTO vehicle_types (category, seats, usage_type) VALUES (?, ?, ?)",
            (category, seats, usage),
        )
    db.commit()


def seed_compulsory_rates(db) -> None:
    """2026年交强险基准保费（银保监会统一定价）."""
    rates = [
        (1, 950.0),   # 6座以下家庭自用
        (2, 1100.0),  # 6座及以上家庭自用
        (3, 1200.0),  # 2吨以下非营业货车
    ]
    cur = db.cursor()
    for vt_id, premium in rates:
        cur.execute(
            "INSERT OR IGNORE INTO compulsory_base_rates (vehicle_type_id, base_premium) VALUES (?, ?)",
            (vt_id, premium),
        )
    db.commit()


def seed_commercial_plans(db) -> None:
    """商业险示例方案 — 基于各公司公开费率表估算（实际需爬取更新）."""
    plans = [
        # company_id, plan_name, coverage_type, liability_limit, premium_rate, deductible
        # 三者险 (Third-party liability)
        (1, "三者险50万", "三者险", "50万", 1200.0, 0),
        (1, "三者险100万", "三者险", "100万", 1600.0, 0),
        (1, "三者险150万", "三者险", "150万", 1900.0, 0),
        (1, "车损险", "车损险", "按车价", 0.012, 0),
        (1, "车上人员责任险", "车上人员", "1万/座", 100.0, 0),
        (2, "三者险50万", "三者险", "50万", 1150.0, 0),
        (2, "三者险100万", "三者险", "100万", 1550.0, 0),
        (2, "三者险150万", "三者险", "150万", 1850.0, 0),
        (2, "车损险", "车损险", "按车价", 0.011, 0),
        (2, "车上人员责任险", "车上人员", "1万/座", 95.0, 0),
        (3, "三者险50万", "三者险", "50万", 1180.0, 0),
        (3, "三者险100万", "三者险", "100万", 1580.0, 0),
        (3, "三者险150万", "三者险", "150万", 1880.0, 0),
        (3, "车损险", "车损险", "按车价", 0.0115, 0),
        (3, "车上人员责任险", "车上人员", "1万/座", 98.0, 0),
        (4, "三者险50万", "三者险", "50万", 1100.0, 0),
        (4, "三者险100万", "三者险", "100万", 1500.0, 0),
        (4, "三者险150万", "三者险", "150万", 1800.0, 0),
        (4, "车损险", "车损险", "按车价", 0.0105, 0),
        (4, "车上人员责任险", "车上人员", "1万/座", 90.0, 0),
        (5, "三者险50万", "三者险", "50万", 1130.0, 0),
        (5, "三者险100万", "三者险", "100万", 1530.0, 0),
        (5, "三者险150万", "三者险", "150万", 1830.0, 0),
        (5, "车损险", "车损险", "按车价", 0.0112, 0),
        (5, "车上人员责任险", "车上人员", "1万/座", 96.0, 0),
        (6, "三者险50万", "三者险", "50万", 1100.0, 0),
        (6, "三者险100万", "三者险", "100万", 1500.0, 0),
        (6, "三者险150万", "三者险", "150万", 1800.0, 0),
        (6, "车损险", "车损险", "按车价", 0.0108, 0),
        (6, "车上人员责任险", "车上人员", "1万/座", 92.0, 0),
    ]
    cur = db.cursor()
    for row in plans:
        cur.execute(
            "INSERT OR IGNORE INTO commercial_plans "
            "(company_id, plan_name, coverage_type, liability_limit, premium_rate, deductible) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            row,
        )
    db.commit()


def seed_if_empty(db) -> None:
    """首次运行时自动填充基础数据."""
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM insurance_companies")
    if cur.fetchone()[0] == 0:
        seed_companies(db)
    cur.execute("SELECT COUNT(*) FROM vehicle_types")
    if cur.fetchone()[0] == 0:
        seed_vehicle_types(db)
    cur.execute("SELECT COUNT(*) FROM compulsory_base_rates")
    if cur.fetchone()[0] == 0:
        seed_compulsory_rates(db)
    cur.execute("SELECT COUNT(*) FROM commercial_plans")
    if cur.fetchone()[0] == 0:
        seed_commercial_plans(db)
