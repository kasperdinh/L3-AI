import {
  FormEvent,
  KeyboardEvent,
  Suspense,
  lazy,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import {
  fetchTrace,
  fetchTurnstileStatus,
  formatVnd,
  isTurnstileAuthError,
  sendAction,
  sendChatStream,
  sendFeedback,
} from './api';
import { ProductCardView } from './components/ProductCardView';
import { isTurnstileSiteKeySet } from './components/TurnstileWidget';

// Module-scope lazy components keep the initial bundle lean
const LiveTracePanel = lazy(() =>
  import('./components/LiveTracePanel').then((mod) => ({ default: mod.LiveTracePanel })),
);
const TurnstileGate = lazy(() =>
  import('./components/TurnstileGate').then((mod) => ({ default: mod.TurnstileGate })),
);
import type {
  ActionType,
  CartSummary,
  CheckoutState,
  MessageEntry,
  OrderView,
  TraceDetail,
  TraceStepEvent,
} from './types';

interface StarterItem {
  title: string;
  subtitle: string;
  prompt: string;
}

const STARTER_ITEMS: StarterItem[] = [
  {
    title: 'Sơ mi công sở theo số đo',
    subtitle: 'Nam 1m72 · 68kg · dưới 500k',
    prompt: 'Nam 1m72 68kg, cần sơ mi công sở màu sáng, ít nhăn dưới 500k',
  },
  {
    title: 'Gợi ý phối đồ theo mùa',
    subtitle: 'Thoáng khí, dễ mặc đi làm',
    prompt: 'Mùa này mặc quần áo gì là hợp nhất?',
  },
  {
    title: 'Chính sách đổi trả',
    subtitle: 'Thời hạn, điều kiện & bảo hành',
    prompt: 'Chính sách đổi trả trong bao nhiêu ngày?',
  },
  {
    title: 'Tìm áo khoác trượt nước',
    subtitle: 'Nhẹ, chắn gió khi đi mưa',
    prompt: 'Gợi ý áo khoác gió trượt nước nhẹ',
  },
];

const SOURCE_LABELS: Record<string, string> = {
  'docs/size-guide.md': 'Hướng dẫn chọn size',
  'docs/fabrics-and-care.md': 'Chất liệu & bảo quản',
  'docs/styling-tips.md': 'Gợi ý phối đồ',
  'docs/return-warranty-policy.md': 'Chính sách đổi trả & bảo hành',
  'docs/shipping-faq.md': 'Giao hàng & ưu đãi',
};

const STATE_LABELS: Record<CheckoutState, string> = {
  browse: 'Đang tư vấn',
  cart: 'Đã có giỏ hàng',
  review: 'Kiểm tra đơn',
  confirm: 'Chờ xác nhận',
  paid: 'Đã đặt hàng',
};

function formatSourceLabel(source: string): string {
  return SOURCE_LABELS[source] ?? 'Thông tin cửa hàng';
}

function friendlyLiveStatus(events: TraceStepEvent[]): string {
  const last = events[events.length - 1];
  if (!last) return 'Đang hiểu yêu cầu của bạn...';
  switch (last.step) {
    case 'orchestrator_plan':
    case 'parallel_dispatch':
      return 'Đang chuẩn bị thông tin phù hợp...';
    case 'worker_start':
      if (last.worker === 'policy') return 'Đang tra cứu chính sách cửa hàng...';
      if (last.worker === 'order') return 'Đang kiểm tra giỏ hàng & tồn kho...';
      return 'Đang tìm mẫu phù hợp cho bạn...';
    case 'tool_call':
      if (last.tool === 'search_catalog' || last.tool === 'get_product_detail') {
        return 'Đang lọc sản phẩm từ danh mục...';
      }
      if (last.tool === 'recommend_size') return 'Đang tính size phù hợp theo số đo...';
      if (last.tool === 'cart_upsert' || last.tool === 'get_cart') return 'Đang cập nhật giỏ hàng...';
      return 'Đang xử lý yêu cầu...';
    case 'rag_search':
      return 'Đang đối chiếu thông tin cửa hàng...';
    case 'llm_calling':
      return 'Đang soạn câu trả lời...';
    default:
      return 'Đang xử lý...';
  }
}

function createSessionId(): string {
  return `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
}

export default function App() {
  const [sessionId] = useState(createSessionId);
  const [messages, setMessages] = useState<MessageEntry[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [elapsedMs, setElapsedMs] = useState(0);
  const [showDevTrace, setShowDevTrace] = useState(true);

  const runStartRef = useRef<number>(0);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const [state, setState] = useState<CheckoutState>('browse');
  const [cart, setCart] = useState<CartSummary>({
    items: [],
    subtotal_vnd: 0,
    discount_vnd: 0,
    shipping_fee_vnd: 0,
    total_vnd: 0,
  });
  const [lastOrder, setLastOrder] = useState<OrderView | null>(null);
  const [promoCode, setPromoCode] = useState('');
  const [customerName, setCustomerName] = useState('Khách Demo');
  const [customerPhone, setCustomerPhone] = useState('0900000000');
  const [shippingAddress, setShippingAddress] = useState('123 Lê Lợi, Q.1, TP.HCM');

  const [liveEvents, setLiveEvents] = useState<TraceStepEvent[]>([]);
  const [activeTrace, setActiveTrace] = useState<TraceDetail | null>(null);
  const [authState, setAuthState] = useState<'checking' | 'required' | 'verified' | 'reverify'>(
    isTurnstileSiteKeySet ? 'checking' : 'verified',
  );
  const handleTurnstileVerified = useCallback(() => setAuthState('verified'), []);

  useEffect(() => {
    let active = true;
    const checkStatus = async () => {
      try {
        const status = await fetchTurnstileStatus();
        if (!active) return;
        if (!status.enabled || status.verified) {
          setAuthState('verified');
        } else {
          setAuthState('required');
        }
      } catch {
        if (!active) return;
        // Avoid locking out local dev when backend is temporarily unreachable and Turnstile key is empty
        setAuthState(isTurnstileSiteKeySet ? 'required' : 'verified');
      }
    };
    void checkStatus();
    return () => {
      active = false;
    };
  }, []);

  const [feedbackByTrace, setFeedbackByTrace] = useState<
    Record<string, { rating: 'up' | 'down'; submitted: boolean }>
  >({});
  const [downFeedbackTraceId, setDownFeedbackTraceId] = useState<string | null>(null);
  const [feedbackComment, setFeedbackComment] = useState('');

  const submitFeedback = async (traceId: string, rating: 'up' | 'down', comment?: string) => {
    try {
      await sendFeedback(traceId, sessionId, rating, comment);
      setFeedbackByTrace((prev) => ({
        ...prev,
        [traceId]: { rating, submitted: true },
      }));
      if (rating === 'down') {
        setDownFeedbackTraceId(null);
        setFeedbackComment('');
      }
    } catch {
      // Non-blocking feedback submission
    }
  };

  useEffect(() => {
    if (!loading) return;
    runStartRef.current = Date.now();
    setElapsedMs(0);
    const id = window.setInterval(() => {
      setElapsedMs(Date.now() - runStartRef.current);
    }, 100);
    return () => window.clearInterval(id);
  }, [loading]);

  // Smooth auto-scroll on new messages or typing state
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages.length, loading]);

  // Auto-grow composer textarea cleanly
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 132)}px`;
  }, [input]);

  const itemCount = useMemo(
    () => cart.items.reduce((sum, item) => sum + item.qty, 0),
    [cart.items],
  );

  const loadTraceById = async (traceId: string) => {
    setShowDevTrace(true);
    try {
      const detail = await fetchTrace(traceId);
      setLiveEvents([]);
      setActiveTrace(detail);
    } catch {
      // Ignore trace fetch error
    }
  };

  const appendAssistantResponse = async (
    resp: Awaited<ReturnType<typeof sendAction>>,
  ) => {
    setState(resp.state);
    if (resp.cart_summary) setCart(resp.cart_summary);
    if (resp.order) setLastOrder(resp.order);

    setMessages((prev) => [
      ...prev,
      {
        id: `${resp.trace_id}_${prev.length}`,
        role: 'assistant',
        text: resp.reply,
        response: resp,
      },
    ]);

    try {
      const detail = await fetchTrace(resp.trace_id);
      setActiveTrace(detail);
      setLiveEvents([]);
    } catch {
      // Keep streamed liveEvents visible if trace fetch fails
    }
  };

  const handleSendMessage = async (textToSend?: string) => {
    const content = (textToSend ?? input).trim();
    if (!content || loading) return;

    setInput('');
    setMessages((prev) => [
      ...prev,
      { id: `u_${Date.now()}`, role: 'user', text: content },
    ]);
    setLiveEvents([]);
    setActiveTrace(null);
    setLoading(true);
    try {
      const resp = await sendChatStream(
        sessionId,
        content,
        (ev) => {
          setLiveEvents((prev) => [...prev, ev]);
        },
      );
      await appendAssistantResponse(resp);
    } catch (err) {
      if (isTurnstileAuthError(err)) {
        setAuthState('reverify');
      }
      const msg = err instanceof Error ? err.message : String(err);
      setLiveEvents((prev) => [
        ...prev,
        { step: 'worker_llm_error', worker: 'stream', code: 'STREAM_ERR', message: msg },
      ]);
      setMessages((prev) => [
        ...prev,
        {
          id: `err_${Date.now()}`,
          role: 'assistant',
          text: `Không kết nối được máy chủ: ${msg}`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleAction = async (type: ActionType, payload: Record<string, unknown>) => {
    if (loading) return;
    setLiveEvents([{ step: 'action_received', type, payload }]);
    setLoading(true);
    try {
      const enrichedPayload =
        type === 'confirm_payment'
          ? {
              ...payload,
              confirm_token: payload.confirm_token ?? cart.confirm_token,
              customer_name: customerName,
              customer_phone: customerPhone,
              shipping_address: shippingAddress,
            }
          : payload;
      const resp = await sendAction(sessionId, type, enrichedPayload);
      await appendAssistantResponse(resp);
    } catch (err) {
      if (isTurnstileAuthError(err)) {
        setAuthState('reverify');
      }
      setMessages((prev) => [
        ...prev,
        {
          id: `err_${Date.now()}`,
          role: 'assistant',
          text: `Thao tác thất bại: ${err instanceof Error ? err.message : String(err)}`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void handleSendMessage();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void handleSendMessage();
    }
  };

  const isEmpty = messages.length === 0;

  if (authState === 'checking') {
    return (
      <div className="turnstile-gate-page" role="status" aria-live="polite">
        <div className="turnstile-gate-card turnstile-gate-card-compact">
          <div className="turnstile-gate-brand">
            <div className="brand-mark" aria-hidden="true">A</div>
            <span className="turnstile-gate-brand-name">Mini AI Sales &amp; Advisory</span>
          </div>
          <div className="turnstile-gate-status">
            <span className="typing-dots" aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span>Đang kiểm tra phiên truy cập...</span>
          </div>
        </div>
      </div>
    );
  }

  if (authState === 'required') {
    return (
      <Suspense fallback={null}>
        <TurnstileGate mode="entry" onVerified={handleTurnstileVerified} />
      </Suspense>
    );
  }

  return (
    <div className={`layout ${showDevTrace ? 'layout-with-trace' : 'layout-no-trace'}`}>
      <section className="chat-panel" aria-label="Hội thoại tư vấn thời trang">
        <header className="panel-header chat-header">
          <div className="brand-group">
            <div className="brand-mark" aria-hidden="true">A</div>
            <div>
              <h1 className="brand-title">Mini AI Sales &amp; Advisory</h1>
              <span className="session-meta mono">{sessionId}</span>
            </div>
          </div>
          <div className="header-right">
            <span className={`state-pill state-${state}`}>{STATE_LABELS[state]}</span>
            <button
              type="button"
              className={`btn btn-ghost btn-sm ${showDevTrace ? 'btn-ghost-active' : ''}`}
              aria-pressed={showDevTrace}
              onClick={() => setShowDevTrace((v) => !v)}
            >
              {showDevTrace ? 'Ẩn trace' : 'Hiện trace'}
            </button>
          </div>
        </header>

        <div className="messages" role="log" aria-live="polite">
          {isEmpty ? (
            <div className="welcome-stage">
              <p className="welcome-eyebrow">Trợ lý thời trang cá nhân</p>
              <h2 className="welcome-heading">Hôm nay bạn muốn tìm trang phục gì?</h2>
              <p className="welcome-copy">
                Mình có thể tư vấn theo số đo, chất liệu, ngân sách, giải đáp chính sách đổi trả và hỗ trợ đặt hàng ngay trong cuộc trò chuyện.
              </p>
              <div className="starter-grid">
                {STARTER_ITEMS.map((item) => (
                  <button
                    key={item.title}
                    type="button"
                    className="starter-card"
                    disabled={loading}
                    onClick={() => void handleSendMessage(item.prompt)}
                  >
                    <span className="starter-title">{item.title}</span>
                    <span className="starter-sub">{item.subtitle}</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) => (
              <div key={m.id} className={`msg msg-${m.role}`}>
                {m.role === 'assistant' && (
                  <div className="assistant-label">Tư vấn viên</div>
                )}
                <div className={`bubble ${m.response?.error ? 'bubble-error' : ''}`}>
                  {m.text}
                </div>

                {m.response?.product_cards && m.response.product_cards.length > 0 && (
                  <div className="cards-grid">
                    {m.response.product_cards.map((card) => (
                      <ProductCardView
                        key={`${m.id}_${card.product_id}`}
                        card={card}
                        disabled={loading}
                        onAction={handleAction}
                      />
                    ))}
                  </div>
                )}

                {m.response?.ui_actions && m.response.ui_actions.length > 0 && (
                  <div className="ui-actions">
                    {m.response.ui_actions.map((act) => (
                      <button
                        key={act.id}
                        type="button"
                        disabled={loading}
                        className={`btn ${
                          act.type === 'confirm_payment' ? 'btn-success' : 'btn-primary'
                        }`}
                        onClick={() => void handleAction(act.type, act.payload)}
                      >
                        {act.label}
                      </button>
                    ))}
                  </div>
                )}

                {m.response?.trace_id && (
                  <>
                    <div className="msg-meta-row">
                      {m.response.citations.map((c, idx) => (
                        <span key={`${c.source}_${idx}`} className="citation-chip">
                          {formatSourceLabel(c.source)}
                        </span>
                      ))}
                      <button
                        type="button"
                        className="trace-link mono"
                        aria-label={`Xem chi tiết trace ${m.response.trace_id}`}
                        onClick={() => void loadTraceById(m.response!.trace_id)}
                      >
                        {m.response.trace_id}
                      </button>
                      <span className="feedback-group">
                        {feedbackByTrace[m.response.trace_id]?.submitted ? (
                          <span className="feedback-done">
                            {feedbackByTrace[m.response.trace_id].rating === 'up'
                              ? 'Đã đánh giá hữu ích'
                              : 'Đã ghi nhận góp ý'}
                          </span>
                        ) : (
                          <>
                            <button
                              type="button"
                              className="feedback-btn"
                              aria-label="Đánh giá câu trả lời hữu ích"
                              onClick={() => void submitFeedback(m.response!.trace_id, 'up')}
                            >
                              Hữu ích
                            </button>
                            <button
                              type="button"
                              className={`feedback-btn ${
                                downFeedbackTraceId === m.response.trace_id ? 'feedback-btn-active' : ''
                              }`}
                              aria-label="Báo cáo câu trả lời chưa ổn"
                              onClick={() => {
                                setDownFeedbackTraceId(
                                  downFeedbackTraceId === m.response!.trace_id
                                    ? null
                                    : m.response!.trace_id,
                                );
                                setFeedbackComment('');
                              }}
                            >
                              Chưa ổn
                            </button>
                          </>
                        )}
                      </span>
                    </div>
                    {downFeedbackTraceId === m.response.trace_id && (
                      <form
                        className="feedback-form"
                        onSubmit={(e) => {
                          e.preventDefault();
                          void submitFeedback(m.response!.trace_id, 'down', feedbackComment);
                        }}
                      >
                        <input
                          type="text"
                          className="feedback-input"
                          placeholder="Ghi chú ngắn (tùy chọn)..."
                          maxLength={500}
                          value={feedbackComment}
                          onChange={(e) => setFeedbackComment(e.target.value)}
                        />
                        <button type="submit" className="feedback-submit">
                          Gửi
                        </button>
                      </form>
                    )}
                  </>
                )}
              </div>
            ))
          )}

          {loading && (
            <div className="msg msg-assistant">
              <div className="assistant-label">Tư vấn viên</div>
              <div className="typing-bubble">
                <span className="typing-dots" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </span>
                <span className="typing-text">{friendlyLiveStatus(liveEvents)}</span>
                <span className="typing-timer tabular">{(elapsedMs / 1000).toFixed(1)}s</span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        <div className="composer-area">
          <form className="composer-box" onSubmit={onSubmit}>
            <textarea
              ref={textareaRef}
              rows={1}
              aria-label="Nhập tin nhắn tư vấn"
              placeholder="Mô tả nhu cầu hoặc gõ /size-advisor, /outfit-pairing, /checkout-guard..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
            />
            <div className="composer-bar">
              <span className="composer-hint">Enter để gửi · Shift + Enter xuống dòng</span>
              <button
                type="submit"
                className="send-btn"
                aria-label="Gửi tin nhắn"
                disabled={loading || !input.trim()}
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M12 19V5" />
                  <path d="m5 12 7-7 7 7" />
                </svg>
              </button>
            </div>
          </form>
        </div>
      </section>

      <aside className="side-panel" aria-label="Giỏ hàng và thanh toán">
        <header className="panel-header">
          <h2 className="panel-title">Giỏ hàng</h2>
          <span className="count-badge tabular">{itemCount}</span>
        </header>

        <div className="side-content">
          {cart.items.length === 0 ? (
            <div className="empty-cart">
              <div className="empty-cart-title">Giỏ hàng đang trống</div>
              <p className="muted">
                Chọn màu sắc, kích cỡ trên thẻ sản phẩm bên cạnh rồi bấm <strong>Thêm vào giỏ</strong>.
              </p>
            </div>
          ) : (
            <>
              <div className="cart-list">
                {cart.items.map((item) => (
                  <div key={item.sku_id} className="cart-item">
                    <div className="cart-item-top">
                      <span className="cart-item-name">{item.product_name}</span>
                      <span className="cart-item-price tabular">{formatVnd(item.line_total_vnd)}</span>
                    </div>
                    <div className="cart-item-sub">
                      Size {item.size} · {item.color} · còn {item.stock}
                    </div>
                    <div className="qty-controls">
                      <div className="qty-stepper">
                        <button
                          type="button"
                          className="stepper-btn"
                          aria-label={`Giảm số lượng ${item.product_name}`}
                          disabled={loading || item.qty <= 1}
                          onClick={() =>
                            void handleAction('update_cart_item', {
                              sku_id: item.sku_id,
                              qty: item.qty - 1,
                            })
                          }
                        >
                          −
                        </button>
                        <span className="qty-value tabular">{item.qty}</span>
                        <button
                          type="button"
                          className="stepper-btn"
                          aria-label={`Tăng số lượng ${item.product_name}`}
                          disabled={loading || item.qty >= item.stock}
                          onClick={() =>
                            void handleAction('update_cart_item', {
                              sku_id: item.sku_id,
                              qty: item.qty + 1,
                            })
                          }
                        >
                          +
                        </button>
                      </div>
                      <button
                        type="button"
                        className="remove-btn"
                        disabled={loading}
                        onClick={() =>
                          void handleAction('remove_cart_item', { sku_id: item.sku_id })
                        }
                      >
                        Xóa
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <div className="promo-row">
                <input
                  type="text"
                  aria-label="Mã giảm giá"
                  placeholder="Mã ưu đãi (WELCOME10)"
                  value={promoCode}
                  onChange={(e) => setPromoCode(e.target.value)}
                />
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={loading || !promoCode.trim()}
                  onClick={() => void handleAction('apply_promo', { code: promoCode.trim() })}
                >
                  Áp dụng
                </button>
              </div>

              <div className="totals">
                <div className="totals-row">
                  <span>Tạm tính</span>
                  <span className="tabular">{formatVnd(cart.subtotal_vnd)}</span>
                </div>
                <div className="totals-row">
                  <span>Giảm giá {cart.promo_code ? `(${cart.promo_code})` : ''}</span>
                  <span className="tabular discount-text">−{formatVnd(cart.discount_vnd)}</span>
                </div>
                <div className="totals-row">
                  <span>Vận chuyển (giả lập)</span>
                  <span className="tabular">
                    {cart.shipping_fee_vnd === 0 ? 'Miễn phí' : formatVnd(cart.shipping_fee_vnd)}
                  </span>
                </div>
                <div className="totals-row totals-grand">
                  <span>Tổng cộng</span>
                  <span className="tabular">{formatVnd(cart.total_vnd)}</span>
                </div>
              </div>

              {state === 'confirm' && cart.confirm_token ? (
                <div className="approval-card">
                  <div className="approval-title">Xác nhận đặt hàng (giả lập)</div>
                  <div className="checkout-fields">
                    <input
                      type="text"
                      aria-label="Tên người nhận"
                      value={customerName}
                      onChange={(e) => setCustomerName(e.target.value)}
                      placeholder="Tên người nhận"
                    />
                    <input
                      type="text"
                      aria-label="Số điện thoại"
                      value={customerPhone}
                      onChange={(e) => setCustomerPhone(e.target.value)}
                      placeholder="Số điện thoại"
                    />
                    <input
                      type="text"
                      aria-label="Địa chỉ giao hàng"
                      value={shippingAddress}
                      onChange={(e) => setShippingAddress(e.target.value)}
                      placeholder="Địa chỉ giao hàng"
                    />
                  </div>
                  <button
                    type="button"
                    className="btn btn-success btn-full"
                    disabled={loading}
                    onClick={() =>
                      void handleAction('confirm_payment', {
                        confirm_token: cart.confirm_token,
                      })
                    }
                  >
                    Xác nhận thanh toán · {formatVnd(cart.total_vnd)}
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  className="btn btn-primary btn-full"
                  disabled={loading}
                  onClick={() => void handleAction('proceed_to_checkout', {})}
                >
                  Tiến hành thanh toán
                </button>
              )}
            </>
          )}

          {lastOrder && (
            <div className="order-box">
              <div className="order-box-header">Đặt hàng thành công</div>
              <div className="order-kv">
                <span>Mã đơn</span>
                <span className="mono">{lastOrder.order_id}</span>
              </div>
              <div className="order-kv">
                <span>Trạng thái</span>
                <span>{lastOrder.status}</span>
              </div>
              <div className="order-kv">
                <span>Tổng tiền</span>
                <strong className="tabular">{formatVnd(lastOrder.total_vnd)}</strong>
              </div>
            </div>
          )}
        </div>
      </aside>

      {showDevTrace && (
        <Suspense fallback={<aside className="trace-panel" aria-label="Đang tải trace..." />}>
          <LiveTracePanel
            isRunning={loading}
            elapsedMs={elapsedMs}
            liveEvents={liveEvents}
            activeTrace={activeTrace}
          />
        </Suspense>
      )}

      {authState === 'reverify' && (
        <Suspense fallback={null}>
          <TurnstileGate mode="modal" onVerified={handleTurnstileVerified} />
        </Suspense>
      )}
    </div>
  );
}
