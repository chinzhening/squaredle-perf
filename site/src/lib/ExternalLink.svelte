<script lang="ts">
    import type { Snippet } from 'svelte';

    let { href, children }: { href: string; children: Snippet } = $props();
</script>

<!-- eslint-disable svelte/no-navigation-without-resolve -- always an absolute URL outside the site -->
<a {href} target="_blank" rel="external noopener noreferrer">{@render children()}</a>

<!-- eslint-enable svelte/no-navigation-without-resolve -->

<style>
    a {
        color: var(--link);
    }
    a:hover {
        color: var(--link);
        opacity: 0.7;
    }
</style>
