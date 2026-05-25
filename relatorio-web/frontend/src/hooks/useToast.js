import { useState, useRef, useCallback } from 'react';

export default function useToast() {
  const [toasts, setToasts] = useState([]);
  const idRef = useRef(0);

  const push = useCallback((opts) => {
    const id = ++idRef.current;
    const t = { id, kind: 'info', duration: 3800, ...opts };
    setToasts((prev) => [...prev, t]);
    if (t.duration > 0) {
      setTimeout(() => {
        setToasts((prev) => prev.filter((x) => x.id !== id));
      }, t.duration);
    }
    return id;
  }, []);

  const dismiss = useCallback((id) => {
    setToasts((prev) => prev.filter((x) => x.id !== id));
  }, []);

  return { toasts, push, dismiss };
}
