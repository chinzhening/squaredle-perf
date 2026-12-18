export interface Point {
    commit: string;
    subject: string;
    date: string;
    value: number;
    cv: number | null;
    spread: number | null;
}

export interface Series {
    what: string;
    solver: string;
    board: string;
    unit: string;
    harness_version: number;
    board_hash: string;
    points: Point[];
}

export interface Dataset {
    format: number;
    generated_at: string;
    machine: { id: string; cpu: string; cores: number; kernel: string };
    series: Record<string, Series>;
}

export const FORMAT = 1;

export const SOLVER_URL = 'https://github.com/chinzhening/squaredle-solver';

export function commitUrl(sha: string): string {
    return `${SOLVER_URL}/commit/${sha}`;
}

export interface Entry {
    key: string;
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
    return boardSize(a.series.board) - boardSize(b.series.board) || a.key.localeCompare(b.key);
}

export function groupSeries(dataset: Dataset): Group[] {
    const groups = new Map<string, Entry[]>();
    for (const [key, series] of Object.entries(dataset.series)) {
        const latest = series.points.at(-1);
        if (!latest) continue;
        const name = `${series.what} · ${series.solver}`;
        const entries = groups.get(name) ?? [];
        entries.push({ key, series, latest, previous: series.points.at(-2) });
        groups.set(name, entries);
    }
    return [...groups].map(([name, entries]) => {
        const first = entries[0]?.latest;
        const same = first !== undefined && entries.every((e) => e.latest.commit === first.commit);
        return { name, entries: entries.sort(bySize), shared: same ? first : undefined };
    });
}
