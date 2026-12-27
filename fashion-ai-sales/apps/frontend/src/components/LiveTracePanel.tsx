import { useState } from 'react';
import type { TraceDetail, TraceStepEvent } from '../types';

interface Props {
  isRunning: boolean;
  elapsedMs: number;
  liveEvents: TraceStepEvent[];
  activeTrace: TraceDetail | null;
}

interface StepMeta {
  tag: string;
  tone: string;
  title: string;
  detail?: string;
}

function describeStep(ev: TraceStepEvent): StepMeta {
  switch (ev.step) {
    case 'orchestrator_start':
      return {
        tag: 'START',
        tone: 'tone-blue',
        title: 'Nhận tin nhắn & khởi tạo trace',
        detail: typeof ev.query === 'string' ? `"${ev.query}"` : undefined,
      };
    case 'prompt_injection_flagged':
      return {
        tag: 'GUARD',
        tone: 'tone-amber',
        title: 'Phát hiện dấu hiệu prompt injection',
        detail: 'Đã bật cảnh báo bảo mật cho worker',
      };
    case 'llm_calling':
      return {
        tag: 'LLM',
        tone: 'tone-purple',
        title: ev.label ?? `Đang gọi ${ev.model ?? 'LLM'}...`,
        detail: ev.worker ? `Agent: ${ev.worker}` : undefined,
      };
    case 'orchestrator_plan':
      return {
        tag: 'PLAN',
        tone: 'tone-blue',
        title: `Phân công: ${(ev.workers ?? []).join(' → ')}`,
        detail: `mode=${ev.mode ?? 'llm'}${ev.tokens ? ` · ${ev.tokens} tok` : ''}`,
      };
    case 'parallel_dispatch':
      return {
        tag: 'PARALLEL',
        tone: 'tone-indigo',
        title: `Chạy song song: ${(ev.workers ?? []).join(' || ')}`,
      };
    case 'schema_error':
      return {
        tag: 'SCHEMA',
        tone: 'tone-red',
        title: `Sai tham số tool ${ev.tool}`,
        detail: ev.message,
      };
    case 'worker_finalize':
      return {
        tag: 'FINAL',
        tone: 'tone-blue',
        title: `${ev.worker} tổng hợp kết quả cuối`,
        detail: `${ev.tokens ?? 0} tok`,
      };
    case 'skill_invoked':
      return {
        tag: ev.mode === 'user' ? 'SLASH' : 'SKILL',
        tone: 'tone-indigo',
        title: `Nạp skill ${String(ev.skill ?? '')} (${String(ev.mode ?? 'model')})`,
      };
    case 'skill_resource_read':
      return {
        tag: 'REF',
        tone: 'tone-green',
        title: `Đọc tài nguyên ${String(ev.skill ?? '')}`,
        detail: String(ev.path ?? ''),
      };
    case 'orchestrator_fallback':
      return {
        tag: 'FALLBACK',
        tone: 'tone-amber',
        title: `Fallback sang heuristic router`,
        detail: String(ev.reason ?? ev.message ?? ''),
      };
    case 'worker_start':
      return {
        tag: 'AGENT',
        tone: 'tone-indigo',
        title: `Chạy ${ev.worker} (${ev.model ?? ''})`,
        detail:
          ev.skills && ev.skills.length > 0
            ? `Skills nạp: ${ev.skills.join(', ')}`
            : 'Skills nạp: không có',
      };
    case 'worker_turn':
      return {
        tag: 'TURN',
        tone: 'tone-purple',
        title: `${ev.worker} xong vòng ${ev.turn ?? 1} (${ev.stop_reason ?? 'end_turn'})`,
        detail: `${ev.tokens ?? 0} tok${ev.tool_calls && ev.tool_calls.length ? ` · gọi: ${ev.tool_calls.join(', ')}` : ''}`,
      };
    case 'tool_call':
      return {
        tag: ev.is_error ? 'TOOL ERR' : 'TOOL',
        tone: ev.is_error ? 'tone-red' : 'tone-green',
        title: `MCP ${ev.tool}`,
        detail: ev.args ? JSON.stringify(ev.args) : undefined,
      };
    case 'rag_search':
      return {
        tag: ev.abstain ? 'ABSTAIN' : 'RAG',
        tone: ev.abstain ? 'tone-amber' : 'tone-green',
        title: ev.abstain
          ? 'RAG từ chối (ngoài tài liệu)'
          : `RAG tìm thấy ${ev.hits ?? 0} đoạn (score ${ev.top_score ?? '-'})`,
        detail:
          ev.sources && ev.sources.length > 0
            ? ev.sources.join(', ')
            : String(ev.query ?? ''),
      };
    case 'permission_denied':
      return {
        tag: 'DENY',
        tone: 'tone-red',
        title: `Chặn tool ${ev.tool} (${ev.code})`,
        detail: ev.reason,
      };
    case 'worker_llm_error':
      return {
        tag: 'ERR',
        tone: 'tone-red',
        title: `Lỗi LLM ở ${ev.worker}: ${ev.code}`,
        detail: ev.message,
      };
    case 'action_received':
      return {
        tag: 'ACTION',
        tone: 'tone-blue',
        title: `Nhận nút thao tác: ${String(ev.type ?? '')}`,
      };
    case 'action_completed':
      return {
        tag: 'DONE',
        tone: 'tone-green',
        title: `Hoàn tất thao tác (state: ${String(ev.state ?? '')})`,
      };
    case 'domain_error':
      return {
        tag: 'ERR',
        tone: 'tone-red',
        title: `Lỗi nghiệp vụ: ${ev.code}`,
        detail: ev.message,
      };
    case 'execution_plan':
      return {
        tag: 'PLAN',
        tone: 'tone-blue',
        title: `Lập kế hoạch ${Array.isArray(ev.steps) ? ev.steps.length : 0} bước`,
      };
    case 'replan':
      return {
        tag: 'REPLAN',
        tone: 'tone-amber',
        title: `Điều chỉnh kế hoạch sau lỗi ở ${String(ev.failed_worker ?? '')}`,
        detail: [ev.error_code, ev.action].filter(Boolean).map(String).join(' · ') || undefined,
      };
    case 'context_compacted':
      return {
        tag: 'COMPACT',
        tone: 'tone-blue',
        title: `Rút gọn ngữ cảnh (${String(ev.worker ?? '')})`,
        detail: `${String(ev.before_chars ?? 0)} → ${String(ev.after_chars ?? 0)} ký tự`,
      };
    case 'memory_updated':
      return {
        tag: 'MEM+',
        tone: 'tone-green',
        title: `Lưu bộ nhớ: ${String(ev.key ?? '')}`,
        detail: `source=${String(ev.source ?? 'user_chat')}`,
      };
    case 'memory_read':
      return {
        tag: 'MEM',
        tone: 'tone-blue',
        title: `Đọc bộ nhớ (${String(ev.count ?? 0)} mục)`,
      };
    case 'indirect_injection_flagged':
      return {
        tag: 'GUARD',
        tone: 'tone-amber',
        title: `Cảnh báo indirect injection ở ${String(ev.tool ?? ev.worker ?? '')}`,
      };
    case 'reasoning_trace':
      return {
        tag: 'THINK',
        tone: 'tone-purple',
        title: `Lưu dấu suy luận (${String(ev.worker ?? '')})`,
        detail: `${String(ev.length ?? 0)} ký tự`,
      };
    case 'wall_clock_timeout':
      return {
        tag: 'TIMEOUT',
        tone: 'tone-red',
        title: `Hết thời gian thực thi ở ${String(ev.worker ?? '')}`,
      };
    case 'worker_timeout':
      return {
        tag: 'TIMEOUT',
        tone: 'tone-red',
        title: `Worker ${String(ev.worker ?? '')} quá giờ`,
        detail: ev.timeout_s != null ? `${String(ev.timeout_s)}s` : undefined,
      };
    case 'worker_budget_exceeded':
    case 'total_budget_exceeded':
      return {
        tag: 'BUDGET',
        tone: 'tone-amber',
        title: `Vượt ngân sách token (${String(ev.worker ?? ev.skipped_worker ?? '')})`,
      };
    case 'no_progress_detected':
      return {
        tag: 'LOOP',
        tone: 'tone-amber',
        title: `Ngừng lặp không tiến triển ở ${String(ev.worker ?? '')}`,
      };
    case 'kill_switch_active':
      return {
        tag: 'PAUSED',
        tone: 'tone-red',
        title: 'Kill switch đang bật',
      };
    case 'workflow_gate':
      return {
        tag: ev.passed ? 'GATE OK' : 'GATE',
        tone: ev.passed ? 'tone-green' : 'tone-amber',
        title: `Gate ${String(ev.gate ?? '')}: ${String(ev.reason ?? '')}`,
        detail: ev.action ? `action=${String(ev.action)}` : undefined,
      };
    case 'workflow_escalated':
      return {
        tag: 'ESCALATE',
        tone: 'tone-red',
        title: `Chuyển CSKH (${String(ev.reason ?? '')})`,
      };
    case 'fan_in_evaluated':
      return {
        tag: 'RUBRIC',
        tone: Number(ev.score ?? 0) >= 5 ? 'tone-green' : 'tone-amber',
        title: `Chấm gộp: ${String(ev.score ?? 0)}/${String(ev.max_score ?? 6)}`,
        detail: `lọc trùng=${String(ev.deduplicated_lines ?? 0)} · xung đột=${Array.isArray(ev.conflicts) ? ev.conflicts.length : 0}`,
      };
    case 'rag_budget_exhausted':
      return {
        tag: 'RAG STOP',
        tone: 'tone-amber',
        title: `Chạm giới hạn tra cứu tài liệu (${String(ev.max_searches ?? 3)} lượt)`,
      };
    case 'completed':
      return {
        tag: 'DONE',
        tone: ev.error_code ? 'tone-red' : 'tone-green',
        title: ev.error_code ? `Kết thúc với lỗi (${ev.error_code})` : 'Hoàn tất xử lý',
        detail: `in=${ev.prompt_tokens ?? 0} · out=${ev.completion_tokens ?? 0} tok · ${ev.product_cards ?? 0} card · ${ev.citations ?? 0} citation`,
      };
    default:
      return {
        tag: ev.step.toUpperCase().slice(0, 8),
        tone: 'tone-gray',
        title: ev.step,
      };
  }
}

export function LiveTracePanel({ isRunning, elapsedMs, liveEvents, activeTrace }: Props) {
  const [viewMode, setViewMode] = useState<'timeline' | 'json'>('timeline');
  const events = isRunning || liveEvents.length > 0 ? liveEvents : activeTrace?.events ?? [];
  const totalTokens = activeTrace
    ? activeTrace.prompt_tokens + activeTrace.completion_tokens
    : 0;
  const displayTraceId =
    (isRunning ? liveEvents[0]?.trace_id : activeTrace?.trace_id) ?? liveEvents[0]?.trace_id;

  return (
    <aside className="trace-panel">
      <header className="panel-header">
        <div>
          <h2>Quá trình xử lý</h2>
          <span className="muted">
            {displayTraceId ? `Trace: ${displayTraceId}` : 'Chưa có lượt chạy nào'}
          </span>
        </div>
        <span className={`run-badge ${isRunning ? 'run-live' : activeTrace?.error_code ? 'run-err' : 'run-idle'}`}>
          {isRunning ? `Đang chạy · ${(elapsedMs / 1000).toFixed(1)}s` : activeTrace ? `${(activeTrace.latency_ms / 1000).toFixed(1)}s` : 'Sẵn sàng'}
        </span>
      </header>

      <div className="trace-toolbar">
        <div className="pill-group">
          <button
            type="button"
            className={`pill ${viewMode === 'timeline' ? 'pill-active' : ''}`}
            onClick={() => setViewMode('timeline')}
          >
            Timeline
          </button>
          <button
            type="button"
            className={`pill ${viewMode === 'json' ? 'pill-active' : ''}`}
            onClick={() => setViewMode('json')}
          >
            Raw JSON
          </button>
        </div>
        {activeTrace && !isRunning && (
          <span className="muted" style={{ fontSize: 12 }}>
            {totalTokens} tokens
          </span>
        )}
      </div>

      <div className="trace-body">
        {events.length === 0 ? (
          <div className="muted">
            Gửi tin nhắn hoặc bấm nút thao tác để theo dõi trực tiếp từng bước: Orchestrator → Worker → Skill → LLM → MCP Tool / RAG → Guard.
          </div>
        ) : viewMode === 'json' ? (
          <pre className="trace-json">{JSON.stringify(events, null, 2)}</pre>
        ) : (
          <ol className="timeline">
            {events.map((ev, idx) => {
              const meta = describeStep(ev);
              const isLastActive = isRunning && idx === events.length - 1;
              return (
                <li key={`${ev.step}_${idx}`} className={`timeline-item ${isLastActive ? 'timeline-active' : ''}`}>
                  <div className="timeline-row">
                    <span className={`step-tag ${meta.tone}`}>{meta.tag}</span>
                    <span className="step-time">
                      {typeof ev.elapsed_ms === 'number'
                        ? `+${(ev.elapsed_ms / 1000).toFixed(2)}s`
                        : typeof ev.latency_ms === 'number'
                        ? `${ev.latency_ms}ms`
                        : ''}
                    </span>
                  </div>
                  <div className="step-title">
                    {isLastActive && <span className="pulse-dot" />}
                    {meta.title}
                  </div>
                  {meta.detail && <div className="step-detail">{meta.detail}</div>}
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </aside>
  );
}
