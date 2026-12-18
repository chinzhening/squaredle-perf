export interface Point {
    commit: string;
    subject: string;
    date: string;
    value: number;
    cv: number | null;
    spread: number | null;
    runs?: number | null;
    repetitions?: number | null;
}

export interface Series {
    what: string;
    solver: string | null;
    board: string | null;
    unit: string;
    harness_version: number;
    board_hash: string | null;
    points: Point[];
}

export interface Dataset {
    format: number;
    generated_at: string;
    machine: { id: string; cpu: string; cores: number; kernel: string };
    series: Record<string, Series>;
    /** The latest value of each counter, by benchmark key and then counter name. */
    counters?: Record<string, Record<string, Counter>>;
}

export interface Counter {
    unit: string;
    value: number;
    commit: string;
}

export const FORMAT = 1;

export const SOLVER_URL = 'https://github.com/chinzhening/squaredle-solver';

export function commitUrl(sha: string): string {
    return `${SOLVER_URL}/commit/${sha}`;
}

export interface Entry {
    key: string;
    board: string;
    series: Series;
    latest: Point;
    previous: Point | undefined;
}

export interface Group {
    name: string;
    entries: Entry[];
    /** The latest commit, when every row in the group has the same one. */
    shared: Point | undefined;
}

export function boardSize(board: string): number {
    const match = /(\d+)x\d+/.exec(board);
    return match ? Number(match[1]) : Infinity;
}

function bySize(a: Entry, b: Entry): number {
    return boardSize(a.board) - boardSize(b.board) || a.key.localeCompare(b.key);
}

/** The benchmarks of one kind that run on a board, grouped by solver. */
export function groupSeries(dataset: Dataset, what: string): Group[] {
    const groups = new Map<string, Entry[]>();
    for (const [key, series] of Object.entries(dataset.series)) {
        const latest = series.points.at(-1);
        if (!latest || series.what !== what || series.board === null) continue;
        const name = `${series.what} · ${series.solver}`;
        const entries = groups.get(name) ?? [];
        entries.push({ key, board: series.board, series, latest, previous: series.points.at(-2) });
        groups.set(name, entries);
    }
    return [...groups].map(([name, entries]) => {
        const first = entries[0]?.latest;
        const same = first !== undefined && entries.every((e) => e.latest.commit === first.commit);
        return { name, entries: entries.sort(bySize), shared: same ? first : undefined };
    });
}

/** The solvers in the order they are shown, the shipped one first. */
export const SOLVERS = ['sparse', 'flat', 'pointer', 'linear'] as const;
export type Solver = (typeof SOLVERS)[number];

/** The trie formats. Linear keeps no trie. */
export const TRIES = ['sparse', 'flat', 'pointer'] as const;

/** The commit a comparison is made at: the newest one that has a solve time. */
export function compareCommit(dataset: Dataset): Point | undefined {
    let newest: Point | undefined;
    for (const series of Object.values(dataset.series)) {
        if (series.what !== 'solve') continue;
        const point = series.points.at(-1);
        if (point && (!newest || point.date > newest.date)) newest = point;
    }
    return newest;
}

function valueAt(dataset: Dataset, key: string, commit: string): number | undefined {
    return dataset.series[key]?.points.find((point) => point.commit === commit)?.value;
}

export interface SolveRow {
    board: string;
    size: number;
    values: Record<Solver, number | undefined>;
}

/** Solve time per board and solver at one commit, smallest boards first. */
export function solveRows(dataset: Dataset, commit: string): SolveRow[] {
    const boards = new Set<string>();
    for (const series of Object.values(dataset.series)) {
        if (series.what === 'solve' && series.board !== null) boards.add(series.board);
    }
    return [...boards]
        .map((board) => ({
            board,
            size: boardSize(board),
            values: Object.fromEntries(
                SOLVERS.map((solver) => [
                    solver,
                    valueAt(dataset, `solve/${solver}/${board}`, commit)
                ])
            ) as Record<Solver, number | undefined>
        }))
        .sort((a, b) => a.size - b.size || a.board.localeCompare(b.board));
}

export interface TrieRow {
    solver: string;
    build: number | undefined;
    serialize: number | undefined;
    deserialize: number | undefined;
    nodes: number | undefined;
    mib: number | undefined;
    bytesPerNode: number | undefined;
}

/** Build, serialize and deserialize time, and size, for each trie format. */
export function trieRows(dataset: Dataset, commit: string): TrieRow[] {
    return TRIES.map((solver) => {
        const counters = dataset.counters?.[`footprint/${solver}`];
        const nodes = counters?.['nodes']?.value;
        const mib = counters?.['serialized_mib']?.value;
        return {
            solver,
            build: valueAt(dataset, `build/${solver}`, commit),
            serialize: valueAt(dataset, `serialize/${solver}`, commit),
            deserialize: valueAt(dataset, `deserialize/${solver}`, commit),
            nodes,
            mib,
            bytesPerNode: nodes && mib ? (mib * 1024 * 1024) / nodes : undefined
        };
    });
}

/** The boards that also run on the history page. */
export function featuredBoards(dataset: Dataset): Set<string> {
    const boards = new Set<string>();
    for (const series of Object.values(dataset.series)) {
        if (series.what === 'load_and_solve' && series.board !== null) boards.add(series.board);
    }
    return boards;
}

/** The run-to-run spread of each solve time at one commit, by board and then solver. */
export function solveSpreads(
    dataset: Dataset,
    commit: string
): Record<string, Partial<Record<Solver, number>>> {
    const spreads: Record<string, Partial<Record<Solver, number>>> = {};
    for (const series of Object.values(dataset.series)) {
        if (series.what !== 'solve' || series.board === null) continue;
        const solver = SOLVERS.find((name) => name === series.solver);
        const spread = series.points.find((point) => point.commit === commit)?.spread;
        if (!solver || spread === null || spread === undefined) continue;
        (spreads[series.board] ??= {})[solver] = spread;
    }
    return spreads;
}

/** The run-to-run spread of one benchmark at one commit, when it was run more than once. */
export function spreadAt(dataset: Dataset, key: string, commit: string): number | undefined {
    return (
        dataset.series[key]?.points.find((point) => point.commit === commit)?.spread ?? undefined
    );
}

/** How the solve numbers at a commit were sampled, in words. */
export function commitSampling(dataset: Dataset, commit: string): string | undefined {
    for (const series of Object.values(dataset.series)) {
        if (series.what !== 'solve') continue;
        const point = series.points.find((p) => p.commit === commit);
        if (!point?.runs) continue;
        const runs = point.runs === 1 ? '1 run' : `${point.runs} runs`;
        const each = point.repetitions ? `, ${point.repetitions} repetitions each` : '';
        return `Each point is the median of ${runs}${each}.`;
    }
    return undefined;
}
