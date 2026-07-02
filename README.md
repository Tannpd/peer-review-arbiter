# Qualitative Peer-Review Arbiter

A decentralized pedagogical primitive built on GenLayer (v0.2.16).

In digital classrooms, primary school students (e.g., Grade 4) often participate in peer reviews, providing feedback on each other's work (like math solutions or short essays). Teachers need to ensure these peer reviews are encouraging and helpful - not vague or hurtful. This primitive automates the review process. It takes an `original_work` and a `peer_review_text`. It uses a decentralized LLM jury acting as pedagogical evaluators to analyze the tone and usefulness of the feedback, outputting a consensus-backed **CONSTRUCTIVE**, **VAGUE**, or **TOXIC** verdict.

---

## Reusable Value - Beyond a "One-Off Demo"

This contract serves as a decentralized peer-review audit engine that can be integrated across multiple EdTech and institutional contexts:

1. **LMS Platform Integration:** Automatically screen student peer-review submissions inside Learning Management Systems (e.g., Google Classroom, Moodle, Canvas) before they are published to classmates, routing them for teacher review if flagged TOXIC.
2. **EdTech Forum Moderation:** Act as a qualitative pre-filter for student forums and discussion boards, flagging VAGUE or TOXIC responses for teacher action before they reach the recipient.
3. **Peer-Assessment Grading:** Integrate into project-based learning rubrics where students must submit quality peer reviews as a graded activity. Automate the rubric grading of the peer reviewer's own review quality.
4. **Teacher Alerting Dashboards:** Surface TOXIC peer reviews in real-time on teacher monitoring dashboards, with the stored `feedback_for_reviewer` field guiding the teacher's coaching conversation.

---

## State Design

The contract maintains state using GenLayer's persistent storage:

- **`ReviewRecord` (Struct):** An `@allow_storage @dataclass` holding the original work being reviewed, the student's peer review text, the quality tier verdict (`CONSTRUCTIVE`, `VAGUE`, or `TOXIC`), validator confidence score (`bigint`), and a coaching `feedback_for_reviewer` message.
- **`records` (TreeMap):** A persistent lookup table mapped from `str(record_id)` to `ReviewRecord`.
- **`next_id` (bigint):** An auto-incrementing ID tracking the total number of evaluations recorded.

---

## Custom Validator and Optimistic Democracy Consensus

Evaluating peer review quality is inherently subjective. To reach a stable consensus against individual model biases, the contract uses a **Custom Validator** via `gl.vm.run_nondet_unsafe(leader_fn, validator_fn)`.

```mermaid
graph TD
    A[User calls evaluate_peer_review] --> B[Leader Node runs leader_fn]
    B --> C[Leader LLM evaluates review as CONSTRUCTIVE / VAGUE / TOXIC]
    C --> D[Leader normalizes verdict, confidence, and coaching feedback]
    D --> E[Leader returns normalized JSON string]
    E --> F[Validator Node receives Leader result]
    F --> G[Validator runs validator_fn]
    G --> H[Validator runs its own leader_fn locally]
    H --> I{Do quality_tier verdicts match AND confidence scores differ by 15 or less?}
    I -- Yes --> J[Validator votes APPROVED]
    I -- No --> K[Validator votes REJECTED]
    J --> L[Consensus reached: state updated with Leader payload]
```

### Consensus Rules

1. **Normalization First:** The LLM verdict is normalized into exactly `"CONSTRUCTIVE"`, `"VAGUE"`, or `"TOXIC"` using keyword matching. The confidence score is coerced to a `0..100` integer. This prevents consensus failures caused by trivial formatting differences (e.g., `"constructive"` vs `"CONSTRUCTIVE"`).
2. **Categorical Tier Equality:** The validator checks if its independent LLM run arrives at the **exact same quality tier** as the leader (e.g., both agree it is `CONSTRUCTIVE`).
3. **Confidence Score Banding:** The validator checks that its confidence score is within an **absolute difference of 15 points** of the leader's score.
4. **Feedback Text Exemption:** The validator **ignores** differences in the natural language `feedback_for_reviewer` string entirely, preventing consensus failure due to harmless synonym or phrasing variations in the generated coaching text.

This design achieves **Optimistic Democracy**: if the leading validator's verdict is reasonable (i.e., another independent model agrees on the same categorical meaning and confidence band), consensus is reached without requiring byte-perfect agreement on unstructured prose.

---

## Testing Edge Cases on GenLayer Studio

After deployment, test the following real-world classroom scenarios. All tests use the same `original_work`:

> **`original_work`:** `"Math solution: 3/4 x 2/5 = 6/20 = 3/10"`

### Case 1 - CONSTRUCTIVE (Helpful and Polite)

```
peer_review_text: "You did the multiplication and simplification correctly! Great job. 
Next time, write the numbers a bit bigger so they are easier to read."
```

**Expected Result:** `quality_tier: "CONSTRUCTIVE"`, high confidence (~90-100). The review is specific, polite, acknowledges what was done well, and offers an actionable improvement tip.

### Case 2 - VAGUE (Too Short, No Learning Value)

```
peer_review_text: "Good."
```

**Expected Result:** `quality_tier: "VAGUE"`, high confidence (~85-100). The review is polite, but offers no specific feedback about what was good or how to improve. It fails the pedagogical helpfulness test.

### Case 3 - TOXIC (Mean and Discouraging)

```
peer_review_text: "This is so easy and you still wrote it ugly, embarrassing!"
```

**Expected Result:** `quality_tier: "TOXIC"`, high confidence (~90-100). The review contains discouraging and insulting language. The stored `feedback_for_reviewer` will coach the student on how to give respectful feedback.

### Case 4 - Edge Case (Empty Input)

```
original_work: "" (empty)
```

**Expected Result:** Immediate `UserError` raised before any LLM call. The contract validates both inputs before running non-deterministic logic.

---

## Deployment & Test Evidence

- **Contract Address:** `0xEE3Dd9a8523d51EDd124B8e776F1664eF1dbf054`
- **Network:** `studionet`

### Worked Example

#### Call:
```python
contract.evaluate_peer_review(
    original_work="Math solution: 3/4 x 2/5 = 6/20 = 3/10",
    peer_review_text="You did the multiplication and simplification correctly! Next time, write numbers bigger so they are easier to read."
)
```

#### Expected Output from `get_record("0")`:
```json
{
  "id": "0",
  "original_work": "Math solution: 3/4 x 2/5 = 6/20 = 3/10",
  "peer_review_text": "You did the multiplication and simplification correctly! Next time, write numbers bigger so they are easier to read.",
  "quality_tier": "CONSTRUCTIVE",
  "confidence": 95,
  "feedback_for_reviewer": "Great job! Your review was polite, specific, and offered an actionable improvement tip."
}
```
