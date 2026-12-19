<script lang="ts">
    import type { Solver } from '#lib/data.ts';
    import { dash, stroke } from '#lib/solverStyle.ts';

    let { solver }: { solver: Solver } = $props();
</script>

<span class="key">
    <svg width="26" height="8" viewBox="0 0 26 8" aria-hidden="true">
        <line
            x1="2"
            y1="4"
            x2="24"
            y2="4"
            stroke={stroke(solver)}
            stroke-width="1.5"
            stroke-linecap="round"
            stroke-dasharray={dash(solver)}
        />
    </svg>
    {solver}
</span>

<style>
    .key {
        white-space: nowrap;
    }
    svg {
        vertical-align: middle;
    }
</style>
