<script lang="ts">
    import Chart from '#lib/Chart.svelte';
    import ExternalLink from '#lib/ExternalLink.svelte';
    import MachineInfo from '#lib/MachineInfo.svelte';
    import ScalingChart from '#lib/ScalingChart.svelte';
    import ThemeToggle from '#lib/ThemeToggle.svelte';
    import { commitUrl, groupSeries, type Point } from '#lib/data.ts';
    import { ms, percent } from '#lib/format.ts';
    import type { PageData } from './$types';

    let { data }: { data: PageData } = $props();
    const dataset = $derived(data.dataset);
    const groups = $derived(dataset ? groupSeries(dataset, 'load_and_solve') : []);

    function noise(point: Point): string {
        const value = point.spread ?? point.cv;
        return value === null ? '–' : percent(value);
    }
</script>

<svelte:head>
    <title>squaredle-perf</title>
    <meta name="description" content="Benchmark history of the Squaredle solver" />
</svelte:head>

<main>
    <header>
        <h1>squaredle-perf</h1>
        <ThemeToggle />
    </header>

    {#if !dataset}
        <p class="muted">No data yet. Run <code>make series</code> and build again.</p>
    {:else}
        <p class="muted">
            Squaredle Solver benchmark history. Measured on {dataset.machine.cpu}, with other
            details provided at the bottom of the page. Benchmarks are ran by hand, so not every
            commit is tracked.
        </p>

        {#each groups as group (group.name)}
            <section>
                <h2>{group.name}</h2>

                {#if group.shared}
                    <p class="muted latest">
                        Latest commit
                        <ExternalLink href={commitUrl(group.shared.commit)}
                            >{group.shared.commit.slice(0, 7)}</ExternalLink
                        >
                        {group.shared.subject} · {group.shared.date.slice(0, 10)}
                    </p>
                {/if}

                <p class="muted note">
                    The chart shows how the latest commit scales with board size. Next to it, the
                    table lists the latest runtime of each board against the runtimes for the
                    previous commit.
                </p>

                <div class="panel">
                    <figure class="scaling">
                        <figcaption>Runtime by board size</figcaption>
                        <ScalingChart entries={group.entries} />
                    </figure>

                    <table>
                        <thead>
                            <tr>
                                <th>board</th>
                                <th class="num">latest ({group.entries[0]?.series.unit})</th>
                                <th class="num">vs prev</th>
                                <th class="num">noise</th>
                                {#if !group.shared}
                                    <th>commit</th>
                                {/if}
                            </tr>
                        </thead>
                        <tbody>
                            {#each group.entries as entry (entry.key)}
                                <tr>
                                    <td>{entry.board}</td>
                                    <td class="num">{ms(entry.latest.value)}</td>
                                    <td class="num">
                                        {entry.previous
                                            ? percent(
                                                  entry.latest.value / entry.previous.value - 1,
                                                  true
                                              )
                                            : '–'}
                                    </td>
                                    <td class="num">
                                        {noise(entry.latest)}
                                    </td>
                                    {#if !group.shared}
                                        <td>
                                            <ExternalLink href={commitUrl(entry.latest.commit)}
                                                >{entry.latest.commit.slice(0, 7)}</ExternalLink
                                            >
                                        </td>
                                    {/if}
                                </tr>
                            {/each}
                        </tbody>
                    </table>
                </div>

                <p class="muted note">
                    noise is the variance in repeated measurements of the benchmark in the same
                    commit.
                </p>

                <div class="charts">
                    {#each group.entries as entry (entry.key)}
                        <figure>
                            <figcaption>{entry.board}</figcaption>
                            <Chart series={entry.series} />
                        </figure>
                    {/each}
                </div>

                <p class="muted note">runtimes for each board over the past few commits.</p>
            </section>
        {/each}

        <section>
            <h2>Machine</h2>
            <p class="muted note">
                Every number on this page was measured on my Dell Inspiron 15 Laptop, pinned to a
                single core using `taskset` and ran with the performance governor.
            </p>

            <MachineInfo />
        </section>

        <footer class="muted">
            Updated {dataset.generated_at.slice(0, 10)}.
            <a href="https://github.com/chinzhening/squaredle-solver" rel="noreferrer">Solver</a>
            ·
            <a href="https://github.com/chinzhening/squaredle-perf" rel="noreferrer">Source</a>
        </footer>
    {/if}
</main>

<style>
    main {
        max-width: 64rem;
        margin: 0 auto;
        padding: 1.5rem;
    }
    header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding-bottom: 1rem;
        border-bottom: 1px solid var(--border);
    }
    h1 {
        font-family: ui-monospace, monospace;
        font-size: 1rem;
        font-weight: 500;
    }
    h2 {
        margin: 2rem 0 0.75rem;
        font-family: ui-monospace, monospace;
        font-size: 0.85rem;
        font-weight: 500;
        color: var(--text-2);
    }
    .muted {
        color: var(--text-2);
    }
    .latest {
        margin: 0 0 0.75rem;
        font-size: 0.85rem;
    }
    .note {
        max-width: 48rem;
        margin: 0.75rem 0;
        font-size: 0.85rem;
    }
    .panel {
        display: grid;
        grid-template-columns: minmax(0, 32rem) minmax(0, 1fr);
        border: 1px solid var(--border);
        border-radius: 0.25rem;
    }
    .scaling {
        margin: 0;
        padding: 1.5rem 1.5rem 1rem;
    }
    .panel th:first-child,
    .panel td:first-child {
        padding-left: 1.5rem;
    }
    .panel th:last-child,
    .panel td:last-child {
        padding-right: 1.5rem;
    }
    .panel table {
        border-left: 1px solid var(--border);
        border-radius: 0 0.2rem 0.2rem 0;
        background: var(--surface-1);
    }
    @media (max-width: 48rem) {
        .panel {
            grid-template-columns: minmax(0, 1fr);
        }
        .panel table {
            border-left: none;
            border-top: 1px solid var(--border);
            border-radius: 0 0 0.2rem 0.2rem;
        }
    }
    .panel tbody tr:last-child td {
        border-bottom: none;
    }
    table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.85rem;
    }
    th,
    td {
        padding: 0.4rem 0.5rem;
        border-bottom: 1px solid var(--border);
        text-align: left;
    }
    th {
        font-weight: 500;
        color: var(--text-2);
    }
    .num {
        text-align: right;
        font-variant-numeric: tabular-nums;
    }
    .charts {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(20rem, 1fr));
        gap: 2rem 1.5rem;
        margin-top: 2rem;
    }
    figure {
        margin: 0;
    }
    figcaption {
        margin-bottom: 0.25rem;
        font-family: ui-monospace, monospace;
        font-size: 0.8rem;
    }
    footer {
        margin-top: 3rem;
        font-size: 0.8rem;
    }
</style>
