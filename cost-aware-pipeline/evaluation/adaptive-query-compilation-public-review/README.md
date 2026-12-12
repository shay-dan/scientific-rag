# Adaptive query compilation research candidate

Source checkpoint `ed7f3d0613fb38eb315652de41144361041d427c`. The exact
deterministic [compiler](../../scripts/planning_mining/stage2b_compiler.py)
and [concept and native-response gates](../../scripts/planning_mining/stage2b_concept_aware.py)
are available for static review. They validate source-local required groups,
bounded optional constraints, controlled terminology and source-specific
syntax. The gate records native acceptance and only supports a bounded
optional relaxation after a clean eligible result. The following exact
policy excerpt from the adaptive pilot acts after the native gate. It
operates on predeclared repair references.

```python
LIMIT = 5

def select_repair(step: dict, accepted_total: int) -> tuple[str | None, str]:
    if accepted_total >= LIMIT:
        return None, "full_native_page"
    signal = "clean_zero" if accepted_total == 0 else "low_native_yield"
    if step["remove_optional"]:
        return step["remove_optional"], signal + "_optional_filter"
    return step["terminology"], signal + "_terminology"
```

Six development questions and seven source-local steps were compared under
one interleaved pilot. The fixed two-search and adaptive arms had the same
14-slot ceiling and shared the concept-aware first queries. The pilot
recorded 22 physical searches and 35 HTTP attempts, without retries.
Adaptive used 9 attributed searches and 14 attributed HTTP attempts against
14 and 24 for fixed two-search. It produced 35 question–paper pairs against
43. The strict per-question efficiency criterion failed because two
fixed-only pairs on one question already had direct silver grades and
there was no adaptive-only pair for that question. Of 65 pooled pairs, 46
matched prior reference assessments and 19 remained pending. The aggregate
difference in relevant or direct counts ranged from −10 to +1 under the
known grades and unresolved exclusive pairs.

Both schedules shared responses where appropriate. Differences include
the choice of second expression and the decision to stop. Traffic and
timings came from an interleaved run and do not measure isolated arm latency
or scientific accuracy. These development questions and silver relevance
grades do not establish generalization or independently validated scientific
support. Keep this policy in research review.

The campaign transport, private question-specific manifests and expressions,
raw provider responses, per-question outputs and annotation identities
remain in the restricted archive. The available core and exact policy
excerpt support inspection of the deterministic method independently of the
private pilot, whose aggregate outcomes can be read here. This export did
not run tests or evaluations and does not change maintained runtime behavior.
