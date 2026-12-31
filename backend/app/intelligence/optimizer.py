"""Global battery allocation optimizer using Google OR-Tools CP-SAT + Greedy baseline.

Hard constraints enforced strictly:
1. Only eligible (request, battery) pairs are added as decision variables.
2. Each driver request receives AT MOST one battery (unassigned allowed).
3. Each battery is assigned AT MOST once.
"""

from dataclasses import dataclass
from datetime import datetime
import time
from typing import Any, Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

from app.intelligence.eligibility import (
    BatterySnapshot,
    EligibilityConfig,
    EligibilityResult,
    RequestSnapshot,
    evaluate_eligibility,
)
from app.intelligence.scoring import ScoreBreakdown, score_candidate

# Large bonus guarantees maximizing assigned requests before optimizing secondary score quality
ASSIGNMENT_BONUS = 10000


@dataclass
class AssignmentDecision:
    request: RequestSnapshot
    battery: Optional[BatterySnapshot]
    score: Optional[ScoreBreakdown]
    eligibility_map: Dict[str, EligibilityResult]
    eligible_alternatives: List[Tuple[BatterySnapshot, ScoreBreakdown]]
    unassigned_reason: Optional[str] = None


@dataclass
class AlgorithmRunResult:
    algorithm: str
    solver_status: str
    runtime_ms: float
    decisions: List[AssignmentDecision]
    metrics: Dict[str, Any]


def build_candidate_matrix(
    requests: List[RequestSnapshot],
    batteries: List[BatterySnapshot],
    config: EligibilityConfig,
    strategy: str = "balanced",
    now: Optional[datetime] = None,
) -> Tuple[
    Dict[str, Dict[str, EligibilityResult]],
    Dict[Tuple[str, str], ScoreBreakdown],
]:
    max_cycles = max((b.cycle_count for b in batteries), default=600)
    eligibility_by_req: Dict[str, Dict[str, EligibilityResult]] = {r.id: {} for r in requests}
    scores: Dict[Tuple[str, str], ScoreBreakdown] = {}

    for req in requests:
        for bat in batteries:
            elig = evaluate_eligibility(req, bat, config, now=now)
            eligibility_by_req[req.id][bat.id] = elig
            if elig.eligible:
                scores[(req.id, bat.id)] = score_candidate(
                    req, bat, strategy=strategy, max_fleet_cycles=max_cycles
                )
    return eligibility_by_req, scores


def _summarize_metrics(
    algorithm: str,
    solver_status: str,
    runtime_ms: float,
    decisions: List[AssignmentDecision],
) -> Dict[str, Any]:
    total = len(decisions)
    assigned = [d for d in decisions if d.battery is not None and d.score is not None]
    unassigned_count = total - len(assigned)
    success_rate = (len(assigned) / total * 100.0) if total > 0 else 0.0
    total_score = sum(d.score.total_score for d in assigned if d.score)
    avg_score = (total_score / len(assigned)) if assigned else 0.0
    avg_soc = (sum(d.battery.soc_pct for d in assigned if d.battery) / len(assigned)) if assigned else 0.0
    avg_soh = (sum(d.battery.soh_pct for d in assigned if d.battery) / len(assigned)) if assigned else 0.0
    total_excess = sum(d.score.excess_kwh for d in assigned if d.score)
    avg_excess = (total_excess / len(assigned)) if assigned else 0.0

    return {
        "algorithm": algorithm,
        "solver_status": solver_status,
        "runtime_ms": round(runtime_ms, 2),
        "total_requests": total,
        "assigned_count": len(assigned),
        "unassigned_count": unassigned_count,
        "success_rate_pct": round(success_rate, 1),
        "total_score": round(total_score, 1),
        "avg_score": round(avg_score, 1),
        "avg_soc_pct": round(avg_soc, 1),
        "avg_soh_pct": round(avg_soh, 1),
        "total_excess_kwh": round(total_excess, 3),
        "avg_excess_kwh": round(avg_excess, 3),
    }


def _build_unassigned_reason(req: RequestSnapshot, elig_map: Dict[str, EligibilityResult]) -> str:
    eligible_count = sum(1 for e in elig_map.values() if e.eligible)
    if eligible_count > 0:
        return (
            f"All {eligible_count} eligible battery(s) for {req.request_code} were globally assigned "
            f"to higher-priority or tighter-fit requests under fleet capacity constraints."
        )
    if not elig_map:
        return "No batteries exist in the evaluated pool."
    # Tally most frequent gate failures
    gate_counts: Dict[str, int] = {}
    for res in elig_map.values():
        for g in res.failed_gates:
            gate_counts[g.label] = gate_counts.get(g.label, 0) + 1
    top = sorted(gate_counts.items(), key=lambda x: x[1], reverse=True)[:3]
    summary = ", ".join(f"{name} ({cnt})" for name, cnt in top)
    return f"Zero eligible batteries found among {len(elig_map)} evaluated pack(s). Top blockers: {summary}."


def solve_cp_sat(
    requests: List[RequestSnapshot],
    batteries: List[BatterySnapshot],
    eligibility_by_req: Dict[str, Dict[str, EligibilityResult]],
    scores: Dict[Tuple[str, str], ScoreBreakdown],
    time_limit_seconds: float = 5.0,
) -> AlgorithmRunResult:
    t0 = time.perf_counter()
    bat_map = {b.id: b for b in batteries}

    if not requests or not batteries:
        runtime_ms = (time.perf_counter() - t0) * 1000.0
        decisions = [
            AssignmentDecision(
                request=r,
                battery=None,
                score=None,
                eligibility_map=eligibility_by_req.get(r.id, {}),
                eligible_alternatives=[],
                unassigned_reason=_build_unassigned_reason(r, eligibility_by_req.get(r.id, {})),
            )
            for r in requests
        ]
        return AlgorithmRunResult(
            algorithm="cp_sat",
            solver_status="OPTIMAL" if not requests or not scores else "EMPTY",
            runtime_ms=runtime_ms,
            decisions=decisions,
            metrics=_summarize_metrics("cp_sat", "OPTIMAL", runtime_ms, decisions),
        )

    model = cp_model.CpModel()
    x: Dict[Tuple[str, str], cp_model.IntVar] = {}

    for (req_id, bat_id) in scores:
        x[(req_id, bat_id)] = model.NewBoolVar(f"x_{req_id}_{bat_id}")

    # Each request receives at most one battery
    for req in requests:
        vars_for_req = [x[(req.id, b.id)] for b in batteries if (req.id, b.id) in x]
        if vars_for_req:
            model.Add(sum(vars_for_req) <= 1)

    # Each battery is assigned at most once
    for bat in batteries:
        vars_for_bat = [x[(r.id, bat.id)] for r in requests if (r.id, bat.id) in x]
        if vars_for_bat:
            model.Add(sum(vars_for_bat) <= 1)

    # Objective: maximize total assignments first, then composite suitability score
    req_map = {r.id: r for r in requests}
    objective_terms = []
    for (req_id, bat_id), var in x.items():
        sc = scores[(req_id, bat_id)].total_score
        prio_weight = (req_map[req_id].priority - 1) * 20
        objective_terms.append((ASSIGNMENT_BONUS + prio_weight + sc) * var)

    if objective_terms:
        model.Maximize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = max(0.5, float(time_limit_seconds))
    solver.parameters.num_search_workers = 4
    status_code = solver.Solve(model)
    status_name = solver.StatusName(status_code)

    chosen: Dict[str, str] = {}
    if status_code in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for (req_id, bat_id), var in x.items():
            if solver.Value(var) == 1:
                chosen[req_id] = bat_id

    decisions: List[AssignmentDecision] = []
    for req in requests:
        elig_map = eligibility_by_req[req.id]
        alts = [
            (bat_map[b_id], scores[(req.id, b_id)])
            for b_id in elig_map
            if (req.id, b_id) in scores and b_id != chosen.get(req.id)
        ]
        alts.sort(key=lambda pair: pair[1].total_score, reverse=True)

        if req.id in chosen:
            bat = bat_map[chosen[req.id]]
            sc = scores[(req.id, bat.id)]
            decisions.append(
                AssignmentDecision(
                    request=req,
                    battery=bat,
                    score=sc,
                    eligibility_map=elig_map,
                    eligible_alternatives=alts,
                )
            )
        else:
            decisions.append(
                AssignmentDecision(
                    request=req,
                    battery=None,
                    score=None,
                    eligibility_map=elig_map,
                    eligible_alternatives=alts,
                    unassigned_reason=_build_unassigned_reason(req, elig_map),
                )
            )

    runtime_ms = (time.perf_counter() - t0) * 1000.0
    metrics = _summarize_metrics("cp_sat", status_name, runtime_ms, decisions)
    return AlgorithmRunResult(
        algorithm="cp_sat",
        solver_status=status_name,
        runtime_ms=runtime_ms,
        decisions=decisions,
        metrics=metrics,
    )


def solve_greedy(
    requests: List[RequestSnapshot],
    batteries: List[BatterySnapshot],
    eligibility_by_req: Dict[str, Dict[str, EligibilityResult]],
    scores: Dict[Tuple[str, str], ScoreBreakdown],
) -> AlgorithmRunResult:
    """Baseline greedy allocator: processes requests sequentially (FIFO/highest demand first)
    picking the highest-SOC / highest-score available eligible battery without global lookahead.
    """
    t0 = time.perf_counter()
    bat_map = {b.id: b for b in batteries}
    used_batteries = set()

    # Deliberately naive ordering: process requests by priority/arrival order without global matching
    ordered_requests = list(requests)
    chosen: Dict[str, str] = {}

    for req in ordered_requests:
        candidates = [
            (bat_map[b.id], scores[(req.id, b.id)])
            for b in batteries
            if b.id not in used_batteries and (req.id, b.id) in scores
        ]
        # Simple greedy rule: pick highest SOC available battery (classic naive dispatch)
        candidates.sort(key=lambda pair: (pair[0].soc_pct, pair[1].total_score), reverse=True)
        if candidates:
            best_bat = candidates[0][0]
            chosen[req.id] = best_bat.id
            used_batteries.add(best_bat.id)

    decisions: List[AssignmentDecision] = []
    for req in requests:
        elig_map = eligibility_by_req[req.id]
        alts = [
            (bat_map[b_id], scores[(req.id, b_id)])
            for b_id in elig_map
            if (req.id, b_id) in scores and b_id != chosen.get(req.id)
        ]
        alts.sort(key=lambda pair: pair[1].total_score, reverse=True)
        if req.id in chosen:
            bat = bat_map[chosen[req.id]]
            decisions.append(
                AssignmentDecision(
                    request=req,
                    battery=bat,
                    score=scores[(req.id, bat.id)],
                    eligibility_map=elig_map,
                    eligible_alternatives=alts,
                )
            )
        else:
            decisions.append(
                AssignmentDecision(
                    request=req,
                    battery=None,
                    score=None,
                    eligibility_map=elig_map,
                    eligible_alternatives=alts,
                    unassigned_reason=_build_unassigned_reason(req, elig_map),
                )
            )

    runtime_ms = (time.perf_counter() - t0) * 1000.0
    metrics = _summarize_metrics("greedy_baseline", "HEURISTIC", runtime_ms, decisions)
    return AlgorithmRunResult(
        algorithm="greedy_baseline",
        solver_status="HEURISTIC",
        runtime_ms=runtime_ms,
        decisions=decisions,
        metrics=metrics,
    )


def optimize_allocations(
    requests: List[RequestSnapshot],
    batteries: List[BatterySnapshot],
    config: EligibilityConfig,
    strategy: str = "balanced",
    time_limit_seconds: float = 5.0,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    elig_matrix, scores = build_candidate_matrix(requests, batteries, config, strategy=strategy, now=now)
    cp_result = solve_cp_sat(requests, batteries, elig_matrix, scores, time_limit_seconds=time_limit_seconds)
    greedy_result = solve_greedy(requests, batteries, elig_matrix, scores)

    delta = {
        "assigned_diff": cp_result.metrics["assigned_count"] - greedy_result.metrics["assigned_count"],
        "success_rate_diff_pct": round(
            cp_result.metrics["success_rate_pct"] - greedy_result.metrics["success_rate_pct"], 1
        ),
        "avg_score_diff": round(cp_result.metrics["avg_score"] - greedy_result.metrics["avg_score"], 1),
        "avg_soh_diff_pct": round(cp_result.metrics["avg_soh_pct"] - greedy_result.metrics["avg_soh_pct"], 1),
        "excess_kwh_saved": round(
            greedy_result.metrics["total_excess_kwh"] - cp_result.metrics["total_excess_kwh"], 3
        ),
    }

    return {
        "cp_sat": cp_result,
        "greedy": greedy_result,
        "comparison_delta": delta,
        "eligibility_matrix": elig_matrix,
        "scores": scores,
    }
