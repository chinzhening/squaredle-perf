import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

export default defineConfig({
    plugins: [
        sveltekit({
            compilerOptions: {
                // Force runes mode for the project, except for libraries.
                runes: ({ filename }) =>
                    filename.split(/[/\\]/).includes('node_modules') ? undefined : true
            },
            adapter: adapter(),
            prerender: {
                // A clean clone has no data file yet, and the page handles that case.
                handleHttpError: ({ path, message }) => {
                    if (path === '/data/series.json') return;
                    throw new Error(message);
                }
            }
        })
    ]
});
