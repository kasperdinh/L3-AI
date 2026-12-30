import { useCallback, useState } from 'react';
import { verifyTurnstile } from '../api';
import { TurnstileWidget, isTurnstileSiteKeySet } from './TurnstileWidget';

interface TurnstileGateProps {
  mode: 'entry' | 'modal';
  onVerified: () => void;
}

export function TurnstileGate({ mode, onVerified }: TurnstileGateProps) {
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resetSignal, setResetSignal] = useState(0);

  const handleToken = useCallback(
    async (token: string | null) => {
      if (!token) return;
      setVerifying(true);
      setError(null);
      try {
        await verifyTurnstile(token);
        onVerified();
      } catch (err) {
        const message =
          err instanceof Error
            ? err.message
            : 'Không thể xác thực bảo mật. Vui lòng thử lại.';
        setError(message);
        setResetSignal((n) => n + 1);
      } finally {
        setVerifying(false);
      }
    },
    [onVerified],
  );

  const handleRetry = () => {
    setError(null);
    setResetSignal((n) => n + 1);
  };

  const title =
    mode === 'modal'
      ? 'Xác nhận lại để tiếp tục'
      : 'Xác thực nhanh trước khi bắt đầu';
  const description =
    mode === 'modal'
      ? 'Phiên xác thực đã hết hạn. Bạn chỉ cần xác nhận một lần này để tiếp tục cuộc trò chuyện.'
      : 'Bạn chỉ cần xác nhận một lần khi vào trang. Sau đó có thể trò chuyện liên tục mà không bị gián đoạn.';

  return (
    <div
      className={mode === 'modal' ? 'turnstile-gate-overlay' : 'turnstile-gate-page'}
      role={mode === 'modal' ? 'dialog' : 'main'}
      aria-modal={mode === 'modal' ? true : undefined}
      aria-labelledby="turnstile-gate-title"
    >
      <div className="turnstile-gate-card">
        <div className="turnstile-gate-brand">
          <div className="brand-mark" aria-hidden="true">A</div>
          <span className="turnstile-gate-brand-name">Mini AI Sales &amp; Advisory</span>
        </div>

        <h1 id="turnstile-gate-title" className="turnstile-gate-title">
          {title}
        </h1>
        <p className="turnstile-gate-desc">{description}</p>

        <div className="turnstile-gate-box">
          {isTurnstileSiteKeySet ? (
            <TurnstileWidget
              onToken={handleToken}
              resetSignal={resetSignal}
              size="normal"
              theme="light"
            />
          ) : (
            <p className="turnstile-gate-error">
              Chưa cấu hình khóa Cloudflare Turnstile ở frontend (`VITE_TURNSTILE_SITE_KEY`).
            </p>
          )}
        </div>

        {verifying && (
          <div className="turnstile-gate-status" aria-live="polite">
            <span className="typing-dots" aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span>Đang xác thực phiên truy cập...</span>
          </div>
        )}

        {error && (
          <div className="turnstile-gate-error-box" role="alert">
            <span>{error}</span>
            <button type="button" className="btn btn-secondary btn-sm" onClick={handleRetry}>
              Thử lại
            </button>
          </div>
        )}

        <p className="turnstile-gate-footnote">
          Bảo vệ bởi Cloudflare Turnstile · Xác thực có hiệu lực trong 1 giờ
        </p>
      </div>
    </div>
  );
}
