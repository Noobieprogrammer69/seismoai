import { Dashboard } from '@/components/dashboard';
import { notFound } from 'next/navigation';
const sections = [
  'map',
  'assistant',
  'competition',
  'countries',
  'quality',
  'underground',
  'tectonics',
  'learn',
  'glossary',
  'forecasting',
  'historical',
  'aftershocks',
  'anomalies',
  'faults',
  'stations',
  'research',
  'comparison',
  'backtesting',
  'data',
  'system',
  'settings',
  'methodology',
  'location',
  'upgrade',
  'replay',
  'journal',
  'performance',
];
export function generateStaticParams() {
  return sections.map((section) => ({ section }));
}
export default async function Page({ params }: { params: Promise<{ section: string }> }) {
  const { section } = await params;
  if (!sections.includes(section)) notFound();
  return <Dashboard section={section} />;
}
