'use client';
import { useEffect, useRef } from 'react';
import { useTheme, useDensity } from './preferences';
import * as echarts from 'echarts/core';
import { LineChart, BarChart, ScatterChart } from 'echarts/charts';
import { GridComponent, TooltipComponent, LegendComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import type { EChartsCoreOption } from 'echarts/core';
echarts.use([
  LineChart,
  BarChart,
  ScatterChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  CanvasRenderer,
]);
export function Chart({
  option,
  label,
  height = 240,
  onClick,
}: {
  option: EChartsCoreOption;
  label: string;
  height?: number;
  onClick?: (value: unknown) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const clickRef = useRef(onClick);
  useEffect(() => {
    clickRef.current = onClick;
  }, [onClick]);
  const [, , theme] = useTheme();
  const [density] = useDensity();
  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current, undefined, { renderer: 'canvas' });
    chart.on('click', (value) => clickRef.current?.(value));
    const css = getComputedStyle(document.documentElement);
    const token = (name: string) => css.getPropertyValue(name).trim();
    const font = density === 'large' ? 16 : 14;
    function semantic(value: unknown): unknown {
      if (Array.isArray(value)) return value.map(semantic);
      if (value && typeof value === 'object')
        return Object.fromEntries(
          Object.entries(value).map(([k, v]) => [
            k,
            k === 'fontSize'
              ? Math.max(13, Number(v) || font)
              : k === 'color' &&
                  typeof v === 'string' &&
                  /^#(?:9baebf|9baebf|a1b3c4|7d8b99|91a4b7|657c90)/i.test(v)
                ? token('--chart-text')
                : semantic(v),
          ])
        );
      if (typeof value === 'string')
        return (
          (
            {
              '#4b9eaa': token('--chart-1'),
              '#45c8bc': token('--chart-1'),
              '#71a5eb': token('--chart-2'),
              '#819eb2': token('--chart-2'),
              '#d8af6c': token('--chart-3'),
              '#c9a56c': token('--chart-3'),
              '#7c889330': token('--chart-grid'),
              '#7c889324': token('--chart-grid'),
            } as Record<string, string>
          )[value] || value
        );
      return value;
    }
    chart.setOption(
      semantic({
        backgroundColor: 'transparent',
        animation: false,
        color: [token('--chart-1'), token('--chart-3'), token('--chart-2'), token('--chart-4')],
        textStyle: { color: token('--chart-text'), fontFamily: 'Inter', fontSize: font },
        grid: { left: 68, right: 65, top: 48, bottom: 52 },
        ...option,
        legend: {
          top: 6,
          left: 'center',
          textStyle: { color: token('--chart-text'), fontSize: font },
          ...((option.legend as object) || {}),
        },
        tooltip: {
          trigger: 'axis',
          backgroundColor: token('--panel'),
          borderColor: token('--border'),
          textStyle: { color: token('--text'), fontSize: font },
          ...((option.tooltip as object) || {}),
        },
      }) as EChartsCoreOption
    );
    const obs = new ResizeObserver(() => chart.resize());
    obs.observe(ref.current);
    return () => {
      obs.disconnect();
      chart.dispose();
    };
  }, [option, theme, density]);
  return (
    <div
      ref={ref}
      role="img"
      aria-label={label}
      style={{ height: height < 180 ? 180 : Math.max(280, height), width: '100%' }}
    />
  );
}
export const axis = {
  axisLine: { lineStyle: { color: '#7c889330' } },
  axisLabel: { color: '#7d8b99', fontSize: 14 },
  splitLine: { lineStyle: { color: '#7c889324' } },
};
