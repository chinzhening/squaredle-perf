<script lang="ts">
    import * as Plot from '@observablehq/plot';
    import type { Attachment } from 'svelte/attachments';
    import { commitUrl, type Point, type Series } from '#lib/data.ts';

    type Row = Point & { index: number };

    let { series }: { series: Series } = $props();
    let width = $state(0);

    function labelledTicks(count: number, room: number): number[] {
        const last = count - 1;
        const labels = Math.min(count, Math.max(2, Math.floor(room / 90)));
        const spread = Array.from({ length: labels }, (_, i) =>
            Math.round((i * last) / Math.max(labels - 1, 1))
        );
        return [...new Set(spread)];
    }

    const draw: Attachment<HTMLDivElement> = (host) => {
        if (width === 0) return;
        const rows: Row[] = series.points.map((point, index) => ({ ...point, index }));
        const last = rows.length - 1;
        const chart = Plot.plot({
            width,
            height: 190,
            marginLeft: 44,
            style: {
                background: 'transparent',
                color: 'var(--text-1)',
                fontSize: '11px',
                overflow: 'visible'
            },
            x: {
                label: null,
                domain: [-0.3, last + 0.3],
                ticks: labelledTicks(rows.length, width),
                tickFormat: (index: number) => rows[index]?.commit.slice(0, 7) ?? ''
            },
            y: { label: series.unit, grid: true, nice: true, zero: true },
            marks: [
                Plot.lineY(rows, {
                    x: 'index',
                    y: 'value',
                    stroke: 'var(--series)',
                    strokeWidth: 1.5
                }),
                Plot.dot(rows, { x: 'index', y: 'value', r: 3, stroke: 'var(--series)' }),
                Plot.dot([rows[last]], {
                    x: 'index',
                    y: 'value',
                    r: 4.5,
                    fill: 'var(--series)',
                    stroke: 'var(--series)'
                }),
                Plot.dot(rows, {
                    x: 'index',
                    y: 'value',
                    r: 9,
                    fill: 'transparent',
                    stroke: 'none',
                    href: (row: Row) => commitUrl(row.commit),
                    target: '_blank'
                }),
                Plot.tip(
                    rows,
                    Plot.pointerX({
                        x: 'index',
                        y: 'value',
                        fill: 'var(--surface-1)',
                        lineWidth: 16,
                        stroke: 'var(--text-4)',
                        title: (row: Row) =>
                            `${row.commit.slice(0, 7)}  ${row.subject}\n${row.value.toFixed(3)} ${series.unit}`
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
        position: relative;
        width: 100%;
    }
    .chart:hover {
        z-index: 10;
    }
    .chart :global(svg) {
        display: block;
    }
    .chart :global(a) {
        cursor: pointer;
    }
</style>
