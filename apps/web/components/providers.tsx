'use client';
import { useState, useEffect } from 'react';
import { useTheme, useDensity } from './preferences';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { staleTime: 60000, retry: 1, refetchOnWindowFocus: false, refetchInterval: 60000 },
        },
      })
  );
  const [, , resolved] = useTheme();
  const [density] = useDensity();
  useEffect(() => {
    document.documentElement.dataset.theme = resolved;
    document.documentElement.style.colorScheme = resolved;
  }, [resolved]);
  useEffect(() => {
    document.documentElement.dataset.density = density;
  }, [density]);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
