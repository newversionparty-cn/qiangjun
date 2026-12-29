"""Qiangjun's offline planner. The host owns authorization, workers and evidence."""
import json
import sys

MODULES = ("swarm-it", "zerg-it", "red-team", "acceptance")
FIELDS = {"intent", "parts", "decision", "metric", "claim", "risk", "workers"}


def clean(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected nonempty text")
    return value.strip()


def labels(values):
    if not isinstance(values, list):
        raise ValueError("expected a list")
    return [clean(x) for x in values]


def step(name, strategy, when, jobs):
    return dict(module=name, strategy=strategy, when=when,
                jobs=[dict(focus=focus, brief=brief) for focus, brief in jobs])


def swarm_it(parts, workers):
    """One deliverable, complementary work. Only the lead integrates."""
    return step("swarm-it", "parallel" if workers >= 2 else "serial", "inputs-ready",
                [(part, "Own only this part. Return the output, checks and unresolved dependencies.")
                 for part in parts])


def zerg_it(decision, metric, workers):
    """Two approaches to the same decision, with a single comparison rule."""
    mode = "parallel" if workers >= 2 else "isolated-sequence" if workers else "serial"
    rule = " Use the frozen inputs and constraints. Report evidence for: " + metric
    return step("zerg-it", mode, "common-test-ready", [
        (decision, "Produce a complete baseline-oriented solution." + rule),
        (decision, "Derive an alternative from first principles without seeing A." + rule)])


def red_team(claim, workers):
    return step("red-team", "independent" if workers else "self-check", "before-commitment",
                [(claim, "Read only. Test the strongest falsifier against source evidence. "
                  "Report a counterexample, surviving bounds or missing evidence.")])


def acceptance(workers):
    return step("acceptance", "independent" if workers else "self-check", "final-version",
                [("final artifact", "Read only. Check the pinned final version against every "
                  "original criterion. Return reproducible evidence per criterion.")])


def plan(facts):
    """Order phases. A strategy describes requested resources, never work performed."""
    if not isinstance(facts, dict) or set(facts) - FIELDS:
        raise ValueError("unknown field or non-object input")
    intent = facts.get("intent", "auto")
    if intent not in ("auto", "explain", "stop", *MODULES):
        raise ValueError("unknown intent")
    workers, risk = facts.get("workers", 0), facts.get("risk", False)
    if type(workers) is not int or workers < 0 or type(risk) is not bool:
        raise ValueError("workers must be a nonnegative integer and risk a boolean")
    parts = list(dict.fromkeys(labels(facts.get("parts", []))))
    decision, metric, claim = [clean(facts[k]) if k in facts else None
                               for k in ("decision", "metric", "claim")]
    steps, gaps = [], []
    result = dict(intent=intent, steps=steps, gaps=gaps)
    if intent in ("stop", "explain"):
        return result
    auto = intent == "auto"
    if intent == "red-team" or (auto and (claim or risk)):
        steps.append(red_team(claim or "highest-impact assumption", workers))
    if intent == "swarm-it" or (auto and len(parts) > 1):
        if len(parts) < 2:
            gaps.append("swarm-it needs two distinct independent outputs")
        else:
            steps.append(swarm_it(parts, workers))
    if intent == "zerg-it" or (auto and decision):
        if not (decision and metric):
            gaps.append("zerg-it needs a decision and a common test")
        else:
            steps.append(zerg_it(decision, metric, workers))
    if not gaps and (intent == "acceptance" or (auto and (risk or len(parts) > 1 or decision))):
        steps.append(acceptance(workers))
    return result


def verdict(report):
    """Check a host-supplied review record. The host verifies provenance separately."""
    try:
        if not isinstance(report, dict):
            return "BLOCKED"
        authors = {x.casefold() for x in labels(report["authors"])}
        reviewer = clean(report["reviewer"]).casefold()
        if not authors or reviewer in authors or clean(report["version"]) != clean(report["checked"]):
            return "BLOCKED"
        criteria, results = labels(report["criteria"]), report["results"]
        if not criteria or len(set(criteria)) != len(criteria) or not isinstance(results, dict):
            return "BLOCKED"
        if set(results) != set(criteria):
            return "BLOCKED"
        for result in results.values():
            if not isinstance(result, dict) or type(result.get("ok")) is not bool:
                return "BLOCKED"
            clean(result["evidence"])
        return "PASS" if all(item["ok"] for item in results.values()) else "FAIL"
    except (KeyError, ValueError):
        return "BLOCKED"


def run(facts, invoke):
    """Call the trusted host adapter once per phase. No retries or external publication."""
    route = plan(facts)
    history = []
    if not route["steps"] and not route["gaps"]:
        return dict(status="direct" if route["intent"] == "auto" else route["intent"],
                    history=history)
    for packet in route["steps"]:
        name, strategy = packet["module"], packet["strategy"]
        reply = invoke(name, packet)
        history.append(dict(module=name, reply=reply))
        if not isinstance(reply, dict):
            return dict(status="blocked", history=history)
        status = reply.get("status")
        if status != "done":
            return dict(status=status if status in ("revise", "blocked", "stop") else "blocked",
                        history=history)
        if name == "acceptance":
            check = verdict(reply.get("report"))
            if strategy != "independent" or check != "PASS":
                return dict(status="revise" if check == "FAIL" else "blocked", history=history)
        elif not isinstance(reply.get("evidence"), str) or not reply["evidence"].strip():
            return dict(status="blocked", history=history)
    if route["gaps"]:
        return dict(status="blocked", history=history, gaps=route["gaps"])
    return dict(status="done", history=history)


def main():
    try:
        if sys.argv[1:] not in ([], ["check"]):
            raise ValueError("usage: dispatch.py [check] < input.json")
        data = json.load(sys.stdin)
        if sys.argv[1:]:
            status = verdict(data)
            print(status)
            return 0 if status == "PASS" else 1
        result = plan(data)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result["gaps"] else 0
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
