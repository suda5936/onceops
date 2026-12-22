-- OnceOps 초기 스키마 (PostgreSQL 16+)
-- 열거형 값은 src/onceops/domain/models.py와 같아야 하며 tests/test_schema.py가 확인한다.
BEGIN;

CREATE TABLE incidents (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  cluster      text NOT NULL,
  ref_kind     text NOT NULL,
  namespace    text NOT NULL,
  name         text NOT NULL,
  symptom      text NOT NULL CHECK (symptom IN ('no_ready_endpoints', 'restart_loop', 'not_starting')),
  status       text NOT NULL DEFAULT 'open'
               CHECK (status IN ('open', 'handling', 'needs_human', 'recovered', 'closed')),
  route        text CHECK (route IN ('reuse', 'explore', 'reuse_then_explore')),
  route_reason text,
  opened_at    timestamptz NOT NULL DEFAULT now(),
  recovered_at timestamptz
);
-- 같은 대상의 같은 증상은 동시에 하나만 처리한다.
CREATE UNIQUE INDEX incidents_one_active ON incidents (cluster, namespace, ref_kind, name, symptom)
  WHERE status IN ('open', 'handling', 'needs_human');
CREATE INDEX incidents_opened ON incidents (opened_at DESC);

CREATE TABLE workflows (
  id         text NOT NULL,
  version    int  NOT NULL CHECK (version > 0),
  symptom    text NOT NULL CHECK (symptom IN ('no_ready_endpoints', 'restart_loop', 'not_starting')),
  root_cause text NOT NULL,
  definition jsonb NOT NULL,            -- domain.models.Workflow 전체
  status     text NOT NULL CHECK (status IN ('draft', 'verified', 'rejected', 'disabled')),
  source_run uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (id, version)
);
-- 사용할 수 있는 버전은 워크플로마다 하나다.
CREATE UNIQUE INDEX workflows_one_verified ON workflows (id) WHERE status = 'verified';
CREATE INDEX workflows_lookup ON workflows (symptom) WHERE status = 'verified';

CREATE TABLE runs (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  incident_id      uuid REFERENCES incidents ON DELETE CASCADE,  -- 승격·재현 실행은 NULL 가능
  kind             text NOT NULL CHECK (kind IN ('explore', 'reuse', 'crystallize', 'replay')),
  workflow_id      text,
  workflow_version int,
  status           text NOT NULL DEFAULT 'running'
                   CHECK (status IN ('running', 'recovered', 'not_recovered', 'error')),
  started_at       timestamptz NOT NULL DEFAULT now(),
  finished_at      timestamptz,
  FOREIGN KEY (workflow_id, workflow_version) REFERENCES workflows (id, version),
  CHECK ((workflow_id IS NULL) = (workflow_version IS NULL)),
  CHECK (kind NOT IN ('reuse', 'replay') OR workflow_id IS NOT NULL)
);
CREATE INDEX runs_incident ON runs (incident_id);
ALTER TABLE workflows ADD FOREIGN KEY (source_run) REFERENCES runs ON DELETE SET NULL;

-- Explorer가 무엇을 보고 판단했는지. Crystallizer의 입력이다.
CREATE TABLE run_steps (
  run_id  uuid NOT NULL REFERENCES runs ON DELETE CASCADE,
  seq     int  NOT NULL CHECK (seq >= 0),
  tool    text NOT NULL,
  input   jsonb NOT NULL,
  output  text NOT NULL,                -- 저장 전에 비밀값을 가리고 길이를 제한한다
  at      timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (run_id, seq)
);

CREATE TABLE action_attempts (
  key          text PRIMARY KEY,        -- sha256(run_id:seq). 같은 조치의 중복 실행 방지
  run_id       uuid NOT NULL REFERENCES runs ON DELETE CASCADE,
  seq          int  NOT NULL CHECK (seq >= 0),
  request      jsonb NOT NULL,
  gates        jsonb NOT NULL,
  status       text NOT NULL
               CHECK (status IN ('proposed', 'applying', 'applied', 'rolled_back', 'rollback_conflict')),
  before_state jsonb,
  after_state  jsonb,
  created_at   timestamptz NOT NULL DEFAULT now(),
  updated_at   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (run_id, seq)
);
CREATE INDEX action_attempts_stuck ON action_attempts (updated_at) WHERE status = 'applying';

-- 사람이 결정할 것: 관문에서 막힌 조치, Git에 반영할 패치, 소스 코드 원인 보고
CREATE TABLE proposals (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  incident_id uuid NOT NULL REFERENCES incidents ON DELETE CASCADE,
  kind        text NOT NULL CHECK (kind IN ('blocked_action', 'manifest_patch', 'code_report')),
  attempt_key text REFERENCES action_attempts ON DELETE CASCADE,
  summary     text NOT NULL,
  diff        text,
  status      text NOT NULL DEFAULT 'pending'
              CHECK (status IN ('pending', 'approved', 'rejected', 'expired')),
  pr_url      text,
  decided_by  text,
  decided_at  timestamptz,
  created_at  timestamptz NOT NULL DEFAULT now(),
  CHECK (kind <> 'blocked_action' OR attempt_key IS NOT NULL),
  CHECK (status NOT IN ('approved', 'rejected') OR (decided_by IS NOT NULL AND decided_at IS NOT NULL))
);

CREATE TABLE replay_cases (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workflow_id      text NOT NULL,
  workflow_version int  NOT NULL,
  kind             text NOT NULL CHECK (kind IN ('origin', 'variant', 'counterexample')),
  scenario         text NOT NULL,
  executed         boolean NOT NULL,
  recovered        boolean NOT NULL,
  passed           boolean GENERATED ALWAYS AS (
                     CASE WHEN kind = 'counterexample' THEN NOT executed
                          ELSE executed AND recovered END) STORED,
  created_at       timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (workflow_id, workflow_version) REFERENCES workflows (id, version) ON DELETE CASCADE,
  UNIQUE (workflow_id, workflow_version, scenario)
);

CREATE TABLE experiments (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name       text NOT NULL UNIQUE,
  git_commit text NOT NULL,
  config     jsonb NOT NULL,            -- 모델, 양자화, vLLM·프롬프트 버전, SREGym 커밋
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE trials (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  experiment_id    uuid NOT NULL REFERENCES experiments ON DELETE CASCADE,
  condition        text NOT NULL,
  problem          text NOT NULL,
  repeat           int  NOT NULL CHECK (repeat > 0),
  status           text NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending', 'running', 'done', 'error')),
  lease_until      timestamptz,         -- 만료되면 다른 실행기가 이어받는다
  incident_id      uuid REFERENCES incidents ON DELETE SET NULL,
  oracle_passed    boolean,             -- SREGym 복구 오라클
  misapplied       boolean,             -- 실행한 워크플로의 원인이 정답과 다름. 재사용이 없으면 NULL
  recovery_seconds double precision CHECK (recovery_seconds >= 0),
  UNIQUE (experiment_id, condition, problem, repeat),
  CHECK (status <> 'done' OR oracle_passed IS NOT NULL),
  CHECK (status <> 'running' OR lease_until IS NOT NULL)
);
CREATE INDEX trials_queue ON trials (experiment_id, status, lease_until);

-- 사용량은 실행 기록과 분리한다. runs를 지워도 비용 데이터는 남는다.
CREATE TABLE usage_records (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  run_id        uuid REFERENCES runs ON DELETE SET NULL,
  trial_id      uuid REFERENCES trials ON DELETE SET NULL,
  purpose       text NOT NULL CHECK (purpose IN ('explore', 'reuse', 'crystallize', 'replay')),
  model         text NOT NULL,
  input_tokens  bigint NOT NULL CHECK (input_tokens >= 0),
  output_tokens bigint NOT NULL CHECK (output_tokens >= 0),
  at            timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX usage_records_trial ON usage_records (trial_id);
CREATE INDEX usage_records_at ON usage_records (at);

COMMIT;
