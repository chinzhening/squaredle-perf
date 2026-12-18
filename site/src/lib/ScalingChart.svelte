<script lang="ts">
    import * as Plot from '@observablehq/plot';
    import type { Attachment } from 'svelte/attachments';
    import { boardSize, type Entry } from '#lib/data.ts';

    interface Row {
        board: string;
        size: number;
        value: number;
    }

    let { entries }: { entries: Entry[] } = $props();
    let width = $state(0);

    const draw: Attachment<HTMLDivElement> = (host) => {
        if (width === 0) return;
        const rows: Row[] = entries
            .map((entry) => ({
                board: entry.series.board,
                size: boardSize(entry.series.board),
                value: entry.latest.value
            }))
            .filter((row) => Number.isFinite(row.size));
        if (rows.length === 0) return;
        const unit = entries[0]?.series.unit ?? 'ms';
        const sizes = [...new Set(rows.map((row) => row.size))];
        const chart = Plot.plot({
            width,
            height: 240,
            marginLeft: 44,
            style: {
                background: 'transparent',
                color: 'var(--text-1)',
                fontSize: '11px',
                overflow: 'visible'
            },
            x: {
                label: 'board_size',
                domain: [Math.min(...sizes) - 0.4, Math.max(...sizes) + 0.4],
                ticks: sizes,
                tickFormat: (n: number) => `${n}`
            },
            y: { label: unit, grid: true, nice: true, zero: true },
            marks: [
                Plot.lineY(
                    rows,
                    Plot.groupX(
                        { y: 'mean' },
                        { x: 'size', y: 'value', stroke: 'var(--series)', strokeWidth: 1.5 }
                    )
                ),
                Plot.dot(rows, {
                    x: 'size',
                    y: 'value',
                    r: 4,
                    fill: 'var(--series)',
                    stroke: 'var(--series)'
                }),
                Plot.tip(
                    rows,
                    Plot.pointer({
                        x: 'size',
                        y: 'value',
                        fill: 'var(--surface-1)',
                        lineWidth: 16,
                        stroke: 'var(--text-4)',
                        title: (row: Row) => `${row.board}\n${row.value.toFixed(3)} ${unit}`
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
</style>
