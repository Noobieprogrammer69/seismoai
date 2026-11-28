import type { Metadata } from 'next';
import { Providers } from '../components/providers';
import 'maplibre-gl/dist/maplibre-gl.css';
import '@fontsource/inter/400.css';
import '@fontsource/inter/500.css';
import '@fontsource/inter/600.css';
import '@fontsource/ibm-plex-mono/400.css';
import '@fontsource/ibm-plex-mono/500.css';
import './globals.css';
export const metadata: Metadata = {
  title: 'SeismoAI | Seismic Research Observatory',
  description:
    'Experimental earthquake monitoring, probabilistic forecasting and reproducible seismic research for the Philippines.',
};
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{__html:`try{var t=localStorage.getItem('seismoai-theme')||'system';var r=t==='system'?(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light'):t;document.documentElement.dataset.theme=r;document.documentElement.style.colorScheme=r;document.documentElement.dataset.density=localStorage.getItem('seismoai-density')||'comfortable'}catch(e){}`}}/></head>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
