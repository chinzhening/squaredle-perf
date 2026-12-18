<script lang="ts">
    import { onMount } from 'svelte';

    type Theme = 'light' | 'dark';
    let theme = $state<Theme>('light');
    let ready = $state(false);

    onMount(() => {
        const saved = localStorage.getItem('theme');
        theme =
            saved === 'light' || saved === 'dark'
                ? saved
                : window.matchMedia('(prefers-color-scheme: dark)').matches
                  ? 'dark'
                  : 'light';
        document.documentElement.setAttribute('color-scheme', theme);
        ready = true;
    });

    function toggle() {
        theme = theme === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('color-scheme', theme);
        localStorage.setItem('theme', theme);
    }

    const next = $derived(theme === 'dark' ? 'light' : 'dark');
</script>

<button class="theme-toggle" class:ready onclick={toggle} aria-label={`Switch to ${next} mode`}>
    {next}
</button>

<style>
    .theme-toggle {
        font: inherit;
        color: var(--text-2);
        background: none;
        border: 1px solid var(--border);
        border-radius: 0.25rem;
        padding: 0.15rem 0.6rem;
        cursor: pointer;
        visibility: hidden;
    }
    .theme-toggle.ready {
        visibility: visible;
    }
    .theme-toggle:hover {
        color: var(--text-1);
    }
</style>
