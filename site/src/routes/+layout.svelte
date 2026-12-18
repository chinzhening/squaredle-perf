<script lang="ts">
    import '#lib/css/app.css';
    import { resolve } from '$app/paths';
    import { page } from '$app/state';
    import ThemeToggle from '#lib/ThemeToggle.svelte';

    let { data, children } = $props();

    const links = [
        { path: '/', label: 'history' },
        { path: '/compare', label: 'compare' }
    ] as const;
</script>

<main>
    <header>
        <h1>squaredle-perf</h1>
        <nav>
            {#each links as link (link.path)}
                <a
                    href={resolve(link.path)}
                    aria-current={page.url.pathname === link.path ? 'page' : undefined}
                    >{link.label}</a
                >
            {/each}
        </nav>
        <ThemeToggle />
    </header>

    {@render children()}

    {#if data.dataset}
        <footer>
            Updated {data.dataset.generated_at.slice(0, 10)}.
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
        align-items: center;
        gap: 1.5rem;
        padding-bottom: 1rem;
        border-bottom: 1px solid var(--border);
    }
    h1 {
        font-family: ui-monospace, monospace;
        font-size: 1rem;
        font-weight: 500;
    }
    nav {
        display: flex;
        gap: 1rem;
        margin-right: auto;
        font-family: ui-monospace, monospace;
        font-size: 0.85rem;
    }
    nav a {
        color: var(--text-2);
        text-decoration: none;
    }
    nav a:hover,
    nav a[aria-current='page'] {
        color: var(--text-1);
    }
    footer {
        margin-top: 3rem;
        font-size: 0.8rem;
        color: var(--text-2);
    }
</style>
