import { sameRegion } from '@/utils/format'

const FONT = '"DIN Alternate", "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif'

const tooltip = {
  backgroundColor: '#1a1d24',
  borderColor: 'rgba(255,255,255,0.08)',
  textStyle: { color: '#e7ebf0', fontSize: 12, fontFamily: FONT },
}

const axisLabel = { color: '#8b93a1', fontSize: 11, fontFamily: FONT }
const splitLine = { lineStyle: { color: 'rgba(255,255,255,0.06)' } }

export function trendOption(rows) {
  return {
    tooltip: { ...tooltip, trigger: 'axis' },
    grid: { left: 8, right: 16, top: 24, bottom: 8, containLabel: true },
    xAxis: {
      type: 'category',
      data: rows.map((row) => row.label),
      axisLabel,
      axisLine: { lineStyle: { color: 'rgba(255,255,255,0.12)' } },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLabel,
      splitLine,
    },
    series: [
      {
        name: '比赛数',
        type: 'line',
        smooth: true,
        data: rows.map((row) => row.value),
        showSymbol: rows.length < 18,
        symbolSize: 7,
        lineStyle: { width: 2, color: '#00d4c8' },
        itemStyle: { color: '#00d4c8' },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(0,212,200,0.32)' },
              { offset: 1, color: 'rgba(0,212,200,0.02)' },
            ],
          },
        },
      },
    ],
  }
}

export function pieOption(rows, active) {
  return {
    tooltip: { ...tooltip, trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: {
      bottom: 0,
      type: 'scroll',
      textStyle: { color: '#8b93a1', fontFamily: FONT },
    },
    series: [
      {
        type: 'pie',
        radius: ['46%', '70%'],
        center: ['50%', '44%'],
        label: { color: '#c8cdd4', fontFamily: FONT, formatter: '{b}\n{d}%' },
        itemStyle: { borderColor: '#1a1d24', borderWidth: 2 },
        data: rows.map((row, index) => ({
          name: row.name,
          value: row.value,
          code: row.code,
          itemStyle: {
            color: ['#00d4c8', '#3d8bfd', '#f0c14b', '#ff5d6c', '#a78bfa', '#2fce7c'][index % 6],
            opacity: !active || active === 'All' || sameRegion(row.code, active) || sameRegion(row.name, active) ? 1 : 0.28,
          },
        })),
      },
    ],
  }
}

export function mapBarOption(rows) {
  return {
    tooltip: { ...tooltip, trigger: 'axis' },
    grid: { left: 8, right: 12, top: 20, bottom: 4, containLabel: true },
    xAxis: {
      type: 'category',
      data: rows.map((row) => row.name),
      axisLabel: { ...axisLabel, rotate: rows.length > 6 ? 28 : 0 },
      axisLine: { lineStyle: { color: 'rgba(255,255,255,0.12)' } },
    },
    yAxis: { type: 'value', minInterval: 1, axisLabel, splitLine },
    series: [
      {
        name: '使用次数',
        type: 'bar',
        data: rows.map((row) => row.value),
        barMaxWidth: 28,
        itemStyle: { color: '#00d4c8', borderRadius: [4, 4, 0, 0] },
      },
    ],
  }
}

export function rankBarOption(rows) {
  const list = rows.slice(0, 10)
  return {
    tooltip: { ...tooltip, trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 8, right: 24, top: 12, bottom: 8, containLabel: true },
    xAxis: { type: 'value', axisLabel, splitLine },
    yAxis: {
      type: 'category',
      inverse: true,
      data: list.map((row) => row.name),
      axisLabel: { ...axisLabel, color: '#d5dae2', width: 88, overflow: 'truncate' },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    series: [
      {
        name: '积分',
        type: 'bar',
        data: list.map((row) => row.points ?? 0),
        barWidth: 12,
        itemStyle: { color: '#00d4c8', borderRadius: [0, 4, 4, 0] },
      },
    ],
  }
}

export function realtimeLineOption(series) {
  const hasViewers = series.some((item) => item.viewers != null)
  const lines = [
    {
      name: '进行中',
      type: 'line',
      smooth: true,
      showSymbol: series.length < 2,
      data: series.map((item) => item.live ?? 0),
      lineStyle: { color: '#00d4c8', width: 2 },
      itemStyle: { color: '#00d4c8' },
      areaStyle: { color: 'rgba(0,212,200,0.14)' },
    },
  ]
  if (hasViewers) {
    lines.push({
      name: '热度',
      type: 'line',
      smooth: true,
      showSymbol: false,
      yAxisIndex: 1,
      data: series.map((item) => item.viewers ?? 0),
      lineStyle: { color: '#f0c14b', width: 2 },
      itemStyle: { color: '#f0c14b' },
    })
  }
  return {
    tooltip: { ...tooltip, trigger: 'axis' },
    legend: hasViewers
      ? { data: ['进行中', '热度'], top: 0, textStyle: { color: '#8b93a1', fontFamily: FONT } }
      : undefined,
    grid: { left: 8, right: 16, top: hasViewers ? 32 : 18, bottom: 8, containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: series.map((item) => item.label),
      axisLabel,
    },
    yAxis: hasViewers
      ? [
          { type: 'value', minInterval: 1, axisLabel, splitLine },
          { type: 'value', axisLabel, splitLine: { show: false } },
        ]
      : { type: 'value', minInterval: 1, axisLabel, splitLine },
    series: lines,
  }
}

export function gaugeOption(value) {
  const current = Number(value) || 0
  const max = Math.max(8, current * 2)
  return {
    series: [
      {
        type: 'gauge',
        min: 0,
        max,
        radius: '88%',
        center: ['50%', '56%'],
        progress: { show: true, width: 12, itemStyle: { color: '#00d4c8' } },
        axisLine: { lineStyle: { width: 12, color: [[1, '#2a3140']] } },
        axisTick: { show: false },
        splitLine: { length: 8, lineStyle: { color: '#5e6674', width: 1 } },
        axisLabel: { color: '#8b93a1', distance: 14, fontSize: 10 },
        pointer: { itemStyle: { color: '#00d4c8' }, width: 4 },
        anchor: { show: true, size: 8, itemStyle: { color: '#00d4c8' } },
        title: { offsetCenter: [0, '72%'], color: '#8b93a1', fontSize: 12, fontFamily: FONT },
        detail: {
          valueAnimation: true,
          offsetCenter: [0, '46%'],
          color: '#e7ebf0',
          fontSize: 28,
          fontFamily: FONT,
          formatter: '{value}',
        },
        data: [{ value: current, name: '进行中比赛' }],
      },
    ],
  }
}

export function radarOption(indicators, series) {
  const palette = ['#00d4c8', '#f0c14b']
  return {
    tooltip: { ...tooltip },
    legend: series.length > 1
      ? { bottom: 0, textStyle: { color: '#c8cdd4', fontFamily: FONT }, data: series.map((item) => item.name) }
      : undefined,
    radar: {
      indicator: indicators.map((item) => ({ name: item.name, max: item.max || 100 })),
      center: ['50%', series.length > 1 ? '46%' : '52%'],
      radius: series.length > 1 ? '62%' : '66%',
      axisName: { color: '#c8cdd4', fontFamily: FONT, fontSize: 12 },
      splitLine: { lineStyle: { color: 'rgba(255,255,255,0.08)' } },
      splitArea: { areaStyle: { color: ['rgba(0,212,200,0.04)', 'rgba(255,255,255,0.02)'] } },
      axisLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } },
    },
    series: [
      {
        type: 'radar',
        data: series.map((item, index) => ({
          name: item.name || `选手${index + 1}`,
          value: item.values,
          symbolSize: 5,
          lineStyle: { color: palette[index % palette.length], width: 2 },
          itemStyle: { color: palette[index % palette.length] },
          areaStyle: { color: index === 0 ? 'rgba(0,212,200,0.22)' : 'rgba(240,193,75,0.16)' },
        })),
      },
    ],
  }
}
