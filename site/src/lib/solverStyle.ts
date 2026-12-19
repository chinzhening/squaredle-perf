import type { Solver } from '#lib/data.ts';

/** Sparse is the one coloured line, the others are grey and told apart by their dashes. */
export function stroke(solver: Solver): string {
    return solver === 'sparse' ? 'var(--solver-sparse)' : 'var(--text-2)';
}

export function dash(solver: Solver): string | undefined {
    if (solver === 'flat') return '6 4';
    if (solver === 'pointer') return '0.1 5';
    return undefined;
}
