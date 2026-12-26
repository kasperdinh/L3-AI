import React, { useEffect, useRef } from 'react';

declare global {
  interface Window {
    turnstile?: {
      render: (container: HTMLElement, options: Record<string, unknown>) => string;
      reset: (widgetId: string) => void;
      remove: (widgetId: string) => void;
    };
  }
}

const SITE_KEY = ((import.meta as ImportMeta & { env?: Record<string, string> }).env?.VITE_TURNSTILE_SITE_KEY || '').trim();

interface Props {
  onToken: (token: string | null) => void;
  resetSignal: number;
}

export const TurnstileWidget: React.FC<Props> = ({ onToken, resetSignal }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const widgetIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (!SITE_KEY) return;
    let timer: number | undefined;

    const mount = () => {
      if (!containerRef.current || !window.turnstile || widgetIdRef.current) return;
      widgetIdRef.current = window.turnstile.render(containerRef.current, {
        sitekey: SITE_KEY,
        theme: 'auto',
        size: 'flexible',
        callback: (token: string) => onToken(token),
        'expired-callback': () => onToken(null),
        'error-callback': () => onToken(null),
      });
    };

    mount();
    if (!widgetIdRef.current) {
      timer = window.setInterval(() => {
        if (window.turnstile) {
          mount();
          if (widgetIdRef.current && timer) window.clearInterval(timer);
        }
      }, 250);
    }

    return () => {
      if (timer) window.clearInterval(timer);
      if (widgetIdRef.current && window.turnstile) {
        try {
          window.turnstile.remove(widgetIdRef.current);
        } catch {
          // ignore
        }
        widgetIdRef.current = null;
      }
    };
  }, [onToken]);

  useEffect(() => {
    if (resetSignal > 0 && widgetIdRef.current && window.turnstile) {
      onToken(null);
      try {
        window.turnstile.reset(widgetIdRef.current);
      } catch {
        // ignore
      }
    }
  }, [resetSignal, onToken]);

  if (!SITE_KEY) return null;
  return <div ref={containerRef} style={{ marginTop: 6 }} />;
};

export const isTurnstileSiteKeySet = Boolean(SITE_KEY);
