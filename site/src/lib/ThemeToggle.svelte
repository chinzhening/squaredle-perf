<script lang="ts">
    import { onMount } from 'svelte';

    type Theme = 'light' | 'dark';
    let theme = $state<Theme>('light');

    onMount(() => {
        const saved = localStorage.getItem('theme');
        theme =
            saved === 'light' || saved === 'dark'
                ? saved
                : window.matchMedia('(prefers-color-scheme: dark)').matches
                  ? 'dark'
                  : 'light';
        document.documentElement.setAttribute('color-scheme', theme);
    });

    function toggle() {
        theme = theme === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('color-scheme', theme);
        localStorage.setItem('theme', theme);
    }
</script>

<button
    class="theme-toggle"
    onclick={toggle}
    aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
    aria-pressed={theme === 'dark'}
></button>

<style>
    .theme-toggle {
        cursor: pointer;
        background: none;
        border: 0;
        display: grid;
        place-items: center;
        width: 22px;
        height: 22px;
        padding: 0;
    }
    .theme-toggle:before {
        content: '';
        width: 12px;
        height: 12px;
        border: 1.5px solid var(--text-4);
        border-radius: 50%;
        background: transparent;
        transition:
            transform 0.3s,
            border-color 0.15s,
            background-color 0.15s;
    }
    .theme-toggle:hover:before {
        border-color: var(--text-1);
        background: var(--text-1);
    }
    :global(:root[color-scheme='dark']) .theme-toggle:before {
        transform: rotate(180deg);
    }
</style>
