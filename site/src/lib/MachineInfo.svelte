<script lang="ts">
    import { machine } from '#lib/machine.ts';

    const rows: [string, string][] = [
        ['cpu', machine.cpu],
        ['cores', `${machine.cores} cores, ${machine.threads} threads`],
        ['memory', `${machine.memoryGib} GiB`],
        ['os', machine.os],
        ['kernel', machine.kernel],
        ['compiler', machine.compiler],
        ['governor', `${machine.governor}, turbo ${machine.turbo}`],
        ['pinned core', `cpu ${machine.pinnedCpu}, ${machine.pinnedMhz} MHz max`]
    ];
</script>

<dl>
    {#each rows as [label, value] (label)}
        <dt>{label}</dt>
        <dd>{value}</dd>
    {/each}
</dl>

<style>
    dl {
        display: grid;
        grid-template-columns: max-content 1fr;
        gap: 0.15rem 1.5rem;
        margin: 0;
        font-size: 0.85rem;
    }
    dt {
        color: var(--text-4);
    }
    dd {
        margin: 0;
        color: var(--text-1);
    }
</style>
