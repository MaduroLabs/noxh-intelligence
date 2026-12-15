# STATE MACHINES — NOXH Intelligence

**Phiên bản:** 0.2
**Trạng thái:** Domain Baseline — Reviewed & Accepted
**Căn cứ:** Domain Model và Architecture Baseline

## 1. Quy ước chung

Mỗi state machine là một chiều trạng thái riêng. Không dùng một enum tổng hợp để thay thế đồng thời trạng thái nghiệp vụ, xác minh, thực thi và truy cập nguồn.

Các node trong diagram được phân loại như sau: state persisted phải thuộc controlled vocabulary của `DATA_DICTIONARY.md`; nhãn sau dấu `:` là transition action/event, không tự tạo thêm persisted state. Các bước như probe, heartbeat, approval, retry, review-task creation, extension và reprocess được ghi vào audit/history hoặc state của entity chuyên trách.

Mọi transition phải ghi:

- precondition và expected version/fencing token;
- actor: user, reviewer, scheduler, worker, adapter hoặc policy engine;
- policy/rule version và evidence/provenance liên quan;
- side effect: domain mutation, outbox intent, next stage, notification hoặc review task;
- audit log với before/after/reason/correlation ID;
- failure behavior: reject, retry, pause, DLQ, review hoặc giữ state cũ.

`unknown`, `missing`, `conflicting`, `unavailable` và `not_applicable` là các giá trị có nghĩa khác nhau; không thay bằng `0`, chuỗi rỗng hoặc `false`.

## 2. Source qualification và activation

### 2.1. Qualification decision state

```mermaid
stateDiagram-v2
    [*] --> candidate
    candidate --> assessing: qualify requested
    assessing --> approved: access/terms checks pass
    assessing --> needs_review: access/terms/conflict needs decision
    assessing --> rejected: blocked or insufficient basis
    needs_review --> assessing: new evidence/requalification
    rejected --> assessing: requalification requested
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| candidate→assessing | Source candidate có locator/issuer tối thiểu | Source Discovery/Admin + qualification policy | Tạo Qualification; probe/terms là action và field riêng | Audit; thiếu locator giữ candidate |
| assessing→approved | Access, terms, rights và scope đạt policy | Authorized reviewer/policy | Ghi qualification + policy version | Không đồng nghĩa source đã active |
| assessing→needs_review | Probe/terms/conflict chưa đủ chắc chắn | Reviewer/risk policy | ReviewTask hoặc exception record | Không approved tự động |
| assessing→rejected | Bị block hoặc thiếu căn cứ | Authorized reviewer/policy | Ghi rejection | Có thể requalify sau |
| needs_review/rejected→assessing | Có bằng chứng/requalification mới | Admin/policy | Tạo qualification attempt mới | Giữ lịch sử cũ |

### 2.2. Source lifecycle state

`source.lifecycle_state` dùng `candidate`, `assessing`, `active`, `paused`, `rejected`, `retired`. `approved`, `access_checked` và `terms_checked` không phải source lifecycle state; chúng là decision/action hoặc field của Qualification/Policy.

```mermaid
stateDiagram-v2
    [*] --> candidate
    candidate --> assessing: qualification started
    assessing --> active: approved qualification + activation command
    active --> paused: pause action
    paused --> active: resume + recheck action
    active --> rejected: policy revoked
    paused --> retired: retire action
    active --> retired: retire action
    rejected --> assessing: requalification action
```

## 3. Collection Job

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> queued: durable intent committed
    queued --> claimed: worker claim + lease
    claimed --> running: start before deadline
    running --> completed: all item dispositions durable
    running --> partial: coverage gap/retry pending
    running --> retry_waiting: transient failure
    retry_waiting --> queued: backoff elapsed
    running --> cancelled: valid cancel before next side effect
    running --> dead_letter: retry policy exhausted
    claimed --> retry_waiting: lease/worker failure
    completed --> [*]
    partial --> [*]
    cancelled --> [*]
    dead_letter --> [*]
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| requested→queued | `logical_job` idempotency key chưa tồn tại terminal | Scheduler + Outbox | Tạo queue intent | Duplicate là no-op |
| queued→claimed | Lease CAS/fencing thành công | Worker | Tạo Execution/Lease | CAS fail retry claim |
| claimed→running | Owner token hợp lệ, source policy active | Worker | Ghi run start/heartbeat | Stale token reject |
| running→completed | Mọi enumerated item có disposition; không còn gap trái phép | Worker | Advance collection checkpoint, emit completion | Item fail phải có retry/DLQ/review |
| running→partial | Còn retry/review hoặc budget exhausted | Worker/policy | Giữ checkpoint coverage state | Không gắn success giả |
| running→retry_waiting | Lỗi transient/rate/timeout | Retry policy | next_attempt_at/backoff | Attempts/cost audit |
| running→cancelled | Cancel command hợp lệ và boundary cho phép | Admin/user policy | Stop future work, preserve committed work | Không rollback external side effect |
| running→dead_letter | Retry exhausted/permanent error | Job policy | DLQ + review/repair item | Không tự bỏ item |

## 4. Processing Stage

```mermaid
stateDiagram-v2
    [*] --> blocked
    blocked --> ready: readiness conditions satisfied
    ready --> running: worker claim
    running --> succeeded: output + audit/outbox commit
    running --> failed_retryable: transient failure
    running --> needs_review: risk/conflict/insufficient evidence
    running --> blocked: prerequisite missing
    failed_retryable --> ready: retry allowed
    needs_review --> ready: correction/reprocess requested
    running --> dead_letter: terminal/policy failure
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| blocked→ready | Parser/normalized input, source permission, budget và policy đã sẵn sàng | Orchestrator | StageTransition ready + outbox | Thiếu input giữ blocked |
| ready→running | Lease/fencing valid; execution key unique | Worker | Attempt/metadata/cost record | Duplicate execution no-op |
| running→succeeded | Schema/provenance validation đạt | Worker + stage policy | Output, audit, next outbox intent | Commit fail retry/reconcile |
| running→failed_retryable | Transient error, chưa vượt budget | Retry policy | Retry intent/backoff | Không đổi canonical |
| running→needs_review | Conflict/risk/uncertain/invalid official claim | Verification policy | ReviewTask từ v0.2; v0.1 dùng exception/reconciliation, giữ unverified | Audit reason/evidence |
| running→blocked | Dependency chưa ready hoặc source unavailable | Orchestrator | Wait/recheck signal | Không chạy AI sớm |
| running→dead_letter | Policy/security/permanent failure | Worker policy | DLQ + alert | Không retry mù |

AI stage chỉ có thể `ready` khi parsing/normalization cần thiết đã tạo input version và Evidence anchor; raw-only inference phải được đánh dấu riêng, không được coi là canonical extraction.

## 5. Execution và Lease

```mermaid
stateDiagram-v2
    [*] --> unclaimed
    unclaimed --> leased: claim CAS + fencing token
    leased --> running: start
    running --> completed: terminal commit with token
    running --> timed_out: deadline exceeded
    leased --> expired: no heartbeat before expiry
    running --> expired: lease expires or renewal rejected
    expired --> stale: old worker writes/heartbeats
    expired --> leased: new worker claim token+1
    running --> cancelled: cancellation accepted
    completed --> [*]
    timed_out --> [*]
    cancelled --> [*]
    stale --> [*]
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| unclaimed→leased | Job eligible, compare-and-set state/version | Worker claim | Lease owner, expiry, fencing token++ | Claim conflict retry |
| leased→running | Owner/token valid | Worker | Start time, external attempt ref | Token mismatch → stale |
| running→running | owner+lease_id+token match, deadline policy allows | Worker heartbeat/renewal action | Extend expiry, audit heartbeat | Rejected heartbeat không được revive |
| running→completed | Side effect/transaction ghi expected token | Worker | Stage result/checkpoint/canonical as allowed | Commit fail retry/reconcile |
| running→timed_out | deadline/budget exceeded | Watchdog/worker policy | Revoke lease, retry/DLQ policy | External delivery có thể uncertain |
| leased/running→expired | heartbeat missing/renewal rejected | Watchdog | Mark lease expired; new claim allowed | Old worker không còn quyền |
| old worker→stale | fencing token cũ gửi write | Storage/domain gate | Reject write; create reconciliation if needed | Audit stale owner/token |
| running→cancelled | Cancellation accepted at safe boundary | Admin/job policy | Stop future stage; retain committed results | No rollback external call |

`unclaimed`, `leased`, `running`, `completed`, `timed_out`, `cancelled`, `expired`, `stale` là `execution_state`. Lease child lưu `lease_state` độc lập (`active`, `expired`, `released`, `revoked`, `stale`); heartbeat/renewal, release và revoke là action cập nhật lease/audit, không phải persisted state của Execution. `leased` trong diagram tương ứng lease active, không gộp hai enum.

## 6. Source access và content availability

### 6.1 Access state

```mermaid
stateDiagram-v2
    [*] --> unknown
    unknown --> accessible: probe success
    unknown --> access_limited: partial capability
    unknown --> permission_lost: 401/403/expired grant
    accessible --> access_limited: quota/field limitation
    accessible --> permission_lost: permission revoked
    accessible --> fetch_error: transient error
    access_limited --> accessible: capability restored
    permission_lost --> unknown: reauthorization check
    fetch_error --> accessible: retry success
    fetch_error --> unavailable: repeated failure threshold
    unavailable --> unknown: scheduled recheck
```

### 6.2 Content availability state

```mermaid
stateDiagram-v2
    [*] --> not_observed
    not_observed --> observed
    observed --> changed: new raw/normalized hash
    observed --> unchanged: same content signature
    observed --> unavailable_or_deleted: cannot access, no deletion proof
    unavailable_or_deleted --> observed: fetch/access restored
    unavailable_or_deleted --> deleted_confirmed: source-specific deletion proof
    changed --> observed
    unchanged --> observed
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| unknown→accessible | Probe within permission/scope succeeds | Adapter/worker | Update capability/last success | Evidence of probe |
| accessible→permission_lost | Source returns permission signal or grant expiry | Adapter + source policy | Pause affected lane, no bypass | Token redacted, audit |
| accessible→fetch_error | Timeout/DNS/5xx without deletion proof | Worker | Retry/backoff, preserve checkpoint | Not deleted |
| observed→changed | Raw/normalized signature differs | Collection/normalization | New ContentVersion/Observation, change event | Old version retained |
| observed→unavailable_or_deleted | Access failure or source no longer returns item | Adapter policy | Mark uncertain; alert/recheck | Repeated failure alone never proves deletion |
| unavailable_or_deleted→deleted_confirmed | Source mechanism gives suitable deletion/expiry evidence | Source policy/reviewer | Content state confirmed; retention policy | Evidence required; otherwise remain uncertain |

## 7. Project identity lifecycle

```mermaid
stateDiagram-v2
    [*] --> candidate
    candidate --> pending_resolution: proposal created
    pending_resolution --> candidate: reject/no match
    pending_resolution --> canonical: approved promotion
    canonical --> redirected: merged into another project
    redirected --> candidate: unmerge restores active identity
    redirected --> archived: redirect retained but no longer active
    candidate --> archived: retire with audit
    canonical --> archived: retire, retain history
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| candidate→pending_resolution | Source/Evidence signals exist | AI/worker | Proposal + review/risk task | Missing evidence stays candidate |
| pending_resolution→canonical | Approved rule or authorized review; candidate not self/cycle | Verification/Reviewer | Role change, link history, outbox | No official verification implied |
| canonical→redirected | Merge target valid, different root, no cycle | Merge operation | `merged_into` link, relink job | Atomic operation start; partial allowed |
| redirected→candidate | Unmerge restores independent identity | Authorized review | New link operation, projection rebuild | Post-merge data preserved |
| any active→archived | Retire policy; no deletion requirement | Admin | Stop new identity changes, keep links | Retention only via separate policy |

## 8. Project và Claim verification

### 8.1 Project evidence/identity verification

```mermaid
stateDiagram-v2
    [*] --> unverified
    unverified --> cross_checked: multi-source comparison
    cross_checked --> verified: approved verification rule
    cross_checked --> conflicted: material conflict
    verified --> officially_confirmed: authoritative basis + approved policy
    verified --> conflicted: new contradictory evidence
    officially_confirmed --> expired: stronger/new official record or validity ends
    conflicted --> cross_checked: correction/reprocessing review action
    conflicted --> rejected: no sufficient basis
```

### 8.2 Claim verification

```mermaid
stateDiagram-v2
    [*] --> unverified
    unverified --> cross_checked: supporting evidence passes policy
    unverified --> conflicted: conflicting evidence present
    cross_checked --> verified: authorized decision/rule
    cross_checked --> conflicted: material conflict
    verified --> officially_confirmed: authoritative basis + approved policy
    verified --> expired: validity ends
    verified --> conflicted: new contradictory evidence
    conflicted --> cross_checked: review/correction action
    conflicted --> rejected: no sufficient basis
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| unverified→cross_checked | Evidence spans valid and source scope known | AI suggestion + verification rule | ClaimEvidence relation | Invalid span → reject output |
| cross_checked→verified | Rule approved for claim type/risk | Policy engine/authorized reviewer | Verification record, canonical projection | No confidence-only transition |
| cross_checked/verified→conflicted | Material competing claim/evidence | Detector/reviewer | Conflict relation + ReviewTask | Keep both claims |
| verified→officially_confirmed | Authoritative source/decision evidence and approved rule | Authorized reviewer/policy | Official label on verification only | Project identity remains separate |
| verified→expired | Effective interval ends | Scheduler/legal policy | New verification state, alert if needed | History retained |
| conflicted→cross_checked/rejected | Reviewer provides reason and evidence basis | Reviewer | Decision + audit/outbox; ReviewTask action không phải state | Missing decision leaves conflicted |

## 9. Construction Status

```mermaid
stateDiagram-v2
    [*] --> unknown
    unknown --> planned: evidence of plan
    planned --> approved: approved construction/legal evidence
    approved --> under_construction: construction evidence
    under_construction --> completed: completion evidence
    under_construction --> suspended: suspension evidence
    suspended --> under_construction: restart evidence
    planned --> cancelled: cancellation evidence
    approved --> cancelled: cancellation evidence
    completed --> disputed: contradictory evidence
    disputed --> completed: review resolves
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| unknown→planned/approved | Claim/Evidence supports status | Verification policy | Append status history/current projection | Unsupported remains unknown |
| planned/approved→under_construction | Evidence of work/official milestone | Policy/reviewer | Append status + timeline event | Conflict creates review |
| under_construction→completed | Completion evidence; not merely advertisement | Approved rule/reviewer | Alert watchers, update projection | No overwrite of conflicting status |
| under_construction↔suspended | Source/legal/construction evidence | Policy/reviewer | History + alert | Missing source does not imply suspended |
| planned/approved→cancelled | Explicit cancellation evidence | Authorized reviewer/policy | History + alert | Ambiguous evidence goes review |
| any→disputed | Material conflicting evidence | Conflict detector | Claim conflict/review | Previous state retained |

Historical ingestion, correction, reopening và thiếu mốc trung gian được biểu diễn bằng status-history record với `correction_kind`, `source_recorded_at` và `supersedes_status_id`; đó không phải lý do để xóa hoặc ghi đè status cũ. Source inaccessible chỉ tạo access/content state, không tạo transition xây dựng.

## 10. Project Legal Milestone và Project Legal/Approval State

Project legal data có các chiều độc lập: (a) từng `ProjectLegalMilestone`, (b) read/history `ProjectLegalApprovalState`, (c) Claim/Project Verification, và (d) `LegalDocument.effectiveness_state`. Không suy ra một chiều từ chiều khác hoặc từ việc source không truy cập được.

### 10.1 Project Legal Milestone

`milestone_type` là danh mục mở có policy (ví dụ một mốc chấp thuận, giấy phép hoặc điều kiện được áp dụng); hệ thống không giả định mọi project phải có cùng chuỗi mốc.

Trong diagram này, `not_applicable` là giá trị của `applicability_state`, không phải giá trị của `milestone_state`; `recorded`, `evidenced`, `verified`, `needs_review`, `corrected`, `superseded` mới là lifecycle của milestone.

```mermaid
stateDiagram-v2
    [*] --> recorded
    recorded --> evidenced: applicable evidence linked
    recorded --> not_applicable: scope/policy says not applicable
    evidenced --> verified: approved verification basis
    evidenced --> needs_review: missing/conflicting basis
    verified --> corrected: correction with supersedes link
    verified --> superseded: later fact supersedes
    needs_review --> evidenced: new evidence/reprocessing
    corrected --> evidenced: corrected fact re-evaluated
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| recorded→evidenced | Milestone has applicable source/evidence chain | Legal/Project pipeline | Store evidence/claim link | Missing evidence remains recorded |
| evidenced→verified | Basis passes approved rule/review; applicability known | Verification policy/reviewer | Update verification, emit projection intent | AI interpretation alone insufficient |
| evidenced→needs_review | Conflict, unclear scope or weak provenance | Risk policy | ReviewTask v0.2 or deferred exception | Keep milestone/evidence |
| verified→corrected | New correction explicitly supersedes old fact | Authorized correction | Append milestone + supersedes link | Never overwrite old row |
| verified→superseded | Later fact has valid applicability/evidence | Legal policy | End applicability/read projection | Does not erase document effectiveness |

### 10.2 Project Legal/Approval State

```mermaid
stateDiagram-v2
    [*] --> unknown
    unknown --> under_review: legal evidence ingested
    under_review --> supported: project approval claim checked
    under_review --> disputed: conflict
    supported --> approved: verified milestone/basis for scope
    supported --> partially_approved: some approval scopes supported
    approved --> disputed: contradictory project evidence
    partially_approved --> approved: remaining scope verified
    disputed --> under_review: new evidence/review
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| unknown→under_review | Project approval claim/milestone exists | Legal/Project pipeline | Create project approval review state | Missing evidence stays unknown |
| under_review→supported | Project claim/milestone provenance coherent | Verification policy/reviewer | Update approval-state history | AI interpretation alone insufficient |
| supported→approved/partially_approved | One or more applicable scopes have verified basis | Project/legal policy | Read projection, alert candidate | No assumption of universal process |
| approved→disputed | Contradictory project evidence | Conflict detector/reviewer | Review task; retain prior state | No destructive replacement |
| disputed→under_review | New evidence/review begins | Authorized reviewer/policy | Re-evaluate affected scope | Unknown scopes remain unknown |

`LegalDocument.effectiveness_state` vẫn chạy độc lập ở Section 14; một văn bản `effective` không tự làm project `approved`, và một project milestone không sửa hiệu lực của văn bản.

## 11. Application Round

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> announced: official/source-backed announcement
    announced --> open: opening precondition reached
    open --> paused: temporary pause evidence
    paused --> open: resume evidence
    open --> closed: closing time/notice reached
    closed --> reopened: explicit reopening evidence
    reopened --> open: reopened round becomes accepting
    announced --> cancelled: cancellation evidence
    open --> cancelled: cancellation evidence
    closed --> archived: retention/archive policy
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| draft→announced | Round identity/Project scope and evidence present | Worker/reviewer | Publish candidate round | Unverified label if not official |
| announced→open | Opening rule/time/evidence | Scheduler/policy | Watcher alert, requirement snapshot | Timezone stored explicitly |
| open→paused | Source/legal/operational pause evidence | Authorized reviewer/source policy | Alert, stop open projection | No delete submitted history |
| open→closed | Closing evidence/time | Scheduler/policy | Stop new reminder, preserve requirements | Late source update review |
| closed→reopened→open | Explicit reopening/extension evidence and applicable scope | Authorized reviewer/policy | New status history, new deadline/effective interval, alert | Do not overwrite original close |
| announced/open→cancelled | Explicit cancellation | Authorized reviewer | Alert, retain audit | Ambiguity → review |
| closed→archived | Retention/archive permitted | Admin | Read-only projection | No hard delete by default |

Extension, correction và late historical ingestion là change operations/status-history facts, không nhất thiết là state mới. `open_at`/`close_at` được versioned; thiếu một mốc trung gian không được tự suy ra trạng thái.

## 12. Merge/Unmerge Operation

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> validated: graph/permission/version checks
    validated --> running: operation started
    running --> completed: all link operations complete
    running --> partial: some links failed
    running --> needs_review: uncertain link/conflict
    partial --> running: resume/retry
    needs_review --> running: decisions supplied
    completed --> reversed: unmerge operation completed
    running --> failed: terminal policy/security failure
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| requested→validated | source != target, no redirect cycle, expected versions match | Merge policy/reviewer | Lock/operation record | Reject self/cycle/stale |
| validated→running | Lease/fencing and operation transaction committed | Worker | Per-link cursor/outbox | Crash resumes |
| running→completed | All links/projections have terminal success or approved skip | Worker/reviewer | Canonical link graph, rebuild intent | No hidden partial |
| running→partial | One or more link operations retryable | Worker | Keep failed list/cursor | Operation not complete |
| running→needs_review | Link ownership ambiguous or correction conflict | Verification/reviewer | ReviewTask | Preserve both alternatives |
| completed→reversed | New unmerge command validated | Authorized reviewer | New LinkOperations; keep post-merge data | Never restore destructive snapshot |

### 12.1. Typed LinkOperation result state

`MergeOperation` dùng `merge_operation_state`; mỗi liên kết con dùng `link_operation_result_state`. Hai enum này không được gộp.

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> applied: link mutation committed
    pending --> skipped_review: policy keeps link unresolved
    pending --> failed: terminal link error
    applied --> reversed: inverse link operation committed
    failed --> pending: retry/reconciliation action
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| pending→applied | Typed target FK, expected version và fencing token hợp lệ | Link worker | Link mutation + audit/outbox | Duplicate key là idempotent no-op |
| pending→skipped_review | Không đủ căn cứ hoặc xung đột cần người review | Verification policy | Giữ link unresolved, tạo review/exception | Không coi là applied |
| pending→failed | Lỗi terminal hoặc integrity violation | Worker/policy | DLQ/reconciliation | Không advance merge giả |
| applied→reversed | Inverse operation hợp lệ, không phá post-merge data | Authorized reviewer/worker | Append inverse LinkOperation + projection rebuild | Không xóa operation cũ |
| failed→pending | Retry/reconciliation còn được phép | Job policy | Attempt mới với logical key ổn định | Giữ failure history |

## 13. Review Task

```mermaid
stateDiagram-v2
    [*] --> created
    created --> queued: evidence/assignee policy
    queued --> assigned: reviewer claim
    assigned --> in_review: reviewer opens
    in_review --> awaiting_evidence: insufficient basis
    awaiting_evidence --> in_review: evidence added
    in_review --> decided: accept/reject/correct
    in_review --> escalated: risk/SLA threshold
    queued --> expired: deadline without claim
    assigned --> cancelled: subject no longer applicable
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| created→queued | Task has type/risk/reason/evidence refs | System | Durable review intent | Missing evidence blocks |
| queued→assigned | Reviewer has permission/scope | Reviewer | Lease/assignment | Assignment conflict retry |
| assigned→in_review | Task lease valid | Reviewer | Review session audit | Stale reviewer cannot decide |
| in_review→awaiting_evidence | Evidence needed, not safe to decide | Reviewer | Evidence request, subject remains pending | No auto-approval |
| in_review→decided | Decision reason/policy/evidence complete | Reviewer | Domain command/outbox | Mutation failure leaves task open |
| in_review→escalated | Risk/SLA exceeds threshold | System/reviewer | New owner/alert | No silent close |
| queued→expired | Deadline passed and policy allows | Scheduler | Escalation/reopen state | Subject retains prior state |

## 14. Legal Document effectiveness

```mermaid
stateDiagram-v2
    [*] --> unknown
    unknown --> issued_not_effective: issued date/source known
    issued_not_effective --> effective: effective condition met
    issued_not_effective --> disputed: conflicting evidence
    effective --> suspended: explicit suspension
    suspended --> effective: suspension lifted
    effective --> expired: effectiveness interval ends
    effective --> amended: amending version linked
    effective --> superseded: replacing/annulling relation
    effective --> annulled: explicit annulment
    amended --> effective: amended version effective
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| unknown→issued_not_effective | Original document/source version identified | Legal collector | Store LegalVersion | Extraction alone not original |
| issued_not_effective→effective | Effective date/condition and jurisdiction known | Legal policy/reviewer | Create impacts/reference candidates | Unknown date stays issued |
| effective→expired | Effective interval ends without replacement/suspension | Legal policy/scheduler | End current applicability, preserve history | Missing end date remains effective/unknown |
| effective→amended/superseded | Explicit LegalRelation + diff evidence | Legal worker/reviewer | Version/clause impact | No delete old version |
| effective↔suspended | Explicit source/legal basis | Authorized reviewer | Alert/impact recalculation | Ambiguous → disputed |
| effective→annulled | Explicit annulment relation/evidence | Legal worker/reviewer | End applicability, preserve version history | No archive state implied |
| any→disputed | Conflicting effectivity evidence | Conflict policy | ReviewTask | Keep all versions |

`archived` là lifecycle/retention action của document, không phải `LegalVersion.effectiveness_state`.

## 15. Alert và Notification Delivery

### 15.1 Alert lifecycle

```mermaid
stateDiagram-v2
    [*] --> created: change passes alert rule
    created --> deduplicated: same dedup key
    created --> suppressed: preference/policy suppresses
    deduplicated --> created: materially new occurrence
    created --> acknowledged: user acknowledges
    acknowledged --> closed: resolved/expired
    suppressed --> closed: suppression expires
```

### 15.2 Delivery lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> sending: worker claim
    sending --> sent: provider acknowledgement
    sending --> failed_retryable: timeout/5xx
    failed_retryable --> pending: backoff elapsed
    sending --> failed_terminal: invalid destination/policy
    pending --> cancelled: alert disabled
    sending --> unknown_delivery: external response uncertain
    unknown_delivery --> sent: reconciliation confirms
    unknown_delivery --> pending: safe retry policy
```

| Transition | Precondition | Actor/policy | Side effect | Audit/failure |
|---|---|---|---|---|
| created→deduplicated | Same rule/project/event/change key within window | Alert manager | Link occurrence, no duplicate default notification | New material change may reopen |
| created→suppressed | User/source policy disables channel/severity | Preference policy | Record suppression | No loss of source change |
| pending→sending | Delivery lease/token valid | Notification worker | External API attempt/cost | Timeout creates uncertain state |
| sending→sent | Provider acknowledgement with reference | Worker | Delivery history | Exactly-once not assumed |
| sending→failed_retryable | Transient error and budget remains | Retry policy | Backoff/outbox | Exhaustion → terminal/DLQ |
| sending→failed_terminal | Invalid destination/permission/policy | Delivery policy | Alert error/optional review | Collection/canonical unaffected |
| sending→unknown_delivery | Request may have reached provider but response lost | Worker/reconciliation | No immediate duplicate | Reconcile before retry |

## 16. Nguồn định nghĩa chuẩn

- `DATA_DICTIONARY.md` là nguồn chuẩn của tên enum, giá trị được phép, type, nullability và classification.
- `STATE_MACHINES.md` là nguồn chuẩn của transition, precondition, actor/policy, side effect và failure behavior.
- `DOMAIN_MODEL.md` là nguồn chuẩn của bounded context, aggregate ownership và invariant nghiệp vụ.
- `DATABASE_DESIGN.md` là nguồn chuẩn của mapping persistence logic, FK/cardinality, index và MVP version; không được tự mở rộng enum ngoài ba tài liệu trên.

## 17. Kiểm thử state machine

Mỗi state machine cần test tối thiểu:

1. Transition hợp lệ tạo đúng audit và Outbox Intent.
2. Transition sai precondition bị từ chối, không đổi state.
3. Retry cùng execution/command key không nhân bản side effect.
4. Stale worker/reviewer không thể ghi state sau khi mất lease/fencing.
5. Worker crash trước/sau commit có thể resume hoặc reconcile.
6. Conflict/unknown không tự động chuyển thành official/effective/completed.
7. Merge A→B→C và unmerge giữ post-merge links, correction và projection history.
8. Purge raw không làm state machine mất provenance tối thiểu.

## 18. Phân kỳ triển khai

| Phiên bản | State machine bắt buộc |
|---|---|
| v0.1 | Source qualification/activation, Collection Job, Processing Stage tối thiểu, Execution/Lease, Source access/content availability, job/checkpoint/DLQ/reconciliation, audit |
| v0.2 | Project identity, Project/Claim verification, Construction Status, ProjectLegalMilestone/ProjectLegalApprovalState bằng Claim/Evidence/Verification, Event/merge/review |
| v0.3 | Watchlist, Alert, Notification Delivery, source health/change |
| v0.4 | Legal Document effectiveness, Legal impact/reference và delayed LegalDocument/LegalClause links |
| v0.5 | Application Round requirement/document/checklist states và personal tracker |
| v1.0 | Hardening, retention/deletion, recovery/SLO, export/accessibility theo phê duyệt |

Tài liệu này không tạo enum vật lý, migration hoặc source code.
