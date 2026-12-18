import { FORMAT, type Dataset } from '#lib/data.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch }) => {
    const response = await fetch('/data/series.json');
    if (!response.ok) return { dataset: null };
    const dataset = (await response.json()) as Dataset;
    return { dataset: dataset.format === FORMAT ? dataset : null };
};
