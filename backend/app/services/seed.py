"""Idempotent realistic synthetic seed script for VOLTERRA.

Run via: python -m app.services.seed
NOTE: All data is synthetic for HackSmart 2.0 demonstration purposes.
"""

from datetime import timedelta
import random
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal, utcnow
from app.core.security import hash_password
from app.intelligence.eligibility import BatterySnapshot, EligibilityConfig, RequestSnapshot
from app.intelligence.energy import compute_usable_capacity_kwh, estimate_journey_energy
from app.intelligence.explainer import build_explanation
from app.intelligence.optimizer import optimize_allocations
from app.models.entities import (
    Allocation,
    AllocationExplanation,
    AuditLog,
    Battery,
    BatteryTelemetry,
    Driver,
    ModelVersion,
    SimulationRun,
    Station,
    SwapRequest,
    User,
    Vehicle,
)


def _ensure_judge_demo_user(db: Session, station_id=None) -> bool:
    """Idempotently ensure limited judge/demo operator account exists."""
    existing = db.scalar(select(User).where(User.email == "judge@volterra.ai"))
    if existing is not None:
        return False
    db.add(
        User(
            email="judge@volterra.ai",
            full_name="HackSmart Judge Demo",
            password_hash=hash_password("VolterraJudge!2026"),
            role="operator",
            station_id=station_id,
        )
    )
    db.commit()
    return True


def seed_database(db: Session) -> dict:
    existing_stations = db.scalar(select(func.count(Station.id))) or 0
    if existing_stations > 0:
        first_station = db.scalar(select(Station).order_by(Station.code.asc()).limit(1))
        judge_added = _ensure_judge_demo_user(db, first_station.id if first_station else None)
        return {
            "seeded": False,
            "judge_demo_added": judge_added,
            "message": "Database already contains seed data.",
        }

    rng = random.Random(2026)
    now = utcnow()

    # 1. Stations (Delhi NCR synthetic swap hubs)
    station_specs = [
        ("STN-DEL-CP", "Connaught Hub", "New Delhi", "Outer Circle Block M, Connaught Place", 28.6315, 77.2167, 24, "operational"),
        ("STN-GGN-44", "CyberCity Swap", "Gurugram", "Plot 18, Sector 44 Institutional Area", 28.4501, 77.0725, 22, "operational"),
        ("STN-NOI-62", "Sector 62 Grid", "Noida", "B-24 Electronic City Rd, Sector 62", 28.6279, 77.3649, 20, "operational"),
        ("STN-DEL-SK", "Saket Metro Dock", "New Delhi", "District Centre Press Enclave Rd", 28.5245, 77.2166, 18, "operational"),
        ("STN-DEL-RH", "Rohini North Bay", "New Delhi", "Sector 7 Service Lane, Outer Ring Rd", 28.7041, 77.1180, 16, "degraded"),
    ]
    stations = []
    for code, name, city, addr, lat, lng, cap, st in station_specs:
        s = Station(
            code=code, name=name, city=city, address=addr,
            latitude=lat, longitude=lng, capacity_slots=cap, status=st,
        )
        db.add(s)
        stations.append(s)
    db.flush()

    # 2. Users (Admin, Operator, Driver demo accounts)
    admin_user = User(
        email="admin@volterra.ai",
        full_name="Aarav Mehta",
        password_hash=hash_password("VolterraAdmin!2026"),
        role="admin",
    )
    op_user = User(
        email="operator@volterra.ai",
        full_name="Priya Nair",
        password_hash=hash_password("VolterraOp!2026"),
        role="operator",
        station_id=stations[0].id,
    )
    drv_user = User(
        email="driver@volterra.ai",
        full_name="Rohan Verma",
        password_hash=hash_password("VolterraDrv!2026"),
        role="driver",
    )
    judge_user = User(
        email="judge@volterra.ai",
        full_name="HackSmart Judge Demo",
        password_hash=hash_password("VolterraJudge!2026"),
        role="operator",
        station_id=stations[0].id,
    )
    db.add_all([admin_user, op_user, drv_user, judge_user])
    db.flush()

    # 3. Batteries (60 batteries across 5 stations & 3 formats with deliberate edge cases)
    formats = [
        ("LFP-48V", "LFP", 2.4, 51.2),
        ("LFP-60V", "LFP", 3.2, 64.0),
        ("NMC-72V", "NMC", 4.5, 72.0),
    ]
    batteries = []
    b_idx = 1
    for s_i, station in enumerate(stations):
        count = 14 if s_i < 2 else (12 if s_i < 4 else 8)
        for slot in range(1, count + 1):
            fmt, chem, rated, nominal_v = formats[(b_idx + s_i) % 3]
            soc = round(rng.uniform(42, 99), 1)
            soh = round(rng.uniform(76, 99), 1)
            temp = round(rng.uniform(21.5, 36.5), 1)
            cycles = rng.randint(45, 780)
            status = "available"
            has_fault = False
            fault_code = None
            telem_age_min = rng.randint(1, 14)

            # Intentional realistic operational states / edge cases
            if b_idx in (7, 19, 33, 47):
                status = "charging"
                soc = round(rng.uniform(18, 52), 1)
            elif b_idx in (13, 38):
                status = "available"
                soh = round(rng.uniform(61, 67), 1)  # Below 70% SOH floor
            elif b_idx in (16, 44):
                status = "available"
                temp = round(rng.uniform(47.2, 52.8), 1)  # Thermal violation
            elif b_idx in (22, 51):
                status = "faulty"
                has_fault = True
                fault_code = "BMS_CELL_IMBALANCE" if b_idx == 22 else "THERMISTOR_DRIFT"
            elif b_idx in (28, 55):
                status = "available"
                telem_age_min = rng.randint(48, 120)  # Stale telemetry (>30m)
            elif b_idx in (9, 25, 41):
                status = "in_use"
            elif b_idx in (31,):
                status = "maintenance"
            elif b_idx % 5 == 0:
                soc = round(rng.uniform(88, 99), 1)
                soh = round(rng.uniform(91, 99), 1)
            elif b_idx % 4 == 0:
                soc = round(rng.uniform(58, 79), 1)

            usable = compute_usable_capacity_kwh(rated, soc, soh)
            last_t = now - timedelta(minutes=telem_age_min)
            code = f"BAT-{fmt[:3]}-{b_idx:03d}"
            bat = Battery(
                battery_code=code,
                station_id=station.id,
                battery_format=fmt,
                chemistry=chem,
                rated_capacity_kwh=rated,
                soc_pct=soc,
                soh_pct=soh,
                usable_capacity_kwh=usable,
                temperature_c=temp,
                cycle_count=cycles,
                status=status,
                has_fault=has_fault,
                fault_code=fault_code,
                slot_number=slot,
                last_telemetry_at=last_t,
                last_allocated_at=now - timedelta(hours=rng.randint(2, 72)) if cycles > 100 else None,
            )
            db.add(bat)
            db.flush()
            batteries.append(bat)

            # Seed 6 historical telemetry snapshots per battery for smooth trend charts
            for h in range(5, -1, -1):
                hist_time = last_t - timedelta(hours=h * 4)
                hist_soc = round(max(10.0, min(100.0, soc + rng.uniform(-18, 12) * (h / 5))), 1)
                hist_soh = round(min(100.0, soh + h * 0.08), 2)
                hist_temp = round(max(16.0, min(58.0, temp + rng.uniform(-3.0, 3.0))), 1)
                db.add(
                    BatteryTelemetry(
                        battery_id=bat.id,
                        recorded_at=hist_time,
                        soc_pct=hist_soc if h > 0 else soc,
                        soh_pct=hist_soh if h > 0 else soh,
                        temperature_c=hist_temp if h > 0 else temp,
                        voltage_v=round(nominal_v * (0.9 + 0.14 * ((hist_soc if h > 0 else soc) / 100)), 2),
                        current_a=round(rng.uniform(4.0, 18.0) if status == "charging" else 0.0, 1),
                        cycle_count=max(0, cycles - (h // 2)),
                        has_fault=has_fault if h == 0 else False,
                        source="synthetic_bms",
                    )
                )
            b_idx += 1

    # 4. Drivers & Vehicles (16 drivers)
    driver_specs = [
        ("Rohan Verma", "+91-98101-44012", 0, "DL-1EV-4021", "Yulu Wynn Cargo", "2w_cargo", "LFP-48V", 0.032, 68.0, drv_user.id),
        ("Karan Singh", "+91-98102-51209", 0, "DL-1EV-4832", "Ola S1 Pro Fleet", "2w_scooter", "LFP-60V", 0.038, 82.0, None),
        ("Deepak Yadav", "+91-98103-67411", 0, "DL-1ER-2219", "Mahindra Treo Zor", "3w_cargo", "NMC-72V", 0.062, 70.0, None),
        ("Ananya Sharma", "+91-98104-11984", 0, "DL-1EV-7745", "Ather 450X Commercial", "2w_scooter", "LFP-48V", 0.030, 75.0, None),
        ("Vikram Patel", "+91-98105-88231", 1, "HR-26EV-1092", "Piaggio Ape E-Xtra", "3w_cargo", "NMC-72V", 0.065, 65.0, None),
        ("Imran Khan", "+91-98106-30412", 1, "HR-26EV-5518", "Kinetic Green Safar", "3w_auto", "LFP-60V", 0.048, 66.0, None),
        ("Sneha Kulkarni", "+91-98107-99021", 1, "HR-26EV-3381", "TVS iQube Fleet", "2w_scooter", "LFP-48V", 0.031, 74.0, None),
        ("Arjun Joshi", "+91-98108-72615", 1, "HR-26EV-6420", "Euler HiLoad EV", "3w_cargo", "NMC-72V", 0.064, 72.0, None),
        ("Neha Gupta", "+91-98109-44308", 2, "UP-16EV-1120", "Bounce Infinity E1", "2w_cargo", "LFP-48V", 0.033, 62.0, None),
        ("Suresh Raina", "+91-98110-55823", 2, "UP-16EV-4490", "Bajaj RE E-Tec", "3w_auto", "LFP-60V", 0.047, 68.0, None),
        ("Manoj Tiwari", "+91-98111-62109", 2, "UP-16EV-9021", "Mahindra Treo Auto", "3w_auto", "NMC-72V", 0.060, 74.0, None),
        ("Pooja Reddy", "+91-98112-33918", 3, "DL-3EV-8123", "Ather Rizta Fleet", "2w_scooter", "LFP-48V", 0.030, 76.0, None),
        ("Rahul Das", "+91-98113-29011", 3, "DL-3EV-5409", "Hero Vida V1 Pro", "2w_cargo", "LFP-60V", 0.037, 80.0, None),
        ("Farhan Ali", "+91-98114-77801", 3, "DL-3ER-9922", "Altigreen neEV High Deck", "3w_cargo", "NMC-72V", 0.066, 68.0, None),
        ("Kavita Rao", "+91-98115-41902", 4, "DL-8EV-2018", "Kinetic Zulu Cargo", "2w_cargo", "LFP-48V", 0.032, 70.0, None),
        ("Siddharth Jain", "+91-98116-83144", 4, "DL-8EV-6617", "Montra Electric Super Auto", "3w_auto", "LFP-60V", 0.049, 64.0, None),
    ]
    drivers = []
    vehicles = []
    for idx, (fname, phone, st_idx, reg, model, vtype, fmt, cons, nrange, uid) in enumerate(driver_specs, start=1):
        d = Driver(
            user_id=uid,
            driver_code=f"DRV-{idx:03d}",
            full_name=fname,
            phone=phone,
            home_station_id=stations[st_idx].id,
            status="active",
            avg_daily_km=round(rng.uniform(48, 92), 1),
            total_swaps=rng.randint(14, 142),
        )
        db.add(d)
        db.flush()
        v = Vehicle(
            driver_id=d.id,
            registration_no=reg,
            model_name=model,
            vehicle_type=vtype,
            battery_format=fmt,
            consumption_kwh_per_km=cons,
            nominal_range_km=nrange,
            is_primary=True,
        )
        db.add(v)
        db.flush()
        drivers.append(d)
        vehicles.append(v)

    # 5. Active Pending Swap Requests (12 ready for Smart Allocation)
    pending_specs = [
        (0, 0, 42.0, 20.0, 3),
        (1, 0, 46.0, 20.0, 2),
        (2, 0, 44.0, 20.0, 4),
        (3, 0, 28.0, 15.0, 1),
        (4, 1, 48.0, 20.0, 3),
        (5, 1, 36.0, 20.0, 2),
        (6, 1, 31.0, 15.0, 2),
        (7, 1, 52.0, 20.0, 4),
        (8, 2, 34.0, 20.0, 2),
        (9, 2, 40.0, 20.0, 3),
        (11, 3, 25.0, 20.0, 1),
        (13, 3, 45.0, 20.0, 3),
    ]
    for idx, (d_i, s_i, dist, res_pct, prio) in enumerate(pending_specs, start=1):
        d = drivers[d_i]
        v = vehicles[d_i]
        est = estimate_journey_energy(dist, v.consumption_kwh_per_km, res_pct)
        db.add(
            SwapRequest(
                request_code=f"REQ-{idx:04d}",
                driver_id=d.id,
                vehicle_id=v.id,
                station_id=stations[s_i].id,
                distance_km=dist,
                reserve_pct=res_pct,
                base_energy_kwh=est.base_energy_kwh,
                required_energy_kwh=est.required_energy_kwh,
                estimation_source=est.estimation_source,
                is_estimate=True,
                priority=prio,
                status="pending",
                notes="Synthetic pending dispatch request for Smart Allocation.",
                requested_at=now - timedelta(minutes=rng.randint(2, 45)),
            )
        )

    # 6. Historical completed allocations across last 7 days (real DB records for Analytics & History)
    hist_batch = uuid.uuid4()
    hist_count = 0
    for day_offset in range(6, 0, -1):
        swaps_today = rng.randint(4, 7)
        for j in range(swaps_today):
            d_i = (day_offset * 3 + j) % len(drivers)
            d = drivers[d_i]
            v = vehicles[d_i]
            st = stations[d_i % len(stations)]
            compat_bats = [b for b in batteries if b.battery_format == v.battery_format and not b.has_fault]
            if not compat_bats:
                continue
            bat = rng.choice(compat_bats)
            dist = round(rng.uniform(18, 48), 1)
            est = estimate_journey_energy(dist, v.consumption_kwh_per_km, 20.0)
            req_time = now - timedelta(days=day_offset, hours=rng.randint(1, 10))
            req = SwapRequest(
                request_code=f"REQ-H{day_offset}{j:02d}",
                driver_id=d.id,
                vehicle_id=v.id,
                station_id=st.id,
                distance_km=dist,
                reserve_pct=20.0,
                base_energy_kwh=est.base_energy_kwh,
                required_energy_kwh=est.required_energy_kwh,
                estimation_source="physics_formula",
                is_estimate=True,
                priority=rng.choice([1, 2, 3]),
                status="completed",
                requested_at=req_time,
            )
            db.add(req)
            db.flush()

            usable = max(bat.usable_capacity_kwh, est.required_energy_kwh + 0.35)
            surplus = round(usable - est.required_energy_kwh, 3)
            score_val = round(rng.uniform(760, 965), 1)
            alloc = Allocation(
                allocation_code=f"ALC-H{day_offset}{j:02d}",
                batch_id=hist_batch,
                request_id=req.id,
                battery_id=bat.id,
                station_id=st.id,
                status="completed",
                strategy=rng.choice(["balanced", "health_first", "energy_fit"]),
                algorithm="cp_sat",
                score=score_val,
                required_energy_kwh=est.required_energy_kwh,
                allocated_usable_kwh=round(usable, 3),
                energy_surplus_kwh=surplus,
                created_by_user_id=admin_user.id,
                created_at=req_time + timedelta(minutes=2),
                confirmed_at=req_time + timedelta(minutes=4),
                completed_at=req_time + timedelta(minutes=8),
            )
            db.add(alloc)
            db.flush()
            db.add(
                AllocationExplanation(
                    allocation_id=alloc.id,
                    summary=(
                        f"Historical completed swap: {bat.battery_code} assigned to {d.full_name} "
                        f"for {dist:.1f} km (+{surplus:.2f} kWh surplus). Score {score_val:.0f}/1000."
                    ),
                    eligibility_checks=[
                        {"gate": "compatibility", "label": "Vehicle Compatibility", "passed": True, "actual": bat.battery_format, "threshold": v.battery_format, "reason": "Matched pack format."},
                        {"gate": "energy", "label": "Minimum Usable Energy", "passed": True, "actual": f"{usable:.2f} kWh", "threshold": f">= {est.required_energy_kwh:.2f} kWh", "reason": f"Surplus +{surplus:.2f} kWh."},
                        {"gate": "health", "label": "State of Health (SOH)", "passed": True, "actual": f"{bat.soh_pct:.1f}%", "threshold": ">= 70.0%", "reason": "Exceeded floor."},
                    ],
                    score_breakdown={
                        "total_score": score_val,
                        "strategy": alloc.strategy,
                        "components": {"energy_fit": 88.0, "health": 86.0, "utilization": 79.0, "thermal": 92.0, "station": 100.0},
                        "excess_kwh": surplus,
                    },
                    energy_assessment={
                        "distance_km": dist,
                        "required_energy_kwh": est.required_energy_kwh,
                        "allocated_usable_kwh": round(usable, 3),
                        "energy_surplus_kwh": surplus,
                        "satisfied": True,
                    },
                    health_impact=f"Historical pack health at {bat.soh_pct:.1f}% SOH ({bat.cycle_count} cycles).",
                    alternatives_considered=[],
                    rejected_candidates=[],
                )
            )
            hist_count += 1

    # 7. Model version registry (honest baseline documentation)
    db.add_all(
        [
            ModelVersion(
                name="Physics Trip Energy Estimator",
                version="1.0.0",
                model_type="physics_formula",
                status="active",
                metrics={"formula": "distance_km * consumption_kwh_per_km * (1 + reserve_pct/100)", "default_reserve_pct": 20.0},
                notes="Active estimator. Ridge Regression calibrator activates only when >= 40 real measured trip rows beat baseline CV MAE.",
            ),
            ModelVersion(
                name="Global Allocation Optimizer",
                version="1.0.0",
                model_type="cp_sat",
                status="active",
                metrics={"solver": "Google OR-Tools CP-SAT", "time_limit_s": 5.0},
                notes="Integer linear assignment over strictly eligible (request, battery) pairs with greedy baseline benchmarking.",
            ),
        ]
    )

    # 8. One completed sample simulation run
    db.add(
        SimulationRun(
            name="Evening Peak Surge (+40% Demand)",
            description="Synthetic stress test simulating evening rush demand with 20% packs charging/offline.",
            parameters={
                "demand_multiplier": 1.4,
                "unavailable_battery_pct": 20.0,
                "soh_degradation_pct": 3.0,
                "energy_requirement_multiplier": 1.1,
                "strategy": "coverage_first",
                "min_soh_pct": 70.0,
                "allow_cross_station": True,
                "random_seed": 42,
            },
            status="created",
            created_by_user_id=admin_user.id,
        )
    )

    db.add(
        AuditLog(
            user_id=admin_user.id,
            action="SYSTEM_SEEDED",
            entity_type="system",
            entity_id="initial",
            payload={
                "stations": len(stations),
                "batteries": len(batteries),
                "drivers": len(drivers),
                "pending_requests": len(pending_specs),
                "historical_allocations": hist_count,
                "synthetic_data": True,
            },
        )
    )
    db.commit()

    return {
        "seeded": True,
        "stations": len(stations),
        "batteries": len(batteries),
        "drivers": len(drivers),
        "pending_requests": len(pending_specs),
        "historical_allocations": hist_count,
    }


if __name__ == "__main__":
    with SessionLocal() as session:
        result = seed_database(session)
        print(result)
