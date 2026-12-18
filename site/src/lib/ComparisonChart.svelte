<script lang="ts">
    import * as Plot from '@observablehq/plot';
    import type { Attachment } from 'svelte/attachments';
    import type { Solver, SolveRow } from '#lib/data.ts';
    import { time } from '#lib/format.ts';

    interface Dot {
        solver: string;
        board: string;
        size: number;
        value: number;
        lo: number;
        hi: number;
        half: number;
    }

    let {
        rows,
        solvers,
        spreads,
        relative = false
    }: {
        rows: SolveRow[];
        solvers: Solver[];
        spreads: Record<string, Partial<Record<Solver, number>>>;
        relative?: boolean;
    } = $props();
    let width = $state(0);

    const draw: Attachment<HTMLDivElement> = (host) => {
        if (width === 0) return;
        const dots: Dot[] = rows
            .flatMap((row) =>
                solvers.map((solver) => {
                    const raw = row.values[solver];
                    const base = row.values.sparse;
                    const value = relative ? (raw && base ? raw / base : NaN) : (raw ?? NaN);
                    // The spread is the range of the runs over their median, so the bar on
                    // hover is half of it either side. A ratio carries the spread of both sides.
                    const own = spreads[row.board]?.[solver] ?? 0;
                    const other = relative ? (spreads[row.board]?.sparse ?? 0) : 0;
                    const half = Math.min((own + other) / 2, 0.9);
                    return {
                        solver,
                        board: row.board,
                        size: row.size,
                        value,
                        lo: value * (1 - half),
                        hi: value * (1 + half),
                        half
                    };
                })
            )
            .filter((dot) => Number.isFinite(dot.size) && Number.isFinite(dot.value));
        if (dots.length === 0) return;
        const sizes = [...new Set(dots.map((dot) => dot.size))].sort((a, b) => a - b);
        const last = sizes.at(-1) ?? 0;
        const values = dots.map((dot) => dot.value);
        const low = Math.floor(Math.log10(Math.min(...values)));
        const high = Math.max(Math.ceil(Math.log10(Math.max(...values))), low + 1);
        const decades = Array.from({ length: high - low + 1 }, (_, i) => 10 ** (low + i));
        const around = [
            Math.min(0.9, Math.min(...values) - 0.02),
            Math.max(1.1, Math.max(...values) + 0.02)
        ];

        const marks = solvers.flatMap((solver, index) => {
            const own = dots.filter((dot) => dot.solver === solver);
            const colour = `var(--solver-${solver})`;
            const shift = (index - (solvers.length - 1) / 2) * 5;
            const end = own.filter((dot) => dot.size === last);
            const mean = end.reduce((sum, dot) => sum + dot.value, 0) / Math.max(end.length, 1);
            return [
                Plot.lineY(
                    own,
                    Plot.groupX(
                        { y: 'mean' },
                        { x: 'size', y: 'value', stroke: colour, strokeWidth: 1.5, dx: shift }
                    )
                ),
                Plot.dot(own, {
                    x: 'size',
                    y: 'value',
                    r: 3,
                    fill: colour,
                    stroke: colour,
                    dx: shift
                }),
                Plot.text(end.length ? [{ size: last, value: mean, solver }] : [], {
                    x: 'size',
                    y: 'value',
                    text: 'solver',
                    fill: colour,
                    dx: 10 + shift,
                    textAnchor: 'start'
                })
            ];
        });
        const baseline = relative
            ? [Plot.ruleY([1], { stroke: 'var(--solver-sparse)', strokeWidth: 1.5 })]
            : [];

        const chart = Plot.plot({
            width,
            height: 220,
            marginLeft: 48,
            marginRight: 56,
            style: {
                background: 'transparent',
                color: 'var(--text-1)',
                fontSize: '11px',
                overflow: 'visible'
            },
            x: {
                label: 'board_size',
                domain: [Math.min(...sizes) - 0.4, last + 0.4],
                ticks: sizes,
                tickFormat: (n: number) => `${n}`
            },
            y: relative
                ? {
                      label: 'time ÷ sparse',
                      grid: true,
                      domain: around,
                      tickFormat: (value: number) => `${value.toFixed(2)}×`
                  }
                : {
                      type: 'log',
                      label: 'ms',
                      grid: true,
                      domain: [10 ** low, 10 ** high],
                      ticks: decades,
                      tickFormat: (value: number) => `${value}`
                  },
            marks: [
                ...baseline,
                ...marks,
                // The spread of the point under the cursor, drawn only on hover.
                Plot.ruleX(
                    dots,
                    Plot.pointer({
                        px: 'size',
                        py: 'value',
                        x: 'size',
                        y1: 'lo',
                        y2: 'hi',
                        stroke: 'var(--text-2)',
                        strokeWidth: 1.5
                    })
                ),
                Plot.tip(
                    dots,
                    Plot.pointer({
                        x: 'size',
                        y: 'value',
                        fill: 'var(--surface-1)',
                        lineWidth: 16,
                        stroke: 'var(--text-4)',
                        title: (dot: Dot) => {
                            const range = dot.half > 0 ? ` ±${(dot.half * 100).toFixed(0)}%` : '';
                            return relative
                                ? `${dot.solver} · ${dot.board}\n${dot.value.toFixed(3)}× sparse${range}`
                                : `${dot.solver} · ${dot.board}\n${time(dot.value)} ms${range}`;
                        }
                    })
                )
            ]
        });
        host.append(chart);
        return () => chart.remove();
    };
</script>

<div class="chart" bind:clientWidth={width} {@attach draw}></div>

<style>
    .chart {
        width: 100%;
        position: relative;
    }
    .chart:hover {
        z-index: 10;
    }
</style>
