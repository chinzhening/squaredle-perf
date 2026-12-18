<script lang="ts">
    import ComparisonChart from '#lib/ComparisonChart.svelte';
    import ExternalLink from '#lib/ExternalLink.svelte';
    import {
        SOLVERS,
        commitUrl,
        commitSampling,
        compareCommit,
        featuredBoards,
        spreadAt,
        solveSpreads,
        solveRows,
        trieRows,
        type SolveRow,
        type Solver
    } from '#lib/data.ts';
    import { time } from '#lib/format.ts';
    import type { PageData } from './$types';

    let { data }: { data: PageData } = $props();
    const dataset = $derived(data.dataset);
    const at = $derived(dataset ? compareCommit(dataset) : undefined);
    const sampling = $derived(dataset && at ? commitSampling(dataset, at.commit) : undefined);
    const solves = $derived(dataset && at ? solveRows(dataset, at.commit) : []);
    const tries = $derived(dataset && at ? trieRows(dataset, at.commit) : []);
    const featured = $derived(dataset ? featuredBoards(dataset) : new Set<string>());
    const spreads = $derived(dataset && at ? solveSpreads(dataset, at.commit) : {});
    const charted = $derived(
        featured.size > 0 ? solves.filter((row) => featured.has(row.board)) : solves
    );

    const againstLinear: Solver[] = ['sparse', 'linear'];
    const againstSparse: Solver[] = ['flat', 'pointer'];

    /** Run-to-run spread of a solve time, with a 5% floor for runs that have none. */
    function noise(board: string, solver: Solver): number {
        const spread =
            dataset && at ? spreadAt(dataset, `solve/${solver}/${board}`, at.commit) : undefined;
        return Math.max(spread ?? 0, 0.05);
    }

    /** The solver that is clearly fastest, ahead of the runner-up by more than their noise. */
    function winner(row: SolveRow): Solver | undefined {
        const ranked = SOLVERS.flatMap((solver) => {
            const value = row.values[solver];
            return value === undefined ? [] : [{ solver, value }];
        }).sort((a, b) => a.value - b.value);
        const [first, second] = ranked;
        if (!first || !second) return undefined;
        const gap = second.value / first.value - 1;
        const slack = noise(row.board, first.solver) + noise(row.board, second.solver);
        return gap > slack ? first.solver : undefined;
    }

    function lowest<T>(rows: T[], pick: (row: T) => number | undefined): number {
        return Math.min(...rows.map(pick).filter((value): value is number => value !== undefined));
    }
</script>

<svelte:head>
    <title>compare · squaredle-perf</title>
    <meta name="description" content="The Squaredle solver's data structures compared" />
</svelte:head>

{#if !dataset || !at}
    <p class="muted">
        No comparison yet. Bench the whole suite, then run <code>make series</code>.
    </p>
{:else}
    <p class="muted">
        At the moment, `squaredle-solver`` uses a sparse trie representation. The idea is to avoid
        building the trie from the word lists during startup and deserializing from a binary format
        instead. I tried pointer trie initially and later flat trie as alternative representations,
        as well as a linear scan algorithm that checks the whole word liston the board without trie
        routing.
    </p>
    <p class="muted latest">
        Measured at commit
        <ExternalLink href={commitUrl(at.commit)}>{at.commit.slice(0, 7)}</ExternalLink>
        {at.subject} · {at.date.slice(0, 10)}
        {#if sampling}<br />{sampling}{/if}
    </p>

    <section>
        <h2>Solving a board</h2>
        <p class="muted">
            The first chart sets sparse against linear on a log scale. Flat and pointer land so
            close to sparse that the second chart shows them as a ratio to it, with the line at
            1.00× being sparse. The charts use the nine boards from 3x3 to 10x10 that the history
            page also runs, and the table has every board.
        </p>

        <div class="panel">
            <div class="charts">
                <figure>
                    <figcaption>
                        <span class="sparse">Sparse</span> and <span class="linear">linear</span>
                    </figcaption>
                    <ComparisonChart rows={charted} solvers={againstLinear} {spreads} />
                </figure>
                <figure>
                    <figcaption>
                        <span class="flat">Flat</span> and <span class="pointer">pointer</span>
                        against <span class="sparse">sparse</span>
                    </figcaption>
                    <ComparisonChart rows={charted} solvers={againstSparse} {spreads} relative />
                </figure>
            </div>

            <table>
                <thead>
                    <tr>
                        <th>board</th>
                        {#each SOLVERS as solver (solver)}
                            <th class="num">{solver}</th>
                        {/each}
                    </tr>
                </thead>
                <tbody>
                    {#each solves as row (row.board)}
                        <tr>
                            <td>{row.board}</td>
                            {#each SOLVERS as solver (solver)}
                                <td class="num" class:best={winner(row) === solver}
                                    >{time(row.values[solver])}</td
                                >
                            {/each}
                        </tr>
                    {/each}
                </tbody>
            </table>
        </div>
    </section>

    <section>
        <h2>Building and storing a trie</h2>
        <p class="muted">
            The trie is built and serialized into a binary format on disk at build time.
            Effectively, this swaps the time it takes to construct a trie for the time it takes to
            load it from disk.
        </p>

        <div class="panel single">
            <table>
                <thead>
                    <tr>
                        <th>format</th>
                        <th class="num">build (ms)</th>
                        <th class="num">serialize (ms)</th>
                        <th class="num">deserialize (ms)</th>
                        <th class="num">serialized (MiB)</th>
                        <th class="num">bytes/node</th>
                    </tr>
                </thead>
                <tbody>
                    {#each tries as row (row.solver)}
                        <tr>
                            <td>{row.solver}</td>
                            <td class="num" class:best={row.build === lowest(tries, (t) => t.build)}
                                >{time(row.build)}</td
                            >
                            <td
                                class="num"
                                class:best={row.serialize === lowest(tries, (t) => t.serialize)}
                                >{time(row.serialize)}</td
                            >
                            <td
                                class="num"
                                class:best={row.deserialize === lowest(tries, (t) => t.deserialize)}
                                >{time(row.deserialize)}</td
                            >
                            <td class="num" class:best={row.mib === lowest(tries, (t) => t.mib)}
                                >{row.mib?.toFixed(2) ?? '–'}</td
                            >
                            <td
                                class="num"
                                class:best={row.bytesPerNode ===
                                    lowest(tries, (t) => t.bytesPerNode)}
                                >{row.bytesPerNode?.toFixed(1) ?? '–'}</td
                            >
                        </tr>
                    {/each}
                </tbody>
            </table>
        </div>

        <p class="muted">
            Serialized size and bytes per node only depend on the word list and the binary format,
            which rarely changes. Bytes per node is the serialized size divided by the number of
            nodes, and shows how densely a format packs a node. The sparse trie has the fastest
            deserialization time of 1.71ms and sits relatively on disk (and in memory) at 3.33MiB.
            This isn't as compact as the serialized pointer trie, but the pointer trie takes 25x
            more time to deserialize. It has to make one heap allocation for every node and walk the
            bytes recursively to link each node to its children. Each node it builds is at least 216
            bytes in memory, so the loaded trie is far larger than the file. The sparse trie is
            stored exactly as it is used, a flat array of 8-byte nodes, so loading it takes one
            allocation, one copy and a single pass that checks every child index.
        </p>

        <p class="muted">
            The pointer trie format was ruled out very early. Deserializing it takes almost as long
            as building it from the word list, which, at the time, was the only path in the solver.
            Later, the flat trie and sparse trie were considered because deserializing them is
            cheap, it only need be read into memory.
        </p>
    </section>
{/if}

<style>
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
    .panel {
        display: grid;
        grid-template-columns: minmax(0, 28rem) minmax(0, 1fr);
        border: 1px solid var(--border);
        border-radius: 0.25rem;
    }
    .panel.single {
        grid-template-columns: minmax(0, 1fr);
    }
    .charts {
        display: flex;
        flex-direction: column;
        gap: 1.5rem;
        align-self: center;
        padding: 1.5rem 1.5rem 1rem;
    }
    figure {
        margin: 0;
    }
    figcaption {
        margin-bottom: 0.25rem;
        font-family: ui-monospace, monospace;
        font-size: 0.8rem;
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
    .panel.single table {
        border-left: none;
        border-radius: 0.2rem;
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
        .panel.single table {
            border-top: none;
            border-radius: 0.2rem;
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
    .best {
        font-weight: 600;
        color: var(--text-1);
    }
    .sparse {
        color: var(--solver-sparse);
    }
    .flat {
        color: var(--solver-flat);
    }
    .pointer {
        color: var(--solver-pointer);
    }
    .linear {
        color: var(--solver-linear);
    }
</style>
