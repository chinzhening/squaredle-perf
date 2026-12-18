import { FORMAT, type Dataset } from '#lib/data.ts';
import type { LayoutLoad } from './$types';

export const prerender = true;

export const load: LayoutLoad = async ({ fetch }) => {
    // Without a data file the build still works and the pages say there is no data yet.
    try {
        const response = await fetch('/data/series.json');
        if (!response.ok) return { dataset: null };
        const dataset = (await response.json()) as Dataset;
        return { dataset: dataset.format === FORMAT ? dataset : null };
    } catch {
        return { dataset: null };
    }
};
