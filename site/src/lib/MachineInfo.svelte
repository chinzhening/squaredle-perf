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

<details>
    <summary>Machine details</summary>
    <dl>
        {#each rows as [label, value] (label)}
            <dt>{label}</dt>
            <dd>{value}</dd>
        {/each}
    </dl>
</details>

<style>
    details {
        margin: 0 0 1rem;
        font-size: 0.85rem;
        color: var(--text-2);
    }
    summary {
        cursor: pointer;
    }
    dl {
        display: grid;
        grid-template-columns: max-content 1fr;
        gap: 0.15rem 1.5rem;
        margin: 0.5rem 0 0;
    }
    dt {
        color: var(--text-4);
    }
    dd {
        margin: 0;
        color: var(--text-1);
    }
</style>
